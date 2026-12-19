import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Deal, NegotiationMessage
from app.schemas.api import BusinessResponse, NegotiationAnalyzeRequest, SupplierResponse
from app.services.memory_service import HindsightServiceError, MemoryService
from app.services.negotiation_agent import NegotiationAgentService
from app.services.seed_service import ensure_demo_workspace, reset_demo_deals

router = APIRouter(prefix="/api/demo", tags=["Two-Negotiation Demo"])


class DemoFirstDealRequest(BaseModel):
    idempotency_key: str | None = Field(default=None, max_length=120)


class DemoSecondDealRequest(BaseModel):
    quoted_price: float = Field(default=110.0, gt=0)
    target_price: float | None = Field(default=None, gt=0)
    quantity: float = Field(default=500.0, gt=0)
    idempotency_key: str | None = Field(default=None, max_length=120)
    supplier_message: str = (
        "Due to raw steel and tooling cost increases, our revised quote for precision "
        "CNC fasteners is ₹110 per unit for 500 units."
    )


@router.post("/setup")
async def setup_demo_environment(db: AsyncSession = Depends(get_db)):
    data = await ensure_demo_workspace(db)
    business = data["business"]
    supplier = data["primary_supplier"]

    memory_svc = MemoryService()
    hindsight_provisioned = False
    hindsight_detail = "Hindsight not configured."
    if memory_svc.is_configured:
        try:
            await memory_svc.get_or_create_business_bank(business, db=db)
            await memory_svc.retain_business_preferences(business=business, db=db)
            hindsight_provisioned = True
            hindsight_detail = f"Hindsight bank '{business.hindsight_bank_id}' provisioned."
        except Exception as exc:
            hindsight_detail = str(exc)

    return {
        "business": BusinessResponse(
            **{**business.__dict__, "workspace_key": data["workspace_key"]}
        ),
        "primary_supplier": SupplierResponse.model_validate(supplier),
        "hindsight_provisioned": hindsight_provisioned,
        "hindsight_detail": hindsight_detail,
    }


