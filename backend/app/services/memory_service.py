import asyncio
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any
from weakref import WeakKeyDictionary
import httpx
import aiohttp
from hindsight_client import Hindsight
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.core.security import slugify_identifier
from app.models.entities import Business, Deal, MemoryAuditLog, Supplier
from app.services.provider_rate_limit import (
    MAX_PROVIDER_WAIT_SECONDS,
    exponential_backoff_seconds,
    get_retry_after_seconds,
    is_provider_rate_limited,
    notify_provider_rate_limit,
    wait_for_provider_capacity,
)

logger = logging.getLogger("msme.memory")
MAX_HINDSIGHT_RETRIES = 1
_reflect_locks: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = WeakKeyDictionary()


def _get_reflect_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _reflect_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _reflect_locks[loop] = lock
    return lock


def _hindsight_status_code(error: Exception) -> int | None:
    status = getattr(error, "status_code", None) or getattr(error, "status", None)
    if status is None:
        status = getattr(getattr(error, "http_resp", None), "status", None)
    return status


def _is_transient_hindsight_error(error: Exception) -> bool:
    return (
        _hindsight_status_code(error) in (502, 503, 504)
        or isinstance(error, (httpx.TimeoutException, httpx.TransportError, aiohttp.ClientError))
    )


def _log_hindsight_usage(operation: str, bank_id: str, response: Any) -> None:
    usage = getattr(response, "usage", None)
    if usage is None:
        logger.info(
            "Hindsight %s usage unavailable from API response: bank_id=%s",
            operation,
            bank_id,
        )
        return
    logger.info(
        "Hindsight %s usage: bank_id=%s input_tokens=%s output_tokens=%s total_tokens=%s",
        operation,
        bank_id,
        getattr(usage, "input_tokens", "unknown"),
        getattr(usage, "output_tokens", "unknown"),
        getattr(usage, "total_tokens", "unknown"),
    )


