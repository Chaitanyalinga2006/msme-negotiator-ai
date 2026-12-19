import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from app.core.database import build_engine, get_db
from app.main import create_app
from app.services.llm_service import LLMService
from app.services.negotiation_agent import NO_MEMORY_NOTICE


@pytest.mark.asyncio
async def test_no_memory_notice_and_idempotency_and_restart_persistence(test_env, monkeypatch):
    client = test_env["client"]

    # 1. Test no-memory transparency on a brand-new supplier with zero Hindsight history
    async def fake_groq_no_mem(
        self,
        *,
        business_context,
        supplier_context,
        deal_context,
        retrieved_memories,
        hindsight_reflection,
        previous_negotiated_price,
    ):
        assert previous_negotiated_price is None
        assert len(retrieved_memories) == 0
        return {
            "opening_counteroffer": 175.0,
            "recommended_counteroffer": 182.0,
            "walk_away_price": 192.0,
            "acceptable_range_min": 175.0,
            "acceptable_range_max": 190.0,
            "recommended_strategy": "Anchor on buyer target margin.",
            "reasoning": "Based strictly on current quotation and target margin.",
            "historical_facts": [],
            "ai_estimates": ["Suggested anchor ₹175–₹190"],
            "evidence_points": ["Current quote ₹200 vs target ₹175"],
            "non_price_levers": ["Net 45 terms"],
            "draft_reply_to_supplier": "We propose ₹182/unit.",
            "risk_level": "medium",
            "confidence_level": "medium",
            "confidence_score": 0.65,
            "model_used": "openai/gpt-oss-120b",
        }

    monkeypatch.setattr(LLMService, "generate_negotiation_strategy", fake_groq_no_mem)

    biz = (
        await client.post("/api/businesses", json={"name": "Fresh Start Industries"})
    ).json()
    headers = {"X-Business-Id": biz["id"], "X-Business-Key": biz["workspace_key"]}
    sup = (
        await client.post("/api/suppliers", headers=headers, json={"name": "New Vendor Co"})
    ).json()

    no_mem_res = await client.post(
        "/api/negotiations/analyze",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "item_name": "Steel Brackets",
            "quoted_price": 200.0,
            "target_price": 175.0,
            "idempotency_key": "idem-fresh-001",
        },
    )
    assert no_mem_res.status_code == 200
    body = no_mem_res.json()
    assert body["memory_retrieval_status"] == "no_historical_memories_found"
    assert NO_MEMORY_NOTICE in body["reasoning"]
    assert body["previous_negotiated_price"] is None

    # Repeat with same idempotency_key -> reuses same deal_id instead of duplicating
    no_mem_retry = await client.post(
        "/api/negotiations/analyze",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "item_name": "Steel Brackets",
            "quoted_price": 200.0,
            "target_price": 175.0,
            "idempotency_key": "idem-fresh-001",
        },
    )
    assert no_mem_retry.status_code == 200
    assert no_mem_retry.json()["deal_id"] == body["deal_id"]

    # 2. Cross-session & restart persistence test for Two-Deal Demo
    async def fake_groq_with_mem(
        self,
        *,
        business_context,
        supplier_context,
        deal_context,
        retrieved_memories,
        hindsight_reflection,
        previous_negotiated_price,
    ):
        assert previous_negotiated_price == 90.0
        assert len(retrieved_memories) >= 1
        return {
            "opening_counteroffer": 90.0,
            "recommended_counteroffer": 94.5,
            "walk_away_price": 99.0,
            "acceptable_range_min": 90.0,
            "acceptable_range_max": 98.0,
            "recommended_strategy": "Hold close to previous ₹90/unit benchmark.",
            "reasoning": f"Previous deal closed at ₹{previous_negotiated_price:.2f}.",
            "historical_facts": ["Deal #1 settled at ₹90.00/unit"],
            "ai_estimates": ["Acceptable range ₹90.00–₹98.00"],
            "evidence_points": ["+22.2% hike exceeds 5% tolerance"],
            "non_price_levers": ["500-unit commitment"],
            "draft_reply_to_supplier": "We counter at ₹94.50/unit based on prior ₹90 rate.",
            "risk_level": "low",
            "confidence_level": "high",
            "confidence_score": 0.91,
            "model_used": "openai/gpt-oss-120b",
        }

    monkeypatch.setattr(LLMService, "generate_negotiation_strategy", fake_groq_with_mem)

    deal1 = await client.post("/api/demo/first-deal", json={"idempotency_key": "demo-deal1-idem"})
    assert deal1.status_code == 200
    d1 = deal1.json()
    assert d1["original_quotation"] == 100.0
    assert d1["target_price"] == 80.0
    assert d1["final_negotiated_price"] == 90.0
    assert d1["database_persistence_status"] == "persisted"
    assert d1["memory_retention_status"] == "retained"

    # Simulate application restart (new engine + new FastAPI app + new session)
    engine2 = build_engine(f"sqlite+aiosqlite:///{test_env['db_path'].as_posix()}")
    session_factory2 = async_sessionmaker(bind=engine2, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db_2():
        async with session_factory2() as session:
            yield session

    app2 = create_app()
    app2.dependency_overrides[get_db] = override_get_db_2

    async with AsyncClient(transport=ASGITransport(app=app2), base_url="http://test") as restarted:
        deal2 = await restarted.post("/api/demo/second-deal", json={"quoted_price": 110.0})
        assert deal2.status_code == 200
        d2 = deal2.json()
        assert d2["session_id"] != d1["session_id"]
        assert d2["current_quotation"] == 110.0
        assert d2["previous_negotiated_price"] == 90.0
        assert d2["memory_retrieval_status"].startswith("retrieved_")
        assert d2["ai_execution_status"] == "completed"
        assert d2["ai_generated_counteroffer"]["recommended_counteroffer"] == 94.5

    await engine2.dispose()