@router.post("/first-deal")
async def run_first_deal_demo(
    payload: DemoFirstDealRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Phase 7 — DEAL #1 (LEARNING PHASE):
    Business: ABC Manufacturing | Supplier: XYZ Components
    Quoted price: ₹100 | Target price: ₹80 | Final negotiated price: ₹90
    Persists conversation + outcome to PostgreSQL AND retains into Hindsight Memory Engine.
    Only reports success after actual Hindsight retention succeeds.
    """
    settings = get_settings()
    req = payload or DemoFirstDealRequest()
    data = await ensure_demo_workspace(db)
    business = data["business"]
    supplier = data["primary_supplier"]

    # Check idempotency if key provided
    deal: Deal | None = None
    if req.idempotency_key:
        existing_res = await db.execute(
            select(Deal).where(
                Deal.business_id == business.id,
                Deal.idempotency_key == req.idempotency_key,
            )
        )
        deal = existing_res.scalar_one_or_none()

    # Verify Hindsight connectivity BEFORE recording success, or mark explicit status if retention fails
    memory_svc = MemoryService()
    await memory_svc.get_or_create_business_bank(business, db=db)

    if deal is None:
        session_id = str(uuid.uuid4())
        deal = Deal(
            session_id=session_id,
            idempotency_key=req.idempotency_key,
            business_id=business.id,
            supplier_id=supplier.id,
            title="XYZ Components — Q1 Precision CNC Fasteners (Deal #1)",
            item_name="Precision CNC Fasteners",
            unit="unit",
            quantity=500.0,
            quoted_price=100.0,
            target_price=80.0,
            ai_recommended_counteroffer=86.0,
            final_price=90.0,
            status="closed_won",
            payment_terms="Net 45",
            delivery_days=12,
            outcome_notes=(
                "Supplier initially quoted ₹100/unit against ABC Manufacturing's ₹80 target. "
                "After firm negotiation highlighting 500-unit order commitment and Net 45 alignment, "
                "XYZ Components agreed to a final negotiated price of ₹90/unit (10% concession)."
            ),
            is_demo=True,
            closed_at=datetime.now(timezone.utc),
        )
        db.add(deal)
        await db.flush()

        messages = [
            NegotiationMessage(
                deal_id=deal.id,
                business_id=business.id,
                role="supplier",
                content="XYZ Components initial quote: ₹100 per unit for 500 Precision CNC Fasteners (Net 30).",
                quoted_price=100.0,
            ),
            NegotiationMessage(
                deal_id=deal.id,
                business_id=business.id,
                role="buyer",
                content="ABC Manufacturing target is ₹80 per unit given 500-unit recurring volume.",
                counteroffer_price=80.0,
            ),
            NegotiationMessage(
                deal_id=deal.id,
                business_id=business.id,
                role="supplier",
                content="We can meet halfway at ₹90 per unit with Net 45 terms if PO is confirmed this week.",
                quoted_price=90.0,
            ),
            NegotiationMessage(
                deal_id=deal.id,
                business_id=business.id,
                role="system",
                content="Deal #1 closed_won at final negotiated price ₹90.00 per unit (savings ₹5,000 total).",
                quoted_price=100.0,
                counteroffer_price=90.0,
            ),
        ]
        for msg in messages:
            db.add(msg)
        await db.commit()
        await db.refresh(deal)
        transcript = "\n".join(f"[{m.role.upper()}] {m.content}" for m in messages)
    else:
        transcript = deal.outcome_notes or ""

    try:
        retain_res = await memory_svc.retain_deal_outcome(
            business=business,
            supplier=supplier,
            deal=deal,
            conversation_transcript=transcript,
            db=db,
        )
    except HindsightServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": exc.code,
                "service": "hindsight",
                "deal_id": deal.id,
                "session_id": deal.session_id,
                "database_persistence_status": "persisted",
                "memory_retention_status": "failed",
                "detail": exc.message,
            },
        ) from exc

    deal.hindsight_retained = True
    deal.hindsight_document_id = retain_res.get("document_id")
    await db.commit()
    await db.refresh(deal)

    return {
        "step": "first_deal_completed",
        "business_name": business.name,
        "supplier_name": supplier.name,
        "deal_id": deal.id,
        "session_id": deal.session_id,
        "business_id": business.id,
        "supplier_id": supplier.id,
        "original_quotation": deal.quoted_price,
        "quoted_price": deal.quoted_price,
        "target_price": deal.target_price,
        "final_negotiated_price": deal.final_price,
        "database_persistence_status": "persisted",
        "database_engine": settings.database_engine_name,
        "hindsight_bank_id": business.hindsight_bank_id,
        "memory_retention_status": "retained",
        "retained_memory_info": {
            "document_id": retain_res.get("document_id"),
            "items_count": retain_res.get("items_count"),
            "summary": (
                f"ABC Manufacturing × XYZ Components: ₹{deal.quoted_price:.2f} -> "
                f"target ₹{deal.target_price:.2f} -> final ₹{deal.final_price:.2f}"
            ),
        },
        "hindsight_retain_result": retain_res,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
        "workspace_key": data["workspace_key"],
    }


@router.post("/second-deal")
async def run_second_deal_demo(
    payload: DemoSecondDealRequest | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    Phase 7 — DEAL #2 (MEMORY-POWERED NEGOTIATION):
    Same business (ABC Manufacturing), same supplier (XYZ Components), new quote ₹110,
    genuinely new negotiation session.
    Retrieves Deal #1 strictly from Hindsight (arecall + areflect) and invokes Groq LLM.
    Never hardcodes ₹90 or fake responses.
    """
    settings = get_settings()
    req = payload or DemoSecondDealRequest()
    data = await ensure_demo_workspace(db)
    business = data["business"]
    supplier = data["primary_supplier"]

    new_session_id = str(uuid.uuid4())
    agent = NegotiationAgentService()
    analysis = await agent.analyze_negotiation(
        db=db,
        business=business,
        supplier=supplier,
        payload=NegotiationAnalyzeRequest(
            session_id=new_session_id,
            idempotency_key=req.idempotency_key,
            supplier_id=supplier.id,
            item_name="Precision CNC Fasteners",
            quantity=req.quantity,
            unit="unit",
            quoted_price=req.quoted_price,
            target_price=req.target_price,
            supplier_message=req.supplier_message,
            payment_terms="Net 45",
            create_or_update_deal=True,
            is_demo=True,
        ),
    )

    return {
        "step": "second_deal_analyzed",
        "deal_id": analysis.deal_id,
        "session_id": analysis.session_id,
        "current_quotation": analysis.current_quoted_price,
        "current_supplier_quote": analysis.current_quoted_price,
        "previous_negotiated_price": analysis.previous_negotiated_price,
        "price_delta_vs_previous": analysis.price_delta_vs_previous,
        "price_delta_pct": analysis.price_delta_pct,
        "retrieved_memory": [m.model_dump() for m in analysis.retrieved_memories],
        "memory_relevance": [
            {
                "memory_id": m.memory_id,
                "memory_type": m.memory_type,
                "relevance_score": m.relevance_score,
            }
            for m in analysis.retrieved_memories
        ],
        "hindsight_reflection": analysis.hindsight_reflection,
        "ai_generated_counteroffer": analysis.counteroffer.model_dump(),
        "recommended_strategy": analysis.recommended_strategy,
        "reasoning": analysis.reasoning,
        "reasoning_breakdown": analysis.reasoning_breakdown.model_dump(),
        "evidence_points": analysis.evidence_points,
        "non_price_levers": analysis.non_price_levers,
        "draft_reply_to_supplier": analysis.draft_reply_to_supplier,
        "hindsight_bank_id": analysis.hindsight_bank_id,
        "memory_retrieval_status": analysis.memory_retrieval_status,
        "ai_execution_status": analysis.ai_execution_status,
        "database_persistence_status": "persisted",
        "database_engine": settings.database_engine_name,
        "llm_provider_used": analysis.llm_provider_used,
        "llm_model_used": analysis.llm_model_used,
        "groq_model_used": analysis.groq_model_used,
        "pipeline_trace": analysis.pipeline_trace,
        "execution_timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/reset")
async def reset_demo_workspace(db: AsyncSession = Depends(get_db)):
    data = await ensure_demo_workspace(db)
    await reset_demo_deals(db, data["business"].id)
    return {
        "status": "reset_complete",
        "business_id": data["business"].id,
        "business_name": data["business"].name,
        "note": "Demo deals and local audit logs cleared. Hindsight bank retains server-side memories unless purged on Hindsight server.",
    }
