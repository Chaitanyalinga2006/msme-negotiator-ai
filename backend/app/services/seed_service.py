import hashlib
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import compute_business_access_key, slugify_identifier
from app.models.entities import Business, Deal, MemoryAuditLog, NegotiationMessage, Supplier


DEMO_BUSINESS_NAME = "ABC Manufacturing"
DEMO_SUPPLIER_NAME = "XYZ Components"


async def ensure_demo_workspace(db: AsyncSession) -> dict:
    """
    Create or retrieve the isolated demo business workspace (ABC Manufacturing)
    and primary demo supplier (XYZ Components). Clearly marked is_demo=True.
    Does NOT fake Hindsight memories or pre-bake deal outcomes.
    """
    res = await db.execute(select(Business).where(Business.name == DEMO_BUSINESS_NAME))
    business = res.scalar_one_or_none()

    if business is None:
        business = Business(
            name=DEMO_BUSINESS_NAME,
            industry="Precision Auto & Industrial Manufacturing",
            location="Pune, India",
            currency="₹",
            negotiation_style="collaborative-firm",
            target_margin_pct=20.0,
            max_price_tolerance_pct=5.0,
            preferred_payment_terms="Net 45",
            hindsight_bank_id=f"msme-{slugify_identifier(DEMO_BUSINESS_NAME)}-demo",
            access_key_hash="",
            is_demo=True,
        )
        db.add(business)
        await db.flush()
        raw_key = compute_business_access_key(business.id)
        business.access_key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        await db.commit()
        await db.refresh(business)

    sup_res = await db.execute(
        select(Supplier).where(
            Supplier.business_id == business.id,
            Supplier.name == DEMO_SUPPLIER_NAME,
        )
    )
    supplier = sup_res.scalar_one_or_none()
    if supplier is None:
        supplier = Supplier(
            business_id=business.id,
            name=DEMO_SUPPLIER_NAME,
            category="CNC Machined Fasteners & Sub-assemblies",
            contact_email="sales@xyzcomponents.in",
            contact_phone="+91-98200-11223",
            payment_terms="Net 30",
            lead_time_days=12,
            reliability_score=88.0,
            notes="Primary machined components vendor for ABC Manufacturing.",
            is_demo=True,
        )
        db.add(supplier)
        await db.flush()

    # Add realistic secondary demo suppliers for dashboard/comparison analytics
    secondary_suppliers = [
        {
            "name": "Bharat Precision Castings",
            "category": "Die-Cast Housings",
            "contact_email": "quotes@bharatcastings.in",
            "payment_terms": "Net 45",
            "lead_time_days": 18,
            "reliability_score": 91.0,
            "notes": "Consistent quality, open to quarterly volume rebates.",
        },
        {
            "name": "Apex Industrial Packaging",
            "category": "Corrugated & Export Packaging",
            "contact_email": "orders@apexpack.in",
            "payment_terms": "Net 30",
            "lead_time_days": 7,
            "reliability_score": 84.0,
            "notes": "Fast turnaround; raw kraft paper surcharge fluctuates.",
        },
    ]
    for item in secondary_suppliers:
        existing = await db.execute(
            select(Supplier).where(
                Supplier.business_id == business.id,
                Supplier.name == item["name"],
            )
        )
        if existing.scalar_one_or_none() is None:
            db.add(
                Supplier(
                    business_id=business.id,
                    is_demo=True,
                    **item,
                )
            )

    await db.commit()
    await db.refresh(supplier)

    return {
        "business": business,
        "primary_supplier": supplier,
        "workspace_key": compute_business_access_key(business.id),
    }


async def reset_demo_deals(db: AsyncSession, business_id: str) -> None:
    """Clear demo deals, negotiation messages, and audit logs for a clean demo re-run."""
    await db.execute(
        delete(NegotiationMessage).where(NegotiationMessage.business_id == business_id)
    )
    await db.execute(
        delete(Deal).where(Deal.business_id == business_id, Deal.is_demo.is_(True))
    )
    await db.execute(
        delete(MemoryAuditLog).where(MemoryAuditLog.business_id == business_id)
    )
    await db.commit()
