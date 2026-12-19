import pytest
from app.services.llm_service import LLMService, LLMServiceError
from app.services.memory_service import HindsightServiceError, MemoryService


@pytest.mark.asyncio
async def test_full_platform_workflows_and_failures(test_env, monkeypatch):
    client = test_env["client"]

    # Onboard business & update policy
    biz = (
        await client.post(
            "/api/businesses",
            json={
                "name": "Apex Precision Works",
                "industry": "Machining",
                "location": "Chennai",
                "currency": "₹",
                "negotiation_style": "aggressive-cost",
                "target_margin_pct": 22.0,
                "max_price_tolerance_pct": 4.0,
                "preferred_payment_terms": "Net 60",
            },
        )
    ).json()
    headers = {"X-Business-Id": biz["id"], "X-Business-Key": biz["workspace_key"]}

    updated = await client.patch(
        "/api/businesses/current",
        headers=headers,
        json={"max_price_tolerance_pct": 6.0},
    )
    assert updated.status_code == 200
    assert updated.json()["max_price_tolerance_pct"] == 6.0

    # Create supplier, create deal, close deal outcome -> retains to Hindsight
    sup = (
        await client.post(
            "/api/suppliers",
            headers=headers,
            json={"name": "Kaveri Bearings", "category": "Bearings", "payment_terms": "Net 30"},
        )
    ).json()

    deal = (
        await client.post(
            "/api/deals",
            headers=headers,
            json={
                "supplier_id": sup["id"],
                "title": "6205 Ball Bearings Batch",
                "item_name": "6205 Deep Groove Bearing",
                "unit": "piece",
                "quantity": 200,
                "quoted_price": 150.0,
                "target_price": 125.0,
            },
        )
    ).json()

    closed = await client.patch(
        f"/api/deals/{deal['id']}/outcome",
        headers=headers,
        json={
            "status": "closed_won",
            "final_price": 135.0,
            "outcome_notes": "Agreed on ₹135 with Net 60.",
            "retain_to_hindsight": True,
        },
    )
    assert closed.status_code == 200
    assert closed.json()["hindsight_retained"] is True
    assert closed.json()["final_price"] == 135.0

    # Simulate Counteroffer Engine using recalled Hindsight ₹135 price
    sim = await client.post(
        "/api/negotiations/simulate",
        headers=headers,
        json={
            "supplier_id": sup["id"],
            "quoted_price": 160.0,
            "target_price": 135.0,
            "quantity": 200,
            "payment_terms": "Net 60",
            "bulk_discount_lever": True,
            "early_payment_lever": False,
        },
    )
    assert sim.status_code == 200
    sim_body = sim.json()
    assert sim_body["previous_negotiated_price"] == 135.0
    assert len(sim_body["rounds"]) == 3

    # Memory analytics & bank items endpoint
    items = await client.get("/api/memory/items", headers=headers)
    assert items.status_code == 200
    assert len(items.json()["items"]) >= 1

    analytics = await client.get("/api/memory/analytics", headers=headers)
    assert analytics.status_code == 200
    assert len(analytics.json()["operations_breakdown"]) >= 1

    # Simulate LLM upstream API failure (502)
    async def fail_llm(self, **kwargs):
        raise LLMServiceError("Simulated LLM 502 upstream failure", status_code=502, code="llm_api_failure", provider="gemini")

    monkeypatch.setattr(LLMService, "generate_negotiation_strategy", fail_llm)
    failed_analyze = await client.post(
        "/api/negotiations/analyze",
        headers=headers,
        json={"supplier_id": sup["id"], "quoted_price": 160.0},
    )
    assert failed_analyze.status_code == 502
    assert failed_analyze.json()["service"] == "gemini"

    # Simulate Hindsight upstream failure (503)
    async def fail_recall(self, **kwargs):
        raise HindsightServiceError("Simulated Hindsight outage", status_code=503, code="hindsight_recall_error")

    monkeypatch.setattr(MemoryService, "recall_supplier_memories", fail_recall)
    failed_recall = await client.post(
        "/api/memory/recall",
        headers=headers,
        json={"query": "bearings"},
    )
    assert failed_recall.status_code == 503
    assert failed_recall.json()["service"] == "hindsight"
