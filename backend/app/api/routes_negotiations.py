from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import get_current_business
from app.models.entities import Business, Supplier
from app.schemas.api import (
    CounterofferSimulateRequest,
    NegotiationAnalyzeRequest,
    NegotiationAnalyzeResponse,
)
from app.services.memory_service import HindsightServiceError, MemoryService
from app.services.negotiation_agent import NegotiationAgentService

router = APIRouter(prefix="/api/negotiations", tags=["AI Negotiation Agent"])


@router.post("/analyze", response_model=NegotiationAnalyzeResponse)
async def analyze_negotiation(
    payload: NegotiationAnalyzeRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    sup_res = await db.execute(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.business_id == business.id,
        )
    )
    supplier = sup_res.scalar_one_or_none()
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in this business workspace.",
        )

    agent = NegotiationAgentService()
    return await agent.analyze_negotiation(
        db=db,
        business=business,
        supplier=supplier,
        payload=payload,
    )


@router.post("/simulate")
async def simulate_counteroffer_ladder(
    payload: CounterofferSimulateRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    """
    Smart Counteroffer Engine: calculates a structured concession ladder grounded
    in live Hindsight historical memories (when Hindsight is reachable) + business
    margin & tolerance policies.
    """
    sup_res = await db.execute(
        select(Supplier).where(
            Supplier.id == payload.supplier_id,
            Supplier.business_id == business.id,
        )
    )
    supplier = sup_res.scalar_one_or_none()
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in this business workspace.",
        )

    memory_svc = MemoryService()
    retrieved_memories = []
    hindsight_status = "unconfigured"
    if memory_svc.is_configured:
        try:
            retrieved_memories = await memory_svc.recall_supplier_memories(
                business=business,
                query=f"Previous negotiated prices and concessions for {supplier.name}",
                supplier_name=supplier.name,
                supplier_id=supplier.id,
                budget="low",
                db=db,
            )
            hindsight_status = "connected"
        except HindsightServiceError as exc:
            hindsight_status = f"unavailable: {exc.message}"

    previous_price = MemoryService.extract_previous_negotiated_price(retrieved_memories)

    quoted = payload.quoted_price
    target = min(payload.target_price, quoted)

    # Anchor calculation: incorporate previous negotiated benchmark + non-price levers
    anchor_base = previous_price if previous_price and previous_price < quoted else target
    lever_discount = 0.0
    if payload.bulk_discount_lever:
        lever_discount += 0.025
    if payload.early_payment_lever:
        lever_discount += 0.02

    opening_offer = round(max(0.01, anchor_base * (1.0 - lever_discount)), 2)
    opening_offer = min(opening_offer, round(quoted * 0.92, 2))

    # Recommended mid-point adjusted by business tolerance
    tolerance_ceiling = (
        round(previous_price * (1.0 + business.max_price_tolerance_pct / 100.0), 2)
        if previous_price
        else round((target + quoted) / 2, 2)
    )
    recommended = round(min(quoted, max(opening_offer, (opening_offer + tolerance_ceiling) / 2)), 2)
    walk_away = round(min(quoted, max(recommended, tolerance_ceiling)), 2)

    rounds = [
        {
            "round": 1,
            "label": "Opening Anchor",
            "price": opening_offer,
            "savings_per_unit": round(quoted - opening_offer, 2),
            "total_savings": round((quoted - opening_offer) * payload.quantity, 2),
            "tactic": "Anchor on historical/target benchmark + volume commitment",
        },
        {
            "round": 2,
            "label": "AI Recommended Counter",
            "price": recommended,
            "savings_per_unit": round(quoted - recommended, 2),
            "total_savings": round((quoted - recommended) * payload.quantity, 2),
            "tactic": f"Enforce {business.max_price_tolerance_pct}% max tolerance ceiling with {payload.payment_terms}",
        },
        {
            "round": 3,
            "label": "Walk-Away Ceiling",
            "price": walk_away,
            "savings_per_unit": round(quoted - walk_away, 2),
            "total_savings": round((quoted - walk_away) * payload.quantity, 2),
            "tactic": "Escalate to dual-sourcing if supplier exceeds this threshold",
        },
    ]

    return {
        "business_id": business.id,
        "supplier_id": supplier.id,
        "supplier_name": supplier.name,
        "currency": business.currency,
        "quoted_price": quoted,
        "target_price": target,
        "previous_negotiated_price": previous_price,
        "hindsight_status": hindsight_status,
        "memories_used": len(retrieved_memories),
        "rounds": rounds,
    }
