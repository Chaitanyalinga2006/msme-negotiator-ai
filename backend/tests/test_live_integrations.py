"""
Live integration tests against real external PostgreSQL, Hindsight, and LLM providers.
Tests are explicitly skipped (never faked) unless the live service/credential is present.
"""

import asyncio
import os
import socket
import uuid
import pytest
from app.core.config import get_settings
from app.models.entities import Business
from app.services.llm_service import LLMService
from app.services.memory_service import MemoryService


def _port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


settings = get_settings()
LIVE_POSTGRES = _port_open("127.0.0.1", 5432)
LIVE_HINDSIGHT = _port_open("127.0.0.1", 8888) or bool(settings.hindsight_api_key.strip())
ACTIVE_PROVIDER = settings.llm_provider
HAS_ACTIVE_LLM_KEY = bool(
    (ACTIVE_PROVIDER == "gemini" and settings.gemini_api_key.strip())
    or (ACTIVE_PROVIDER == "openrouter" and settings.openrouter_api_key.strip())
    or (ACTIVE_PROVIDER == "groq" and settings.groq_api_key.strip())
)


@pytest.mark.asyncio
@pytest.mark.skipif(not LIVE_POSTGRES, reason="BLOCKED: PostgreSQL not reachable on localhost:5432")
async def test_live_postgresql_connection_and_schema():
    from sqlalchemy import inspect, text
    from app.core.database import Base, build_engine

    engine = build_engine(settings.database_url)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            res = await conn.execute(text("SELECT version()"))
            ver = res.scalar()
            assert "PostgreSQL" in ver

            table_names = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())
            for required in ("businesses", "suppliers", "deals", "negotiation_messages", "memory_audit_logs"):
                assert required in table_names
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.skipif(not LIVE_HINDSIGHT, reason="BLOCKED: Hindsight server not reachable on localhost:8888 and HINDSIGHT_API_KEY not set")
async def test_live_hindsight_health():
    svc = MemoryService()
    health = await svc.check_health()
    assert health["operational"] is True


@pytest.mark.asyncio
@pytest.mark.skipif(not LIVE_HINDSIGHT, reason="BLOCKED: Hindsight server not reachable on localhost:8888 and HINDSIGHT_API_KEY not set")
async def test_live_hindsight_bank_memory_lifecycle_and_isolation():
    memory = MemoryService()
    run_id = uuid.uuid4().hex
    supplier_name = f"Integration Supplier {run_id[:8]}"
    business = Business(
        id=str(uuid.uuid4()),
        name=f"Integration Business {run_id[:8]}",
        hindsight_bank_id=f"msme-integration-{run_id}",
        access_key_hash="unused",
    )
    isolated_business = Business(
        id=str(uuid.uuid4()),
        name=f"Isolated Business {run_id[:8]}",
        hindsight_bank_id=f"msme-isolated-{run_id}",
        access_key_hash="unused",
    )
    marker = f"live-memory-check-{run_id}"
    content = (
        f"Supplier {supplier_name} agreed to a final negotiated price of ₹90.00 "
        f"for the order. Verification marker: {marker}."
    )

    await memory.get_or_create_business_bank(business)
    await memory.get_or_create_business_bank(isolated_business)
    retained = await memory.retain_negotiation_memory(
        business=business,
        content=content,
        context="Live Hindsight integration verification",
        tags=[f"supplier:{supplier_name.lower().replace(' ', '-')}"],
        metadata={"final_negotiated_price": "90.00"},
        document_id=marker,
    )
    assert retained["success"] is True

    # Use a fresh SDK client to verify the retained memory survives the original request.
    reader = MemoryService()
    memories = []
    for _ in range(5):
        memories = await reader.recall_supplier_memory(
            business=business,
            query=f"What final negotiated price did supplier {supplier_name} accept?",
            supplier_name=supplier_name,
        )
        if any(supplier_name in item["text"] and "90.00" in item["text"] for item in memories):
            break
        await asyncio.sleep(2)
    assert any(supplier_name in item["text"] and "90.00" in item["text"] for item in memories)

    reflection = await reader.reflect_on_negotiation_history(
        business=business,
        query=f"Summarize the outcome and exact final price for {supplier_name}.",
        supplier_name=supplier_name,
        budget="low",
    )
    assert supplier_name in reflection["text"] and "90.00" in reflection["text"]

    isolated_memories = await reader.recall_supplier_memory(
        business=isolated_business,
        query=f"What final negotiated price did supplier {supplier_name} accept?",
    )
    assert not any(
        supplier_name in item["text"] or "90.00" in item["text"]
        for item in isolated_memories
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not HAS_ACTIVE_LLM_KEY,
    reason=f"BLOCKED BY MISSING CREDENTIALS: API key for LLM_PROVIDER='{ACTIVE_PROVIDER}' is not set",
)
async def test_live_llm_provider_authentication_and_inference():
    svc = LLMService()
    health = await svc.check_health()
    assert health["authenticated"] is True
    assert health["operational"] is True

    result = await svc.generate_negotiation_strategy(
        business_context={
            "name": "Integration Test Buyer",
            "industry": "Manufacturing",
            "currency": "₹",
            "negotiation_style": "collaborative-firm",
            "target_margin_pct": 18,
            "max_price_tolerance_pct": 5,
            "preferred_payment_terms": "Net 45",
        },
        supplier_context={
            "name": "Integration Test Supplier",
            "category": "Components",
            "payment_terms": "Net 30",
            "lead_time_days": 14,
            "reliability_score": 85,
        },
        deal_context={
            "item_name": "Aluminum housing",
            "quantity": 100,
            "unit": "piece",
            "quoted_price": 110,
            "target_price": 80,
            "supplier_message": "Quotation for repeat order.",
        },
        retrieved_memories=[
            {
                "memory_type": "experience",
                "text": "The supplier previously agreed to ₹90.00 for this item.",
            }
        ],
        hindsight_reflection="A previous order with this supplier closed at ₹90.00.",
        previous_negotiated_price=90.0,
    )
    assert result["provider_used"] == ACTIVE_PROVIDER
    assert result["model_used"] == settings.active_llm_model
    assert 0 < result["recommended_counteroffer"] <= 110
    assert result["reasoning"]
