import pytest
from app.services.llm_service import LLMService, LLMServiceError
from app.services.memory_service import MemoryService


@pytest.mark.asyncio
async def test_missing_credentials_and_invalid_inputs(test_env, monkeypatch):
    client = test_env["client"]

    # 1. Invalid inputs produce 422
    bad_biz = await client.post("/api/businesses", json={"name": "X"})
    assert bad_biz.status_code == 422

    biz = (
        await client.post("/api/businesses", json={"name": "Delta Engineering"})
    ).json()
    headers = {"X-Business-Id": biz["id"], "X-Business-Key": biz["workspace_key"]}

    sup = (
        await client.post("/api/suppliers", headers=headers, json={"name": "Omega Alloys"})
    ).json()

    bad_quote = await client.post(
        "/api/negotiations/analyze",
        headers=headers,
        json={"supplier_id": sup["id"], "quoted_price": -50},
    )
    assert bad_quote.status_code == 422

    # 2. Missing LLM API key (default Gemini) returns explicit 503 diagnostic error
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        res = await client.post(
            "/api/negotiations/analyze",
            headers=headers,
            json={"supplier_id": sup["id"], "quoted_price": 120.0},
        )
        assert res.status_code == 503
        assert res.json()["error"] == "llm_unconfigured"
        assert res.json()["service"] == "gemini"

        # Verify OpenRouter unconfigured check does not silently switch providers
        or_health = await LLMService(provider="openrouter").check_health()
        assert or_health["configured"] is False
        assert or_health["status"] == "Not configured"
    finally:
        get_settings.cache_clear()

    # 3. Missing Hindsight Cloud API key reports Disconnected
    mem_svc = MemoryService(base_url="https://api.hindsight.ai", api_key="")
    assert mem_svc.is_configured is False
    health = await mem_svc.check_health()
    assert health["configured"] is False
    assert health["status"] == "Disconnected"

    # 4. Malformed LLM JSON raises LLMServiceError
    with pytest.raises(LLMServiceError):
        LLMService._parse_json("not valid json at all")
