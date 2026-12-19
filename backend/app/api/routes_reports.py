import csv
import io
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.core.database import get_db
from app.core.security import get_current_business
from app.models.entities import Business, Deal, MemoryAuditLog, Supplier

router = APIRouter(prefix="/api/reports", tags=["Dashboard & Reports"])


@router.get("/dashboard")
async def get_dashboard_summary(
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    suppliers_res = await db.execute(
        select(Supplier).where(Supplier.business_id == business.id)
    )
    suppliers = list(suppliers_res.scalars().all())

    deals_res = await db.execute(
        select(Deal)
        .options(selectinload(Deal.supplier))
        .where(Deal.business_id == business.id)
        .order_by(Deal.created_at.asc())
    )
    deals = list(deals_res.scalars().all())

    audit_res = await db.execute(
        select(MemoryAuditLog).where(MemoryAuditLog.business_id == business.id)
    )
    audit_logs = list(audit_res.scalars().all())

    closed_won = [d for d in deals if d.status == "closed_won" and d.final_price is not None]
    active_deals = [d for d in deals if d.status in ("open", "negotiating")]

    total_savings = 0.0
    concession_pcts = []
    deal_timeline = []

    for d in deals:
        effective_price = d.final_price if d.final_price is not None else d.ai_recommended_counteroffer
        savings = 0.0
        if d.status == "closed_won" and d.final_price is not None:
            savings = max(0.0, (d.quoted_price - d.final_price) * d.quantity)
            total_savings += savings
            if d.quoted_price > 0:
                concession_pcts.append(((d.quoted_price - d.final_price) / d.quoted_price) * 100.0)

        deal_timeline.append(
            {
                "id": d.id,
                "title": d.title,
                "supplier_name": d.supplier.name if d.supplier else "Unknown",
                "quoted_price": d.quoted_price,
                "target_price": d.target_price,
                "recommended_counteroffer": d.ai_recommended_counteroffer,
                "final_price": d.final_price,
                "effective_price": effective_price,
                "savings": round(savings, 2),
                "status": d.status,
                "hindsight_retained": d.hindsight_retained,
                "created_at": d.created_at.isoformat(),
            }
        )

    supplier_breakdown = []
    for sup in suppliers:
        sup_deals = [d for d in deals if d.supplier_id == sup.id]
        sup_won = [d for d in sup_deals if d.status == "closed_won" and d.final_price is not None]
        sup_savings = sum(max(0.0, (d.quoted_price - (d.final_price or d.quoted_price)) * d.quantity) for d in sup_won)
        last_final = sup_won[-1].final_price if sup_won else None
        supplier_breakdown.append(
            {
                "supplier_id": sup.id,
                "supplier_name": sup.name,
                "category": sup.category,
                "deals_count": len(sup_deals),
                "won_count": len(sup_won),
                "last_negotiated_price": last_final,
                "total_savings": round(sup_savings, 2),
                "reliability_score": sup.reliability_score,
            }
        )

    avg_concession = round(sum(concession_pcts) / len(concession_pcts), 2) if concession_pcts else 0.0
    successful_retains = sum(
        1 for l in audit_logs if l.operation == "retain" and l.status == "success"
    )
    successful_recalls = sum(
        1 for l in audit_logs if l.operation == "recall" and l.status == "success"
    )
    successful_reflects = sum(
        1 for l in audit_logs if l.operation == "reflect" and l.status == "success"
    )

    return {
        "business": {
            "id": business.id,
            "name": business.name,
            "currency": business.currency,
            "hindsight_bank_id": business.hindsight_bank_id,
            "negotiation_style": business.negotiation_style,
            "is_demo": business.is_demo,
        },
        "kpis": {
            "total_deals": len(deals),
            "active_deals": len(active_deals),
            "closed_won_deals": len(closed_won),
            "total_suppliers": len(suppliers),
            "total_savings": round(total_savings, 2),
            "avg_concession_pct": avg_concession,
            "hindsight_retains": successful_retains,
            "hindsight_recalls": successful_recalls,
            "hindsight_reflects": successful_reflects,
        },
        "deal_timeline": deal_timeline,
        "supplier_breakdown": supplier_breakdown,
    }


@router.get("/export.csv")
async def export_negotiations_csv(
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    deals_res = await db.execute(
        select(Deal)
        .options(selectinload(Deal.supplier))
        .where(Deal.business_id == business.id)
        .order_by(Deal.created_at.desc())
    )
    deals = list(deals_res.scalars().all())

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Deal ID",
            "Business",
            "Supplier",
            "Item",
            "Quantity",
            "Unit",
            "Quoted Price",
            "Target Price",
            "AI Recommended Counteroffer",
            "Final Negotiated Price",
            "Total Savings",
            "Status",
            "Hindsight Retained",
            "Created At",
        ]
    )
    for d in deals:
        savings = (
            max(0.0, (d.quoted_price - d.final_price) * d.quantity)
            if d.status == "closed_won" and d.final_price is not None
            else 0.0
        )
        writer.writerow(
            [
                d.id,
                business.name,
                d.supplier.name if d.supplier else "",
                d.item_name,
                d.quantity,
                d.unit,
                d.quoted_price,
                d.target_price,
                d.ai_recommended_counteroffer or "",
                d.final_price or "",
                round(savings, 2),
                d.status,
                d.hindsight_retained,
                d.created_at.isoformat(),
            ]
        )

    buffer.seek(0)
    filename = f"msme-negotiations-{business.id[:8]}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
