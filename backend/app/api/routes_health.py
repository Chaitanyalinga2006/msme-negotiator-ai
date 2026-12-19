from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.api import ServiceStatus, SystemDiagnosticsResponse
from app.services.groq_service import GroqService
from app.services.llm_service import LLMService
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/api/health", tags=["Health & Diagnostics"])


@router.get("", response_model=SystemDiagnosticsResponse)
async def get_system_health(db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    db_engine = settings.database_engine_name

    # Check Database (PostgreSQL primary)
    try:
        await db.execute(text("SELECT 1"))
        db_status = ServiceStatus(
            configured=True,
            reachable=True,
            authenticated=True,
            operational=True,
            status="Connected",
            detail=f"{db_engine} connected and responding.",
        )
    except Exception as exc:
        db_status = ServiceStatus(
            configured=True,
            reachable=False,
            authenticated=False,
            operational=False,
            status="Disconnected",
            detail=f"{db_engine} connection failed: {exc}",
        )

    memory_svc = MemoryService()
    hindsight_raw = await memory_svc.check_health()

    llm_svc = LLMService()
    llm_raw = await llm_svc.check_health()
    llm_status = ServiceStatus(
        configured=llm_raw["configured"],
        reachable=llm_raw["reachable"],
        authenticated=llm_raw["authenticated"],
        operational=llm_raw["operational"],
        status=llm_raw["status"],
        detail=llm_raw["detail"],
    )

    groq_raw = await GroqService().check_health()
    groq_status = ServiceStatus(
        configured=groq_raw["configured"],
        reachable=groq_raw["reachable"],
        authenticated=groq_raw["authenticated"],
        operational=groq_raw["operational"],
        status=groq_raw["status"],
        detail=groq_raw["detail"],
    )

    return SystemDiagnosticsResponse(
        app_name=settings.app_name,
        environment=settings.app_env,
        backend_status="Online",
        database_engine=db_engine,
        database=db_status,
        hindsight=ServiceStatus(**hindsight_raw),
        llm_provider=llm_status,
        active_llm_provider=llm_svc.provider,
        active_llm_model=llm_svc.active_model,
        groq=groq_status,
        active_groq_model=settings.groq_model,
    )