class HindsightServiceError(Exception):
    """Raised when Hindsight memory server is unconfigured or unreachable."""

    def __init__(self, message: str, status_code: int = 503, code: str = "hindsight_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class MemoryService:
    """Dedicated Hindsight Memory Engine service enforcing business & supplier isolation."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        client_factory: Any = None,
    ):
        settings = get_settings()
        self.base_url = (base_url if base_url is not None else settings.hindsight_base_url).strip()
        self.api_key = (api_key if api_key is not None else settings.hindsight_api_key).strip()
        self.timeout = settings.hindsight_timeout_seconds
        self._client_factory = client_factory

    @property
    def is_configured(self) -> bool:
        if not self.base_url:
            return False
        if "api.hindsight.ai" in self.base_url and not self.api_key:
            return False
        return True

    def _create_client(self) -> Hindsight:
        if not self.is_configured:
            raise HindsightServiceError(
                "Hindsight is not configured. Set HINDSIGHT_BASE_URL (e.g. http://localhost:8888 or https://api.hindsight.ai) and HINDSIGHT_API_KEY in backend/.env.",
                status_code=503,
                code="hindsight_unconfigured",
            )
        if self._client_factory is not None:
            return self._client_factory(base_url=self.base_url, api_key=self.api_key or None)
        return Hindsight(
            base_url=self.base_url,
            api_key=self.api_key or None,
            timeout=self.timeout,
        )

    async def check_health(self) -> dict[str, Any]:
        """Verify live Hindsight connectivity using /health and SDK version check."""
        if not self.is_configured:
            return {
                "configured": False,
                "reachable": False,
                "authenticated": False,
                "operational": False,
                "status": "Disconnected",
                "detail": "HINDSIGHT_API_KEY is required for Hindsight Cloud or HINDSIGHT_BASE_URL is empty.",
            }

        # When testing with an injected client_factory, probe via SDK directly
        if self._client_factory is not None or (
            MemoryService._create_client is not self.__class__._create_client
        ):
            client = self._create_client()
            try:
                version = await asyncio.wait_for(client.aget_version(), timeout=3.0)
                api_ver = getattr(version, "api_version", "unknown")
                return {
                    "configured": True,
                    "reachable": True,
                    "authenticated": True,
                    "operational": True,
                    "status": "Connected",
                    "detail": f"Connected to Hindsight API ({self.base_url}, version {api_ver}).",
                }
            except Exception as exc:
                return {
                    "configured": True,
                    "reachable": False,
                    "authenticated": False,
                    "operational": False,
                    "status": "Disconnected",
                    "detail": f"Cannot reach Hindsight at {self.base_url}: {exc}",
                }
            finally:
                await client.aclose()

        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        health_url = f"{self.base_url.rstrip('/')}/health"
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=3.0) as http:
                resp = await http.get(health_url, headers=headers)
                if resp.status_code == 200:
                    return {
                        "configured": True,
                        "reachable": True,
                        "authenticated": True,
                        "operational": True,
                        "status": "Connected",
                        "detail": f"Hindsight /health ready at {self.base_url}.",
                    }
                if resp.status_code in (401, 403):
                    return {
                        "configured": True,
                        "reachable": True,
                        "authenticated": False,
                        "operational": False,
                        "status": "Disconnected",
                        "detail": f"Hindsight authentication failed ({resp.status_code}).",
                    }
                return {
                    "configured": True,
                    "reachable": True,
                    "authenticated": False,
                    "operational": False,
                    "status": "Disconnected",
                    "detail": f"Hindsight /health returned HTTP {resp.status_code}.",
                }
        except Exception as exc:
            return {
                "configured": True,
                "reachable": False,
                "authenticated": False,
                "operational": False,
                "status": "Disconnected",
                "detail": f"Cannot reach Hindsight at {self.base_url}: {exc}",
            }

    async def _record_audit(
        self,
        db: AsyncSession | None,
        *,
        business_id: str,
        operation: str,
        bank_id: str,
        query_or_summary: str,
        result_count: int,
        status: str,
        latency_ms: float,
        deal_id: str | None = None,
        supplier_id: str | None = None,
        error_detail: str | None = None,
    ) -> None:
        if db is None:
            return
        log = MemoryAuditLog(
            business_id=business_id,
            deal_id=deal_id,
            supplier_id=supplier_id,
            operation=operation,
            bank_id=bank_id,
            query_or_summary=query_or_summary[:1000],
            result_count=result_count,
            status=status,
            latency_ms=round(latency_ms, 2),
            error_detail=error_detail,
        )
        db.add(log)
        await db.commit()

    async def get_or_create_business_bank(
        self,
        business: Business,
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        """Create or retrieve an isolated Hindsight memory bank for a single MSME business."""
        started = time.perf_counter()
        client = self._create_client()
        try:
            profile = None
            for attempt in range(MAX_HINDSIGHT_RETRIES + 1):
                try:
                    profile = await client.acreate_bank(
                        bank_id=business.hindsight_bank_id,
                        name=f"{business.name} Procurement Memory",
                        retain_mission=(
                            f"Extract procurement prices, supplier negotiation concessions, payment terms, "
                            f"delivery commitments, and deal outcomes for {business.name}. Preserve exact "
                            f"quoted prices, target prices, and final negotiated prices in {business.currency}."
                        ),
                        reflect_mission=(
                            f"Advise {business.name} ({business.industry}) using a "
                            f"{business.negotiation_style} negotiation style, protecting a "
                            f"{business.target_margin_pct}% target margin and keeping price increases "
                            f"below {business.max_price_tolerance_pct}% unless justified."
                        ),
                        background=(
                            f"MSME procurement memory bank for {business.name} located in {business.location}. "
                            f"Preferred payment terms: {business.preferred_payment_terms}."
                        ),
                        enable_observations=True,
                        enable_text_search=True,
                        enable_temporal_retrieval=True,
                        enable_graph_retrieval=True,
                    )
                    break
                except Exception as exc:
                    if not _is_transient_hindsight_error(exc) or attempt >= MAX_HINDSIGHT_RETRIES:
                        raise
                    await asyncio.sleep(exponential_backoff_seconds(attempt))
            if not getattr(profile, "bank_id", None):
                raise RuntimeError("Hindsight bank creation response did not include a bank ID.")
            latency = (time.perf_counter() - started) * 1000
            logger.info("Hindsight bank provisioned: bank_id=%s latency_ms=%.1f", business.hindsight_bank_id, latency)
            await self._record_audit(
                db,
                business_id=business.id,
                operation="create_bank",
                bank_id=business.hindsight_bank_id,
                query_or_summary=f"Provisioned Hindsight bank for {business.name}",
                result_count=1,
                status="success",
                latency_ms=latency,
            )
            return {"bank_id": business.hindsight_bank_id, "profile": str(profile)}
        except Exception as exc:
            latency = (time.perf_counter() - started) * 1000
            logger.error("Hindsight create_bank failed: bank_id=%s err=%s", business.hindsight_bank_id, exc)
            await self._record_audit(
                db,
                business_id=business.id,
                operation="create_bank",
                bank_id=business.hindsight_bank_id,
                query_or_summary=f"Provision Hindsight bank for {business.name}",
                result_count=0,
                status="error",
                latency_ms=latency,
                error_detail=str(exc),
            )
            raise HindsightServiceError(
                f"Failed to provision Hindsight memory bank '{business.hindsight_bank_id}': {exc}",
                status_code=503,
                code="hindsight_bank_error",
            ) from exc
        finally:
            await client.aclose()

    async def ensure_business_bank(
        self,
        business: Business,
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        return await self.get_or_create_business_bank(business, db=db)

    async def retain_negotiation_memory(
        self,
        *,
        business: Business,
        content: str,
        context: str,
        tags: list[str] | None = None,
        metadata: dict[str, str] | None = None,
        entities: list[dict[str, str]] | None = None,
        document_id: str | None = None,
        supplier_id: str | None = None,
        deal_id: str | None = None,
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        """Retain a memory unit directly into the business's isolated Hindsight memory bank."""
        started = time.perf_counter()
        client = self._create_client()
        all_tags = list(dict.fromkeys([f"business:{business.id}", *(tags or [])]))
        str_metadata = {str(k): str(v) for k, v in (metadata or {}).items()}
        str_metadata["business_id"] = business.id
        str_metadata["business_name"] = business.name

        try:
            resp = None
            for attempt in range(MAX_HINDSIGHT_RETRIES + 1):
                try:
                    await wait_for_provider_capacity()
                    resp = await client.aretain(
                        bank_id=business.hindsight_bank_id,
                        content=content,
                        timestamp=datetime.now(timezone.utc).isoformat(),
                        context=context,
                        document_id=document_id,
                        update_mode="replace" if document_id else None,
                        metadata=str_metadata,
                        entities=entities,
                        tags=all_tags,
                    )
                    break
                except Exception as exc:
                    rate_limited = is_provider_rate_limited(exc)
                    if not rate_limited and not _is_transient_hindsight_error(exc):
                        raise
                    retry_after = get_retry_after_seconds(exc)
                    delay = (
                        retry_after
                        if retry_after is not None
                        else exponential_backoff_seconds(attempt)
                    )
                    if rate_limited:
                        notify_provider_rate_limit(delay)
                    if (
                        attempt >= MAX_HINDSIGHT_RETRIES
                        or document_id is None
                        or delay > MAX_PROVIDER_WAIT_SECONDS
                    ):
                        raise
                    if rate_limited:
                        await wait_for_provider_capacity()
                    else:
                        await asyncio.sleep(delay)

            if resp is None or getattr(resp, "success", None) is not True:
                raise RuntimeError("Hindsight retain response did not confirm success.")
            latency = (time.perf_counter() - started) * 1000
            items_count = int(getattr(resp, "items_count", 0) or 0)
            if items_count <= 0:
                raise RuntimeError("Hindsight retain response confirmed success but stored no memory items.")
            _log_hindsight_usage("retain", business.hindsight_bank_id, resp)
            logger.info(
                "Hindsight retain success: bank_id=%s doc=%s items=%d latency_ms=%.1f",
                business.hindsight_bank_id,
                document_id,
                items_count,
                latency,
            )
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="retain",
                bank_id=business.hindsight_bank_id,
                query_or_summary=content[:500],
                result_count=items_count,
                status="success",
                latency_ms=latency,
            )
            return {
                "success": bool(getattr(resp, "success", True)),
                "bank_id": business.hindsight_bank_id,
                "items_count": items_count,
                "document_id": document_id,
            }
        except HindsightServiceError:
            raise
        except Exception as exc:
            latency = (time.perf_counter() - started) * 1000
            logger.error("Hindsight retain failed: bank_id=%s err=%s", business.hindsight_bank_id, exc)
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="retain",
                bank_id=business.hindsight_bank_id,
                query_or_summary=content[:500],
                result_count=0,
                status="error",
                latency_ms=latency,
                error_detail=str(exc),
            )
            raise HindsightServiceError(
                f"Hindsight retain failed for bank '{business.hindsight_bank_id}': {exc}",
                status_code=503,
                code="hindsight_retain_error",
            ) from exc
        finally:
            await client.aclose()

    async def retain_memory(self, **kwargs) -> dict[str, Any]:
        return await self.retain_negotiation_memory(**kwargs)

    async def retain_deal_outcome(
        self,
        *,
        business: Business,
        supplier: Supplier,
        deal: Deal,
        conversation_transcript: str = "",
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        """Store a complete negotiation conversation and deal outcome in Hindsight."""
        supplier_slug = slugify_identifier(supplier.name)
        cur = business.currency
        final_price = deal.final_price if deal.final_price is not None else deal.quoted_price
        concession_abs = round(deal.quoted_price - final_price, 2)
        concession_pct = round((concession_abs / deal.quoted_price) * 100, 2) if deal.quoted_price else 0.0

        content = (
            f"Negotiation outcome for {business.name} with supplier {supplier.name} "
            f"on item '{deal.item_name}' (quantity: {deal.quantity} {deal.unit}). "
            f"Initial quoted price: {cur}{deal.quoted_price:.2f}. "
            f"Buyer target price: {cur}{deal.target_price:.2f}. "
            f"Final negotiated price: {cur}{final_price:.2f}. "
            f"Supplier price concession achieved: {cur}{concession_abs:.2f} ({concession_pct:.1f}%). "
            f"Deal status: {deal.status}. "
            f"Payment terms: {deal.payment_terms or supplier.payment_terms}. "
            f"Delivery lead time: {deal.delivery_days or supplier.lead_time_days} days. "
            f"Outcome notes: {deal.outcome_notes or 'Closed via structured negotiation.'}"
        )
        if conversation_transcript.strip():
            content += f"\nNegotiation conversation log:\n{conversation_transcript.strip()}"

        doc_id = f"deal-{deal.id}"
        tags = [
            f"supplier:{supplier_slug}",
            f"deal:{deal.id}",
            f"status:{deal.status}",
        ]
        if deal.is_demo:
            tags.append("demo")

        metadata = {
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "deal_id": deal.id,
            "session_id": deal.session_id,
            "item_name": deal.item_name,
            "quoted_price": f"{deal.quoted_price:.2f}",
            "target_price": f"{deal.target_price:.2f}",
            "final_negotiated_price": f"{final_price:.2f}",
            "status": deal.status,
            "currency": cur,
        }
        entities = [
            {"text": supplier.name, "type": "ORGANIZATION"},
            {"text": business.name, "type": "ORGANIZATION"},
            {"text": deal.item_name, "type": "PRODUCT"},
        ]

        return await self.retain_negotiation_memory(
            business=business,
            content=content,
            context=f"Procurement deal outcome with {supplier.name}",
            tags=tags,
            metadata=metadata,
            entities=entities,
            document_id=doc_id,
            supplier_id=supplier.id,
            deal_id=deal.id,
            db=db,
        )

    async def retain_business_preferences(
        self,
        *,
        business: Business,
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        content = (
            f"Business procurement preferences for {business.name} ({business.industry}, {business.location}): "
            f"Preferred negotiation style is {business.negotiation_style}. "
            f"Target gross margin protection is {business.target_margin_pct:.1f}%. "
            f"Maximum acceptable supplier price increase tolerance is {business.max_price_tolerance_pct:.1f}%. "
            f"Preferred payment terms are {business.preferred_payment_terms}. "
            f"Operating currency is {business.currency}."
        )
        return await self.retain_negotiation_memory(
            business=business,
            content=content,
            context="Business procurement policy and preferences",
            tags=["business-preferences"],
            metadata={"record_type": "business_preferences"},
            entities=[{"text": business.name, "type": "ORGANIZATION"}],
            document_id=f"business-prefs-{business.id}",
            db=db,
        )

    async def recall_supplier_memory(
        self,
        *,
        business: Business,
        query: str,
        supplier_name: str | None = None,
        supplier_id: str | None = None,
        deal_id: str | None = None,
        budget: str = "low",
        max_tokens: int = 1200,
        db: AsyncSession | None = None,
    ) -> list[dict[str, Any]]:
        """Recall supplier-specific and business-isolated memories from Hindsight."""
        started = time.perf_counter()
        client = self._create_client()
        tags = None
        if supplier_name:
            tags = [f"supplier:{slugify_identifier(supplier_name)}"]

        try:
            response = await client.arecall(
                bank_id=business.hindsight_bank_id,
                query=query,
                types=["world", "experience", "observation"],
                max_tokens=max_tokens,
                budget=budget,
                tags=tags,
                tags_match="any_strict" if tags else "any",
                include_entities=True,
            )
            results = []
            for item in getattr(response, "results", []) or []:
                scores_obj = getattr(item, "scores", None)
                rel_score = None
                if scores_obj is not None:
                    rel_score = getattr(scores_obj, "final", None) or getattr(
                        scores_obj, "reranker", None
                    ) or getattr(scores_obj, "semantic", None)
                results.append(
                    {
                        "memory_id": getattr(item, "id", None),
                        "memory_type": getattr(item, "type", None) or "experience",
                        "text": getattr(item, "text", ""),
                        "context": getattr(item, "context", None),
                        "occurred_at": getattr(item, "occurred_start", None)
                        or getattr(item, "mentioned_at", None),
                        "relevance_score": round(float(rel_score), 4) if rel_score is not None else None,
                        "metadata": getattr(item, "metadata", None),
                    }
                )

            latency = (time.perf_counter() - started) * 1000
            _log_hindsight_usage("recall", business.hindsight_bank_id, response)
            returned_characters = sum(len(item["text"]) for item in results)
            logger.info(
                "Hindsight recall success: bank_id=%s supplier=%s results=%d returned_characters=%d latency_ms=%.1f",
                business.hindsight_bank_id,
                supplier_name,
                len(results),
                returned_characters,
                latency,
            )
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="recall",
                bank_id=business.hindsight_bank_id,
                query_or_summary=query,
                result_count=len(results),
                status="success",
                latency_ms=latency,
            )
            return results
        except HindsightServiceError:
            raise
        except Exception as exc:
            latency = (time.perf_counter() - started) * 1000
            logger.error("Hindsight recall failed: bank_id=%s err=%s", business.hindsight_bank_id, exc)
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="recall",
                bank_id=business.hindsight_bank_id,
                query_or_summary=query,
                result_count=0,
                status="error",
                latency_ms=latency,
                error_detail=str(exc),
            )
            raise HindsightServiceError(
                f"Hindsight recall failed for bank '{business.hindsight_bank_id}': {exc}",
                status_code=503,
                code="hindsight_recall_error",
            ) from exc
        finally:
            await client.aclose()

    async def recall_supplier_memories(self, **kwargs) -> list[dict[str, Any]]:
        return await self.recall_supplier_memory(**kwargs)

    async def retrieve_business_preferences(
        self,
        *,
        business: Business,
        db: AsyncSession | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve stored business procurement preferences from Hindsight."""
        started = time.perf_counter()
        client = self._create_client()
        query = f"Procurement preferences, margin floor, price tolerance, and payment terms for {business.name}"
        try:
            response = await client.arecall(
                bank_id=business.hindsight_bank_id,
                query=query,
                tags=["business-preferences"],
                tags_match="any_strict",
                budget="low",
                max_tokens=1024,
            )
            prefs = [
                {
                    "memory_id": getattr(item, "id", None),
                    "text": getattr(item, "text", ""),
                    "context": getattr(item, "context", None),
                }
                for item in (getattr(response, "results", []) or [])
            ]
            latency = (time.perf_counter() - started) * 1000
            await self._record_audit(
                db,
                business_id=business.id,
                operation="recall",
                bank_id=business.hindsight_bank_id,
                query_or_summary=query,
                result_count=len(prefs),
                status="success",
                latency_ms=latency,
            )
            return prefs
        except Exception as exc:
            raise HindsightServiceError(
                f"Failed to retrieve business preferences from Hindsight: {exc}",
                status_code=503,
                code="hindsight_recall_error",
            ) from exc
        finally:
            await client.aclose()

    async def reflect_on_negotiation_history(
        self,
        *,
        business: Business,
        query: str,
        supplier_name: str | None = None,
        supplier_id: str | None = None,
        deal_id: str | None = None,
        context: str | None = None,
        budget: str = "low",
        db: AsyncSession | None = None,
    ) -> dict[str, Any]:
        """Invoke Hindsight's Reflect endpoint to reason over accumulated memories."""
        started = time.perf_counter()
        client = self._create_client()
        tags = [f"supplier:{slugify_identifier(supplier_name)}"] if supplier_name else None

        try:
            response = None
            async with _get_reflect_lock():
                for attempt in range(MAX_HINDSIGHT_RETRIES + 1):
                    try:
                        await wait_for_provider_capacity()
                        response = await client.areflect(
                            bank_id=business.hindsight_bank_id,
                            query=query,
                            budget=budget,
                            context=context,
                            tags=tags,
                            tags_match="any_strict" if tags else "any",
                            include_facts=True,
                        )
                        break
                    except Exception as exc:
                        rate_limited = is_provider_rate_limited(exc)
                        if not rate_limited and not _is_transient_hindsight_error(exc):
                            raise
                        retry_after = get_retry_after_seconds(exc)
                        delay = (
                            retry_after
                            if retry_after is not None
                            else exponential_backoff_seconds(attempt)
                        )
                        if rate_limited:
                            notify_provider_rate_limit(delay)
                        if (
                            attempt >= MAX_HINDSIGHT_RETRIES
                            or delay > MAX_PROVIDER_WAIT_SECONDS
                        ):
                            raise
                        if rate_limited:
                            await wait_for_provider_capacity()
                        else:
                            await asyncio.sleep(delay)
            if response is None:
                raise RuntimeError("Hindsight reflect returned no response.")
            text = getattr(response, "text", "") or ""
            latency = (time.perf_counter() - started) * 1000
            _log_hindsight_usage("reflect", business.hindsight_bank_id, response)
            logger.info(
                "Hindsight reflect success: bank_id=%s supplier=%s chars=%d latency_ms=%.1f",
                business.hindsight_bank_id,
                supplier_name,
                len(text),
                latency,
            )
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="reflect",
                bank_id=business.hindsight_bank_id,
                query_or_summary=query,
                result_count=1 if text else 0,
                status="success" if text else "empty_result",
                latency_ms=latency,
            )
            return {
                "text": text,
                "based_on": (
                    response.based_on.model_dump()
                    if getattr(response, "based_on", None) is not None
                    else None
                ),
            }
        except HindsightServiceError:
            raise
        except Exception as exc:
            latency = (time.perf_counter() - started) * 1000
            logger.error("Hindsight reflect failed: bank_id=%s err=%s", business.hindsight_bank_id, exc)
            await self._record_audit(
                db,
                business_id=business.id,
                deal_id=deal_id,
                supplier_id=supplier_id,
                operation="reflect",
                bank_id=business.hindsight_bank_id,
                query_or_summary=query,
                result_count=0,
                status="error",
                latency_ms=latency,
                error_detail=str(exc),
            )
            raise HindsightServiceError(
                f"Hindsight reflect failed for bank '{business.hindsight_bank_id}': {exc}",
                status_code=503,
                code="hindsight_reflect_error",
            ) from exc
        finally:
            await client.aclose()

    async def reflect_negotiation_strategy(self, **kwargs) -> dict[str, Any]:
        return await self.reflect_on_negotiation_history(**kwargs)

    async def list_bank_memories(
        self,
        *,
        business: Business,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        client = self._create_client()
        try:
            resp = await client.alist_memories(
                bank_id=business.hindsight_bank_id,
                limit=limit,
                offset=offset,
            )
            items = getattr(resp, "items", None) or getattr(resp, "memories", None) or []
            output = []
            for item in items:
                output.append(
                    {
                        "id": getattr(item, "id", None),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "type", "experience"),
                        "context": getattr(item, "context", None),
                        "tags": getattr(item, "tags", []) or [],
                        "created_at": str(getattr(item, "created_at", "") or ""),
                    }
                )
            return output
        except Exception as exc:
            raise HindsightServiceError(
                f"Failed to list Hindsight memories for bank '{business.hindsight_bank_id}': {exc}",
                status_code=503,
                code="hindsight_list_error",
            ) from exc
        finally:
            await client.aclose()

    @staticmethod
    def extract_previous_negotiated_price(
        retrieved_memories: list[dict[str, Any]],
        reflection_text: str = "",
    ) -> float | None:
        """
        Parse the previous final negotiated price strictly from retrieved Hindsight
        memory metadata, memory text, or reflection text (never from hardcoded values).
        """
        for mem in retrieved_memories:
            meta = mem.get("metadata") or {}
            raw_price = meta.get("final_negotiated_price")
            if raw_price is not None:
                try:
                    return float(raw_price)
                except (TypeError, ValueError):
                    pass

        patterns = [
            r"final\s+negotiated\s+price[:\s]*[₹$€£]?\s*([0-9]+(?:\.[0-9]+)?)",
            r"negotiated\s+(?:at|to|price\s+of)[:\s]*[₹$€£]?\s*([0-9]+(?:\.[0-9]+)?)",
            r"settled\s+(?:at|for)[:\s]*[₹$€£]?\s*([0-9]+(?:\.[0-9]+)?)",
            r"closed\s+(?:at|for)[:\s]*[₹$€£]?\s*([0-9]+(?:\.[0-9]+)?)",
        ]
        search_corpus = [mem.get("text", "") for mem in retrieved_memories] + [reflection_text]
        for text in search_corpus:
            for pattern in patterns:
                match = re.search(pattern, text, flags=re.IGNORECASE)
                if match:
                    try:
                        return float(match.group(1))
                    except ValueError:
                        continue
        return None
