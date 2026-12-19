from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.core.security import get_current_business
from app.models.entities import Business, Deal, NegotiationMessage, Supplier
from app.schemas.api import (
    DealCreate,
    DealDetailResponse,
    DealOutcomeUpdate,
    DealResponse,
    NegotiationMessageResponse,
)
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/deals", tags=["Deals"])


class AddDealMessageRequest(BaseModel):
    role: str = Field(..., pattern="^(supplier|buyer|system)$")
    content: str = Field(..., min_length=2)
    quoted_price: float | None = Field(default=None, gt=0)
    counteroffer_price: float | None = Field(default=None, gt=0)


def _to_deal_response(deal: Deal, supplier_name: str | None = None) -> DealResponse:
    return DealResponse(
        id=deal.id,
        session_id=deal.session_id,
        business_id=deal.business_id,
        supplier_id=deal.supplier_id,
        supplier_name=supplier_name or (deal.supplier.name if deal.supplier else None),
        title=deal.title,
        item_name=deal.item_name,
        unit=deal.unit,
        quantity=deal.quantity,
        quoted_price=deal.quoted_price,
        target_price=deal.target_price,
        ai_recommended_counteroffer=deal.ai_recommended_counteroffer,
        final_price=deal.final_price,
        status=deal.status,
        payment_terms=deal.payment_terms,
        delivery_days=deal.delivery_days,
        ai_reasoning=deal.ai_reasoning,
        retrieved_memory_summary=deal.retrieved_memory_summary,
        outcome_notes=deal.outcome_notes,
        hindsight_retained=deal.hindsight_retained,
        hindsight_document_id=deal.hindsight_document_id,
        is_demo=deal.is_demo,
        created_at=deal.created_at,
        updated_at=deal.updated_at,
        closed_at=deal.closed_at,
    )


@router.get("", response_model=list[DealResponse])
async def list_deals(
    status_filter: str | None = None,
    supplier_id: str | None = None,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Deal)
        .options(selectinload(Deal.supplier))
        .where(Deal.business_id == business.id)
        .order_by(Deal.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Deal.status == status_filter)
    if supplier_id:
        stmt = stmt.where(Deal.supplier_id == supplier_id)

    res = await db.execute(stmt)
    deals = res.scalars().all()
    return [_to_deal_response(d) for d in deals]


@router.post("", response_model=DealResponse, status_code=status.HTTP_201_CREATED)
async def create_deal(
    payload: DealCreate,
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

    if payload.idempotency_key:
        idem_res = await db.execute(
            select(Deal)
            .options(selectinload(Deal.supplier))
            .where(
                Deal.business_id == business.id,
                Deal.idempotency_key == payload.idempotency_key,
            )
        )
        existing_deal = idem_res.scalar_one_or_none()
        if existing_deal is not None:
            return _to_deal_response(existing_deal, supplier_name=supplier.name)

    deal = Deal(
        idempotency_key=payload.idempotency_key,
        business_id=business.id,
        supplier_id=supplier.id,
        title=payload.title.strip(),
        item_name=payload.item_name.strip(),
        unit=payload.unit.strip(),
        quantity=payload.quantity,
        quoted_price=payload.quoted_price,
        target_price=payload.target_price,
        status="open",
        payment_terms=payload.payment_terms or supplier.payment_terms,
        delivery_days=payload.delivery_days or supplier.lead_time_days,
        is_demo=payload.is_demo,
    )
    db.add(deal)
    await db.commit()
    await db.refresh(deal)
    return _to_deal_response(deal, supplier_name=supplier.name)


@router.get("/{deal_id}", response_model=DealDetailResponse)
async def get_deal_detail(
    deal_id: str,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Deal)
        .options(selectinload(Deal.supplier), selectinload(Deal.messages))
        .where(Deal.id == deal_id, Deal.business_id == business.id)
    )
    deal = res.scalar_one_or_none()
    if deal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found in this business workspace.",
        )
    base = _to_deal_response(deal)
    return DealDetailResponse(
        **base.model_dump(),
        messages=[NegotiationMessageResponse.model_validate(m) for m in deal.messages],
    )


@router.post("/{deal_id}/messages", response_model=NegotiationMessageResponse)
async def add_deal_message(
    deal_id: str,
    payload: AddDealMessageRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Deal).where(Deal.id == deal_id, Deal.business_id == business.id)
    )
    deal = res.scalar_one_or_none()
    if deal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found in this business workspace.",
        )

    msg = NegotiationMessage(
        deal_id=deal.id,
        business_id=business.id,
        role=payload.role,
        content=payload.content.strip(),
        quoted_price=payload.quoted_price,
        counteroffer_price=payload.counteroffer_price,
    )
    db.add(msg)
    if payload.quoted_price is not None:
        deal.quoted_price = payload.quoted_price
    await db.commit()
    await db.refresh(msg)
    return msg


@router.patch("/{deal_id}/outcome", response_model=DealResponse)
async def record_deal_outcome(
    deal_id: str,
    payload: DealOutcomeUpdate,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Deal)
        .options(selectinload(Deal.supplier), selectinload(Deal.messages))
        .where(Deal.id == deal_id, Deal.business_id == business.id)
    )
    deal = res.scalar_one_or_none()
    if deal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deal not found in this business workspace.",
        )

    if payload.status == "closed_won" and payload.final_price is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="final_price is required when closing a deal as closed_won.",
        )

    deal.status = payload.status
    if payload.final_price is not None:
        deal.final_price = payload.final_price
    if payload.payment_terms is not None:
        deal.payment_terms = payload.payment_terms
    if payload.delivery_days is not None:
        deal.delivery_days = payload.delivery_days
    deal.outcome_notes = payload.outcome_notes.strip()

    if payload.status in ("closed_won", "closed_lost"):
        deal.closed_at = datetime.now(timezone.utc)

    # Record outcome summary message in transcript
    outcome_msg = NegotiationMessage(
        deal_id=deal.id,
        business_id=business.id,
        role="system",
        content=(
            f"Deal updated to '{deal.status}'"
            + (
                f" at final negotiated price {business.currency}{deal.final_price:.2f}."
                if deal.final_price is not None
                else "."
            )
            + (f" Notes: {deal.outcome_notes}" if deal.outcome_notes else "")
        ),
        quoted_price=deal.quoted_price,
        counteroffer_price=deal.final_price,
    )
    db.add(outcome_msg)
    await db.commit()
    await db.refresh(deal)

    if payload.retain_to_hindsight and deal.supplier is not None:
        transcript = "\n".join(
            f"[{m.role.upper()}] {m.content}" for m in [*deal.messages, outcome_msg]
        )
        memory_svc = MemoryService()
        await memory_svc.ensure_business_bank(business, db=db)
        retain_res = await memory_svc.retain_deal_outcome(
            business=business,
            supplier=deal.supplier,
            deal=deal,
            conversation_transcript=transcript,
            db=db,
        )
        deal.hindsight_retained = True
        deal.hindsight_document_id = retain_res.get("document_id")
        await db.commit()
        await db.refresh(deal)

    return _to_deal_response(deal)
