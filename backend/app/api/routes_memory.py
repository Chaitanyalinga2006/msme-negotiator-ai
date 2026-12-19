from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import get_current_business, slugify_identifier
from app.models.entities import Business, MemoryAuditLog, Supplier
from app.schemas.api import (
    MemoryAuditLogResponse,
    MemoryQueryRequest,
    MemoryRetainRequest,
)
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/memory", tags=["Hindsight Memory Engine"])


@router.post("/provision")
async def provision_business_memory_bank(
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    memory_svc = MemoryService()
    result = await memory_svc.ensure_business_bank(business, db=db)
    await memory_svc.retain_business_preferences(business=business, db=db)
    return result


@router.post("/retain")
async def retain_memory_item(
    payload: MemoryRetainRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    tags = list(payload.tags)
    entities = [{"text": business.name, "type": "ORGANIZATION"}]

    if payload.supplier_id:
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
        tags.append(f"supplier:{slugify_identifier(supplier.name)}")
        entities.append({"text": supplier.name, "type": "ORGANIZATION"})

    memory_svc = MemoryService()
    await memory_svc.ensure_business_bank(business, db=db)
    return await memory_svc.retain_memory(
        business=business,
        content=payload.content.strip(),
        context=payload.context.strip(),
        tags=tags,
        entities=entities,
        supplier_id=payload.supplier_id,
        deal_id=payload.deal_id,
        db=db,
    )


@router.post("/recall")
async def recall_memories(
    payload: MemoryQueryRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    memory_svc = MemoryService()
    results = await memory_svc.recall_supplier_memories(
        business=business,
        query=payload.query.strip(),
        supplier_name=payload.supplier_name,
        budget=payload.budget,
        max_tokens=payload.max_tokens,
        db=db,
    )
    return {
        "bank_id": business.hindsight_bank_id,
        "business_id": business.id,
        "query": payload.query,
        "results": results,
    }


@router.post("/reflect")
async def reflect_on_memories(
    payload: MemoryQueryRequest,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    memory_svc = MemoryService()
    result = await memory_svc.reflect_negotiation_strategy(
        business=business,
        query=payload.query.strip(),
        supplier_name=payload.supplier_name,
        budget=payload.budget,
        db=db,
    )
    return {
        "bank_id": business.hindsight_bank_id,
        "business_id": business.id,
        "query": payload.query,
        **result,
    }


@router.get("/items")
async def list_bank_memories(
    limit: int = 50,
    offset: int = 0,
    business: Business = Depends(get_current_business),
):
    memory_svc = MemoryService()
    items = await memory_svc.list_bank_memories(business=business, limit=limit, offset=offset)
    return {
        "bank_id": business.hindsight_bank_id,
        "business_id": business.id,
        "items": items,
    }


@router.get("/audit-logs", response_model=list[MemoryAuditLogResponse])
async def get_memory_audit_logs(
    limit: int = 50,
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(MemoryAuditLog)
        .where(MemoryAuditLog.business_id == business.id)
        .order_by(MemoryAuditLog.created_at.desc())
        .limit(limit)
    )
    return list(res.scalars().all())


@router.get("/analytics")
async def get_memory_analytics(
    business: Business = Depends(get_current_business),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(
            MemoryAuditLog.operation,
            MemoryAuditLog.status,
            func.count(MemoryAuditLog.id),
            func.avg(MemoryAuditLog.latency_ms),
            func.sum(MemoryAuditLog.result_count),
        )
        .where(MemoryAuditLog.business_id == business.id)
        .group_by(MemoryAuditLog.operation, MemoryAuditLog.status)
    )
    rows = res.all()
    breakdown = [
        {
            "operation": op,
            "status": st,
            "count": int(cnt),
            "avg_latency_ms": round(float(avg_lat or 0.0), 2),
            "total_items": int(total_items or 0),
        }
        for op, st, cnt, avg_lat, total_items in rows
    ]

    recent_res = await db.execute(
        select(MemoryAuditLog)
        .where(MemoryAuditLog.business_id == business.id)
        .order_by(MemoryAuditLog.created_at.desc())
        .limit(20)
    )
    recent_logs = [MemoryAuditLogResponse.model_validate(r) for r in recent_res.scalars().all()]

    return {
        "business_id": business.id,
        "business_name": business.name,
        "hindsight_bank_id": business.hindsight_bank_id,
        "isolation_mode": "dedicated_bank_per_business",
        "operations_breakdown": breakdown,
        "recent_operations": recent_logs,
    }
