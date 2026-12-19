import hashlib
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import (
    compute_business_access_key,
    get_current_business,
    slugify_identifier,
)
from app.models.entities import Business
from app.schemas.api import BusinessCreate, BusinessResponse, BusinessUpdate
from app.services.memory_service import HindsightServiceError, MemoryService

router = APIRouter(prefix="/api/businesses", tags=["Businesses"])


@router.get("", response_model=list[BusinessResponse])
async def list_businesses(
    include_demo: bool = True,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Business).order_by(Business.created_at.desc())
    if not include_demo:
        stmt = stmt.where(Business.is_demo.is_(False))
    result = await db.execute(stmt)
    businesses = result.scalars().all()
    return [
        BusinessResponse(
            **{
                **b.__dict__,
                "workspace_key": compute_business_access_key(b.id),
            }
        )
        for b in businesses
    ]


@router.post("", response_model=BusinessResponse, status_code=status.HTTP_201_CREATED)
async def create_business(
    payload: BusinessCreate,
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(Business).where(Business.name == payload.name.strip()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A business named '{payload.name}' already exists.",
        )

    short_suffix = uuid.uuid4().hex[:8]
    bank_id = f"msme-{slugify_identifier(payload.name)}-{short_suffix}"

    business = Business(
        name=payload.name.strip(),
        industry=payload.industry.strip(),
        location=payload.location.strip(),
        currency=payload.currency.strip(),
        negotiation_style=payload.negotiation_style,
        target_margin_pct=payload.target_margin_pct,
        max_price_tolerance_pct=payload.max_price_tolerance_pct,
        preferred_payment_terms=payload.preferred_payment_terms.strip(),
        hindsight_bank_id=bank_id,
        access_key_hash="",
        is_demo=payload.is_demo,
    )
    db.add(business)
    await db.flush()

    raw_key = compute_business_access_key(business.id)
    business.access_key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    await db.commit()
    await db.refresh(business)

    # Provision isolated Hindsight memory bank & retain initial business preferences if Hindsight is available
    memory_svc = MemoryService()
    if memory_svc.is_configured:
        try:
            await memory_svc.ensure_business_bank(business, db=db)
            await memory_svc.retain_business_preferences(business=business, db=db)
        except HindsightServiceError:
            # Business DB onboarding succeeds even if Hindsight server isn't started yet;
            # bank provisioning will automatically retry on first negotiation/memory op.
            pass

    return BusinessResponse(**{**business.__dict__, "workspace_key": raw_key})


@router.get("/current", response_model=BusinessResponse)
async def get_current_business_profile(
    business: Business = Depends(get_current_business),
):
    return BusinessResponse(
        **{
            **business.__dict__,
            "workspace_key": compute_business_access_key(business.id),
        }
    )


@router.patch("/current", response_model=BusinessResponse)
async def update_current_business_profile(
    payload: BusinessUpdate,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(business, field, value)

    await db.commit()
    await db.refresh(business)

    memory_svc = MemoryService()
    if memory_svc.is_configured:
        try:
            await memory_svc.ensure_business_bank(business, db=db)
            await memory_svc.retain_business_preferences(business=business, db=db)
        except HindsightServiceError:
            pass

    return BusinessResponse(
        **{
            **business.__dict__,
            "workspace_key": compute_business_access_key(business.id),
        }
    )
