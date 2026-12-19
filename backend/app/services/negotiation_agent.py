import logging
import uuid
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import slugify_identifier
from app.models.entities import Business, Deal, NegotiationMessage, Supplier
from app.schemas.api import (
    CounterofferLadder,
    NegotiationAnalyzeRequest,
    NegotiationAnalyzeResponse,
    ReasoningBreakdown,
    RetrievedMemoryItem,
)
from app.services.llm_service import LLMService
from app.services.memory_service import HindsightServiceError, MemoryService

MAX_RETRIEVED_MEMORIES = 3
NO_MEMORY_NOTICE = (
    "No relevant historical supplier memory was retrieved. "
    "This recommendation is based on the current negotiation information."
)
REFLECTION_RATE_LIMIT_NOTICE = (
    "Hindsight reflection was rate-limited by Groq. Use only the recalled memory facts below."
)
logger = logging.getLogger("msme.negotiation")


def _is_groq_rate_limited(error: HindsightServiceError) -> bool:
    detail = error.message.lower()
    return "provider quota exhausted" in detail or "rate limit reached" in detail


class NegotiationAgentService:
    """
    Executes the full negotiation workflow:
    User input -> Business context -> Hindsight recall & reflect -> Groq reasoning
    -> Negotiation recommendation -> Deal/message persistence -> Hindsight retention.
    """

    def __init__(
        self,
        memory_service: MemoryService | None = None,
        llm_service: LLMService | None = None,
        groq_service: Any = None,
    ):
        self.memory_service = memory_service or MemoryService()
        self.llm_service = llm_service or groq_service or LLMService()

    async def analyze_negotiation(
        self,
        *,
        db: AsyncSession,
        business: Business,
        supplier: Supplier,
        payload: NegotiationAnalyzeRequest,
    ) -> NegotiationAnalyzeResponse:
        trace: list[dict[str, Any]] = []
        cur = business.currency
        session_id = payload.session_id or str(uuid.uuid4())

        # Idempotency check: avoid duplicate LLM calls, duplicate DB turns, or duplicate Hindsight retains
        if payload.idempotency_key:
            idem_res = await db.execute(
                select(Deal).where(
                    Deal.business_id == business.id,
                    Deal.idempotency_key == payload.idempotency_key,
                )
            )
            existing_deal = idem_res.scalar_one_or_none()
            if existing_deal is not None and existing_deal.ai_recommended_counteroffer is not None:
                rec = float(existing_deal.ai_recommended_counteroffer)
                savings_unit = round(max(0.0, existing_deal.quoted_price - rec), 2)
                return NegotiationAnalyzeResponse(
                    deal_id=existing_deal.id,
                    session_id=existing_deal.session_id,
                    business_id=business.id,
                    business_name=business.name,
                    supplier_id=supplier.id,
                    supplier_name=supplier.name,
                    current_quoted_price=existing_deal.quoted_price,
                    previous_negotiated_price=None,
                    price_delta_vs_previous=None,
                    price_delta_pct=None,
                    hindsight_bank_id=business.hindsight_bank_id,
                    memory_retrieval_status="idempotent_replay",
                    ai_execution_status="idempotent_replay",
                    retrieved_memories=[],
                    hindsight_reflection=existing_deal.retrieved_memory_summary or "",
                    counteroffer=CounterofferLadder(
                        opening_counteroffer=round(rec * 0.95, 2),
                        recommended_counteroffer=rec,
                        target_price=existing_deal.target_price,
                        walk_away_price=round((rec + existing_deal.quoted_price) / 2, 2),
                        acceptable_range_min=round(rec * 0.95, 2),
                        acceptable_range_max=round((rec + existing_deal.quoted_price) / 2, 2),
                        justification=existing_deal.ai_reasoning or "",
                        risk_level="medium",
                        confidence_level="medium",
                        expected_savings_per_unit=savings_unit,
                        expected_total_savings=round(savings_unit * existing_deal.quantity, 2),
                    ),
                    recommended_strategy="Idempotent replay of previously analyzed negotiation.",
                    reasoning=existing_deal.ai_reasoning or "",
                    reasoning_breakdown=ReasoningBreakdown(
                        historical_facts=[],
                        ai_estimates=[],
                        memory_influence_summary="Returned cached idempotent result without duplicate Hindsight retention.",
                    ),
                    evidence_points=[],
                    non_price_levers=[],
                    draft_reply_to_supplier="",
                    confidence_score=0.8,
                    llm_provider_used=getattr(self.llm_service, "provider", "gemini"),
                    llm_model_used=getattr(self.llm_service, "active_model", "unknown"),
                    groq_model_used=getattr(self.llm_service, "active_model", "unknown"),
                    pipeline_trace=[{"step": "idempotency_replay", "status": "completed", "deal_id": existing_deal.id}],
                )

        # Step 1: Business & Deal Context Validation
        target_price = payload.target_price
        if target_price is None:
            target_price = round(
                payload.quoted_price * (1.0 - min(0.25, business.target_margin_pct / 100.0)),
                2,
            )

        trace.append(
            {
                "step": "business_context",
                "status": "completed",
                "session_id": session_id,
                "summary": (
                    f"Loaded {business.name} ({business.negotiation_style}, "
                    f"max tolerance +{business.max_price_tolerance_pct}%) for supplier {supplier.name}."
                ),
            }
        )

        # Step 2: Ensure business memory bank & perform Hindsight Recall + Reflect
        await self.memory_service.get_or_create_business_bank(business, db=db)

        recall_query = (
            f"Previous negotiations, quoted prices, final negotiated prices, concessions, "
            f"and payment terms with supplier {supplier.name} for {payload.item_name}."
        )
        retrieved_memories = await self.memory_service.recall_supplier_memory(
            business=business,
            query=recall_query,
            supplier_name=supplier.name,
            supplier_id=supplier.id,
            deal_id=payload.deal_id,
            budget="low",
            max_tokens=1200,
            db=db,
        )
        retrieved_memories = retrieved_memories[:MAX_RETRIEVED_MEMORIES]
        memory_retrieval_status = (
            f"retrieved_{len(retrieved_memories)}_memories"
            if retrieved_memories
            else "no_historical_memories_found"
        )

        trace.append(
            {
                "step": "hindsight_recall",
                "status": "completed",
                "bank_id": business.hindsight_bank_id,
                "memories_found": len(retrieved_memories),
            }
        )

        reflect_query = (
            f"For supplier {supplier.name}, summarize the relevant previous final price and "
            f"concession pattern for {payload.item_name}."
        )
        reflection_degraded = False
        try:
            reflection_result = await self.memory_service.reflect_on_negotiation_history(
                business=business,
                query=reflect_query,
                supplier_name=supplier.name,
                supplier_id=supplier.id,
                deal_id=payload.deal_id,
                context=f"Current quote {cur}{payload.quoted_price:.2f}, buyer target {cur}{target_price:.2f}",
                budget="low",
                db=db,
            )
            hindsight_reflection = reflection_result.get("text", "").strip()
        except HindsightServiceError as exc:
            if not _is_groq_rate_limited(exc):
                raise
            reflection_degraded = True
            hindsight_reflection = REFLECTION_RATE_LIMIT_NOTICE
            logger.warning(
                "Hindsight reflection rate-limited; continuing with %d recalled memory item(s).",
                len(retrieved_memories),
            )
        if not retrieved_memories and not hindsight_reflection:
            hindsight_reflection = NO_MEMORY_NOTICE

        trace.append(
            {
                "step": "hindsight_reflect",
                "status": "degraded" if reflection_degraded else "completed",
                "bank_id": business.hindsight_bank_id,
                "reflection_chars": len(hindsight_reflection),
                "detail": (
                    "Groq quota prevented reflection; negotiation will use the actual recalled memories."
                    if reflection_degraded
                    else None
                ),
            }
        )

        # Step 3: Extract previous negotiated price strictly from Hindsight memories/reflection
        previous_price = self.memory_service.extract_previous_negotiated_price(
            retrieved_memories, hindsight_reflection
        )
        price_delta = (
            round(payload.quoted_price - previous_price, 2)
            if previous_price is not None
            else None
        )
        price_delta_pct = (
            round(((payload.quoted_price - previous_price) / previous_price) * 100.0, 2)
            if previous_price is not None and previous_price > 0
            else None
        )

        # Step 4: Configurable LLM Reasoning & Evidence-Based Counteroffer
        strategy = await self.llm_service.generate_negotiation_strategy(
            business_context={
                "name": business.name,
                "industry": business.industry,
                "currency": business.currency,
                "negotiation_style": business.negotiation_style,
                "target_margin_pct": business.target_margin_pct,
                "max_price_tolerance_pct": business.max_price_tolerance_pct,
                "preferred_payment_terms": business.preferred_payment_terms,
            },
            supplier_context={
                "name": supplier.name,
                "category": supplier.category,
                "payment_terms": supplier.payment_terms,
                "lead_time_days": supplier.lead_time_days,
                "reliability_score": supplier.reliability_score,
            },
            deal_context={
                "item_name": payload.item_name,
                "quantity": payload.quantity,
                "unit": payload.unit,
                "quoted_price": payload.quoted_price,
                "target_price": target_price,
                "payment_terms": payload.payment_terms or business.preferred_payment_terms,
                "supplier_message": payload.supplier_message,
            },
            retrieved_memories=retrieved_memories,
            hindsight_reflection=hindsight_reflection,
            previous_negotiated_price=previous_price,
        )

        rec_counteroffer = float(strategy["recommended_counteroffer"])
        expected_savings_per_unit = round(max(0.0, payload.quoted_price - rec_counteroffer), 2)
        expected_total_savings = round(expected_savings_per_unit * payload.quantity, 2)

        reasoning_text = strategy["reasoning"]
        if not retrieved_memories and NO_MEMORY_NOTICE not in reasoning_text:
            reasoning_text = f"{NO_MEMORY_NOTICE} {reasoning_text}".strip()

        historical_facts = strategy.get("historical_facts") or (
            [m["text"] for m in retrieved_memories[:4]]
            if retrieved_memories
            else [NO_MEMORY_NOTICE]
        )
        ai_estimates = strategy.get("ai_estimates") or [
            f"Recommended counteroffer range: {cur}{strategy.get('acceptable_range_min', strategy['opening_counteroffer']):.2f}–{cur}{strategy.get('acceptable_range_max', strategy['walk_away_price']):.2f}",
            f"Estimated per-unit savings vs quote: {cur}{expected_savings_per_unit:.2f}",
        ]
        memory_influence = (
            f"Retrieved {len(retrieved_memories)} Hindsight memory unit(s) (previous settled price: {cur}{previous_price:.2f})."
            if previous_price is not None
            else (
                f"Retrieved {len(retrieved_memories)} Hindsight memory unit(s) without a parsed previous final price."
                if retrieved_memories
                else NO_MEMORY_NOTICE
            )
        )

        trace.append(
            {
                "step": "llm_reasoning",
                "status": "completed",
                "provider": strategy.get("provider_used", getattr(self.llm_service, "provider", "gemini")),
                "model": strategy["model_used"],
                "recommended_counteroffer": rec_counteroffer,
            }
        )

        # Step 5: Persist Deal & Negotiation Conversation Turns (with idempotency check)
        deal_id = payload.deal_id
        if payload.create_or_update_deal:
            deal: Deal | None = None
            if payload.idempotency_key:
                idem_res = await db.execute(
                    select(Deal).where(
                        Deal.business_id == business.id,
                        Deal.idempotency_key == payload.idempotency_key,
                    )
                )
                deal = idem_res.scalar_one_or_none()

            if deal is None and deal_id:
                res = await db.execute(
                    select(Deal).where(Deal.id == deal_id, Deal.business_id == business.id)
                )
                deal = res.scalar_one_or_none()

            if deal is None:
                deal = Deal(
                    session_id=session_id,
                    idempotency_key=payload.idempotency_key,
                    business_id=business.id,
                    supplier_id=supplier.id,
                    title=f"{supplier.name} — {payload.item_name}",
                    item_name=payload.item_name,
                    unit=payload.unit,
                    quantity=payload.quantity,
                    quoted_price=payload.quoted_price,
                    target_price=target_price,
                    ai_recommended_counteroffer=rec_counteroffer,
                    status="negotiating",
                    payment_terms=payload.payment_terms or supplier.payment_terms,
                    delivery_days=payload.delivery_days or supplier.lead_time_days,
                    ai_reasoning=reasoning_text,
                    retrieved_memory_summary=hindsight_reflection[:1500]
                    or (retrieved_memories[0]["text"][:1500] if retrieved_memories else None),
                    is_demo=payload.is_demo,
                )
                db.add(deal)
                await db.flush()
            else:
                deal.quoted_price = payload.quoted_price
                deal.target_price = target_price
                deal.ai_recommended_counteroffer = rec_counteroffer
                deal.status = "negotiating"
                deal.ai_reasoning = reasoning_text
                deal.retrieved_memory_summary = (
                    hindsight_reflection[:1500]
                    or (retrieved_memories[0]["text"][:1500] if retrieved_memories else None)
                )
                deal.updated_at = datetime.now(timezone.utc)

            deal_id = deal.id
            session_id = deal.session_id

            supplier_msg_text = (
                payload.supplier_message.strip()
                or f"Quoted {cur}{payload.quoted_price:.2f} per {payload.unit} for {payload.quantity} {payload.unit} of {payload.item_name}."
            )
            db.add(
                NegotiationMessage(
                    deal_id=deal.id,
                    business_id=business.id,
                    role="supplier",
                    content=supplier_msg_text,
                    quoted_price=payload.quoted_price,
                )
            )
            db.add(
                NegotiationMessage(
                    deal_id=deal.id,
                    business_id=business.id,
                    role="ai_agent",
                    content=strategy["draft_reply_to_supplier"] or reasoning_text,
                    quoted_price=payload.quoted_price,
                    counteroffer_price=rec_counteroffer,
                    metadata_json={
                        "opening_counteroffer": strategy["opening_counteroffer"],
                        "walk_away_price": strategy["walk_away_price"],
                        "previous_negotiated_price": previous_price,
                        "memories_retrieved": len(retrieved_memories),
                    },
                )
            )
            await db.commit()

        # Step 6: Retain active quote evaluation event to Hindsight using idempotent document_id
        doc_id = f"quote-analysis-{deal_id}" if deal_id else f"quote-analysis-{session_id}"
        retention_degraded = False
        try:
            await self.memory_service.retain_negotiation_memory(
                business=business,
                content=(
                    f"Active quote evaluation (session {session_id}) for {business.name} with {supplier.name} on {payload.item_name}: "
                    f"Supplier quoted {cur}{payload.quoted_price:.2f} (target {cur}{target_price:.2f}). "
                    f"AI recommended counteroffer {cur}{rec_counteroffer:.2f} based on "
                    f"{len(retrieved_memories)} recalled memories."
                ),
                context=f"Active negotiation quote analysis for {supplier.name}",
                tags=[f"supplier:{slugify_identifier(supplier.name)}", "quote-analysis"],
                metadata={
                    "supplier_name": supplier.name,
                    "session_id": session_id,
                    "quoted_price": f"{payload.quoted_price:.2f}",
                    "recommended_counteroffer": f"{rec_counteroffer:.2f}",
                    **({"deal_id": deal_id} if deal_id else {}),
                },
                entities=[{"text": supplier.name, "type": "ORGANIZATION"}],
                document_id=doc_id,
                supplier_id=supplier.id,
                deal_id=deal_id,
                db=db,
            )
        except HindsightServiceError as exc:
            if not _is_groq_rate_limited(exc):
                raise
            retention_degraded = True
            logger.warning(
                "Hindsight quote retention rate-limited; deal_id=%s remains persisted in PostgreSQL.",
                deal_id,
            )

        trace.append(
            {
                "step": "hindsight_retain_quote_event",
                "status": "degraded" if retention_degraded else "completed",
                "bank_id": business.hindsight_bank_id,
                "detail": (
                    "Groq quota prevented quote-event retention; the negotiation remains persisted in PostgreSQL."
                    if retention_degraded
                    else None
                ),
            }
        )

        return NegotiationAnalyzeResponse(
            deal_id=deal_id,
            session_id=session_id,
            business_id=business.id,
            business_name=business.name,
            supplier_id=supplier.id,
            supplier_name=supplier.name,
            current_quoted_price=payload.quoted_price,
            previous_negotiated_price=previous_price,
            price_delta_vs_previous=price_delta,
            price_delta_pct=price_delta_pct,
            hindsight_bank_id=business.hindsight_bank_id,
            memory_retrieval_status=memory_retrieval_status,
            ai_execution_status=(
                "completed_with_warnings"
                if reflection_degraded or retention_degraded
                else "completed"
            ),
            retrieved_memories=[RetrievedMemoryItem(**m) for m in retrieved_memories],
            hindsight_reflection=hindsight_reflection,
            counteroffer=CounterofferLadder(
                opening_counteroffer=strategy["opening_counteroffer"],
                recommended_counteroffer=rec_counteroffer,
                target_price=target_price,
                walk_away_price=strategy["walk_away_price"],
                acceptable_range_min=strategy.get(
                    "acceptable_range_min", strategy["opening_counteroffer"]
                ),
                acceptable_range_max=strategy.get(
                    "acceptable_range_max", strategy["walk_away_price"]
                ),
                justification=reasoning_text,
                risk_level=strategy.get("risk_level", "medium"),
                confidence_level=strategy.get("confidence_level", "medium"),
                expected_savings_per_unit=expected_savings_per_unit,
                expected_total_savings=expected_total_savings,
            ),
            recommended_strategy=strategy.get(
                "recommended_strategy", "Evidence-anchored counteroffer."
            ),
            reasoning=reasoning_text,
            reasoning_breakdown=ReasoningBreakdown(
                historical_facts=historical_facts,
                ai_estimates=ai_estimates,
                memory_influence_summary=memory_influence,
            ),
            evidence_points=strategy["evidence_points"],
            non_price_levers=strategy["non_price_levers"],
            draft_reply_to_supplier=strategy["draft_reply_to_supplier"],
            confidence_score=strategy["confidence_score"],
            llm_provider_used=strategy.get("provider_used", getattr(self.llm_service, "provider", "gemini")),
            llm_model_used=strategy["model_used"],
            groq_model_used=strategy["model_used"],
            pipeline_trace=trace,
        )
