import pytest
from app.core.database import build_engine, get_db
from app.main import create_app
from app.services.llm_service import LLMService
from app.services.memory_service import HindsightServiceError, MemoryService
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@pytest.mark.asyncio
async def test_hindsight_retention_recall_persistence_and_business_isolation(test_env, monkeypatch):
    client = test_env["client"]

    # Stub Groq inference so full Two-Negotiation Demo pipeline executes end-to-end
    async def fake_groq_strategy(
        self,
        *,
        business_context,
        supplier_context,
        deal_context,
        retrieved_memories,
        hindsight_reflection,
        previous_negotiated_price,
    ):
        assert previous_negotiated_price == 90.0, "Second deal MUST extract ₹90 from Hindsight memory!"
        assert len(retrieved_memories) >= 1
        return {
            "opening_counteroffer": 90.0,
            "recommended_counteroffer": 94.5,
            "walk_away_price": 99.0,
            "reasoning": (
                f"In our previous closed deal retrieved from Hindsight, {supplier_context['name']} "
                f"settled at ₹{previous_negotiated_price:.2f} (down from ₹100). Their new ₹110 quote "
                f"represents a +22.2% jump, exceeding {business_context['name']}'s "
                f"{business_context['max_price_tolerance_pct']}% tolerance."
            ),
            "evidence_points": [
                "Previous closed deal settled at ₹90.00/unit",
                "Current quote ₹110.00 is +22.2% above last negotiated price",
            ],
            "non_price_levers": ["Confirm 500-unit quarterly commitment", "Keep Net 45 payment terms"],
            "draft_reply_to_supplier": (
                "Thank you for the ₹110 quote. Given our previous agreed rate of ₹90/unit and "
                "500-unit commitment, we propose ₹94.50/unit on Net 45 terms."
            ),
            "confidence_score": 0.92,
            "model_used": "llama-3.3-70b-versatile",
        }

    monkeypatch.setattr(LLMService, "generate_negotiation_strategy", fake_groq_strategy)

    # 1. Setup ABC Manufacturing & run FIRST DEAL (₹100 quote, ₹80 target, ₹90 final)
    setup_res = await client.post("/api/demo/setup")
    assert setup_res.status_code == 200
    biz_abc = setup_res.json()["business"]

    deal1 = await client.post("/api/demo/first-deal")
    assert deal1.status_code == 200
    d1_body = deal1.json()
    assert d1_body["quoted_price"] == 100.0
    assert d1_body["target_price"] == 80.0
    assert d1_body["final_negotiated_price"] == 90.0

    # 2. Create a completely separate Business B and verify Hindsight bank isolation
    biz_other = (
        await client.post(
            "/api/businesses",
            json={"name": "Completely Separate Corp", "industry": "Textiles"},
        )
    ).json()
    recall_other = await client.post(
        "/api/memory/recall",
        headers={"X-Business-Id": biz_other["id"], "X-Business-Key": biz_other["workspace_key"]},
        json={"query": "XYZ Components ₹90", "supplier_name": "XYZ Components"},
    )
    assert recall_other.status_code == 200
    assert len(recall_other.json()["results"]) == 0, "Other business MUST NOT recall ABC Manufacturing's memories!"

    # 3. Simulate a fresh backend restart (new FastAPI app + new DB engine pointing to same DB & Hindsight store)
    engine2 = build_engine(f"sqlite+aiosqlite:///{test_env['db_path'].as_posix()}")
    session_factory2 = async_sessionmaker(bind=engine2, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db_2():
        async with session_factory2() as session:
            yield session

    app2 = create_app()
    app2.dependency_overrides[get_db] = override_get_db_2

    async with AsyncClient(transport=ASGITransport(app=app2), base_url="http://test") as restarted_client:
        # 4. Run SECOND DEAL (₹110 quote with XYZ Components) after restart
        deal2 = await restarted_client.post("/api/demo/second-deal", json={"quoted_price": 110.0})
        assert deal2.status_code == 200
        d2 = deal2.json()

        assert d2["current_supplier_quote"] == 110.0
        assert d2["previous_negotiated_price"] == 90.0
        assert len(d2["retrieved_memory"]) >= 1
        assert "90" in d2["hindsight_reflection"]
        assert d2["ai_generated_counteroffer"]["recommended_counteroffer"] == 94.5
        assert "₹90.00" in d2["reasoning"]

        # Verify dashboard KPIs & CSV export
        headers_abc = {
            "X-Business-Id": biz_abc["id"],
            "X-Business-Key": biz_abc["workspace_key"],
        }
        dash = await restarted_client.get("/api/reports/dashboard", headers=headers_abc)
        assert dash.status_code == 200
        assert dash.json()["kpis"]["closed_won_deals"] >= 1
        assert dash.json()["kpis"]["total_savings"] >= 5000.0

        csv_res = await restarted_client.get("/api/reports/export.csv", headers=headers_abc)
        assert csv_res.status_code == 200
        assert "XYZ Components" in csv_res.text

    await engine2.dispose()


@pytest.mark.asyncio
async def test_second_deal_uses_recalled_memory_when_groq_reflection_is_rate_limited(test_env, monkeypatch):
    client = test_env["client"]
    await client.post("/api/demo/setup")
    deal1 = await client.post("/api/demo/first-deal")
    assert deal1.status_code == 200

    async def rate_limited_reflection(self, **kwargs):
        raise HindsightServiceError(
            "Provider quota exhausted: Groq HTTP 429 rate limit reached.",
            status_code=503,
            code="hindsight_reflect_error",
        )

    async def rate_limited_retention(self, **kwargs):
        raise HindsightServiceError(
            "Fact extraction deferred by Groq provider quota: HTTP 429 rate limit reached.",
            status_code=503,
            code="hindsight_retain_error",
        )

    captured = {}

    async def capture_groq_strategy(
        self,
        *,
        business_context,
        supplier_context,
        deal_context,
        retrieved_memories,
        hindsight_reflection,
        previous_negotiated_price,
    ):
        captured["previous_negotiated_price"] = previous_negotiated_price
        captured["retrieved_memories"] = retrieved_memories
        captured["reflection"] = hindsight_reflection
        return {
            "opening_counteroffer": 90.0,
            "recommended_counteroffer": 94.5,
            "walk_away_price": 99.0,
            "acceptable_range_min": 90.0,
            "acceptable_range_max": 99.0,
            "reasoning": "Use the recalled ₹90 historical final price as the anchor.",
            "historical_facts": ["The prior final negotiated price was ₹90.00."],
            "ai_estimates": [],
            "evidence_points": ["Prior Hindsight memory records ₹90.00."],
            "non_price_levers": ["Confirm repeat volume."],
            "draft_reply_to_supplier": "We propose ₹94.50 based on the previous order.",
            "risk_level": "medium",
            "confidence_level": "medium",
            "confidence_score": 0.75,
            "model_used": "openai/gpt-oss-120b",
            "provider_used": "groq",
        }

    monkeypatch.setattr(MemoryService, "reflect_on_negotiation_history", rate_limited_reflection)
    monkeypatch.setattr(MemoryService, "retain_negotiation_memory", rate_limited_retention)
    monkeypatch.setattr(LLMService, "generate_negotiation_strategy", capture_groq_strategy)
    response = await client.post("/api/demo/second-deal", json={"quoted_price": 110.0})

    assert response.status_code == 200
    result = response.json()
    assert result["previous_negotiated_price"] == 90.0
    assert captured["previous_negotiated_price"] == 90.0
    assert captured["retrieved_memories"]
    assert "rate-limited by Groq" in captured["reflection"]
    reflection_step = next(step for step in result["pipeline_trace"] if step["step"] == "hindsight_reflect")
    assert reflection_step["status"] == "degraded"
    assert "actual recalled memories" in reflection_step["detail"]
    retention_step = next(
        step for step in result["pipeline_trace"] if step["step"] == "hindsight_retain_quote_event"
    )
    assert retention_step["status"] == "degraded"
    assert result["ai_execution_status"] == "completed_with_warnings"
