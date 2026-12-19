import asyncio
from types import SimpleNamespace

import httpx
import pytest
from app.models.entities import Business
from app.services.memory_service import HindsightServiceError, MemoryService
from app.services.provider_rate_limit import (
    get_retry_after_seconds,
    groq_request_slot,
    is_provider_rate_limited,
)


def test_rate_limit_parser_uses_retry_after_and_nested_groq_delay():
    response_error = SimpleNamespace(
        response=SimpleNamespace(headers=httpx.Headers({"Retry-After": "3.5"}))
    )
    assert get_retry_after_seconds(response_error) == 3.5

    hindsight_error = Exception(
        "Provider quota exhausted; HTTP 429: Please try again in 15.25s."
    )
    assert is_provider_rate_limited(hindsight_error)
    assert get_retry_after_seconds(hindsight_error) == 15.25


@pytest.mark.asyncio
async def test_groq_request_slot_serializes_concurrent_requests():
    active = 0
    peak_active = 0

    async def request():
        nonlocal active, peak_active
        async with groq_request_slot():
            active += 1
            peak_active = max(peak_active, active)
            await asyncio.sleep(0.01)
            active -= 1

    await asyncio.gather(request(), request(), request())
    assert peak_active == 1


@pytest.mark.asyncio
async def test_failed_hindsight_retain_is_audited_as_error(monkeypatch):
    class FailedRetainClient:
        async def aretain(self, **kwargs):
            return SimpleNamespace(success=False, items_count=1)

        async def aclose(self):
            return None

    service = MemoryService(
        base_url="http://localhost:8888",
        client_factory=lambda **kwargs: FailedRetainClient(),
    )
    audit_entries = []

    async def capture_audit(self, db, **kwargs):
        audit_entries.append(kwargs)

    monkeypatch.setattr(MemoryService, "_record_audit", capture_audit)
    business = Business(
        id="retain-failure-business",
        name="Retain Failure Business",
        hindsight_bank_id="retain-failure-bank",
        access_key_hash="unused",
    )

    with pytest.raises(HindsightServiceError):
        await service.retain_negotiation_memory(
            business=business,
            content="Supplier accepted a final price of 90.00.",
            context="Test failed retain response",
            document_id="retain-failure-document",
        )

    assert audit_entries[-1]["operation"] == "retain"
    assert audit_entries[-1]["status"] == "error"
