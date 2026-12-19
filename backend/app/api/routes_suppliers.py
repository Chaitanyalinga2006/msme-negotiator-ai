from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import get_current_business
from app.models.entities import Business, Supplier
from app.schemas.api import SupplierCreate, SupplierResponse, SupplierUpdate

router = APIRouter(prefix="/api/suppliers", tags=["Suppliers"])


@router.get("", response_model=list[SupplierResponse])
async def list_suppliers(
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Supplier)
        .where(Supplier.business_id == business.id)
        .order_by(Supplier.created_at.desc())
    )
    return list(res.scalars().all())


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    payload: SupplierCreate,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(Supplier).where(
            Supplier.business_id == business.id,
            Supplier.name == payload.name.strip(),
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Supplier '{payload.name}' already exists in {business.name}.",
        )

    supplier = Supplier(
        business_id=business.id,
        name=payload.name.strip(),
        category=payload.category.strip(),
        contact_email=payload.contact_email.strip(),
        contact_phone=payload.contact_phone.strip(),
        payment_terms=payload.payment_terms.strip(),
        lead_time_days=payload.lead_time_days,
        reliability_score=payload.reliability_score,
        notes=payload.notes.strip(),
        is_demo=payload.is_demo,
    )
    db.add(supplier)
    await db.commit()
    await db.refresh(supplier)
    return supplier


@router.get("/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: str,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.business_id == business.id,
        )
    )
    supplier = res.scalar_one_or_none()
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in this business workspace.",
        )
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: str,
    payload: SupplierUpdate,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.business_id == business.id,
        )
    )
    supplier = res.scalar_one_or_none()
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in this business workspace.",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)

    await db.commit()
    await db.refresh(supplier)
    return supplier


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_supplier(
    supplier_id: str,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.business_id == business.id,
        )
    )
    supplier = res.scalar_one_or_none()
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found in this business workspace.",
        )
    await db.delete(supplier)
    await db.commit()
