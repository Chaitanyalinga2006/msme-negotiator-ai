from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api import (
    routes_businesses,
    routes_deals,
    routes_demo,
    routes_health,
    routes_memory,
    routes_negotiations,
    routes_reports,
    routes_suppliers,
)
from app.core.config import get_settings
from app.core.database import init_db
from app.services.groq_service import GroqServiceError
from app.services.llm_service import LLMServiceError
from app.services.memory_service import HindsightServiceError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Autonomous MSME Procurement & Supply-Chain Negotiation AI powered by "
            "Hindsight persistent memory and Groq API inference."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(HindsightServiceError)
    async def hindsight_exception_handler(_req: Request, exc: HindsightServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.code,
                "service": "hindsight",
                "detail": exc.message,
            },
        )

    @app.exception_handler(LLMServiceError)
    async def llm_exception_handler(_req: Request, exc: LLMServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.code,
                "service": exc.provider,
                "detail": exc.message,
            },
        )

    @app.exception_handler(GroqServiceError)
    async def groq_exception_handler(_req: Request, exc: GroqServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.code,
                "service": "groq",
                "detail": exc.message,
            },
        )

    app.include_router(routes_health.router)
    app.include_router(routes_businesses.router)
    app.include_router(routes_suppliers.router)
    app.include_router(routes_deals.router)
    app.include_router(routes_negotiations.router)
    app.include_router(routes_memory.router)
    app.include_router(routes_reports.router)
    app.include_router(routes_demo.router)

    @app.get("/")
    async def root():
        return {
            "service": settings.app_name,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
