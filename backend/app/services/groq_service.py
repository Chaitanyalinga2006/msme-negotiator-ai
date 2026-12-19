import asyncio
import logging
import json
import re
from typing import Any
from groq import (
    AsyncGroq,
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)
from app.core.config import get_settings
from app.services.provider_rate_limit import (
    MAX_PROVIDER_WAIT_SECONDS,
    ProviderRateLimitWaitError,
    exponential_backoff_seconds,
    get_retry_after_seconds,
    groq_request_slot,
    notify_provider_rate_limit,
)

logger = logging.getLogger("msme.groq")
MAX_MEMORY_ITEMS = 4
MAX_MEMORY_TEXT_CHARACTERS = 1000
MAX_COMPLETION_TOKENS = 1200


class GroqServiceError(Exception):
    """Raised when Groq LLM inference fails or credentials are missing."""

    def __init__(self, message: str, status_code: int = 503, code: str = "groq_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class GroqService:
    """Dedicated async Groq LLM reasoning service for MSME procurement negotiations."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ):
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.groq_api_key).strip()
        self.model = model or settings.groq_model
        self.base_url = (base_url if base_url is not None else settings.groq_base_url).strip()
        self.temperature = settings.groq_temperature
        self.timeout = settings.groq_timeout_seconds
        self.max_retries = settings.groq_max_retries

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _is_reasoning_model(self) -> bool:
        lowered = self.model.lower()
        return lowered.startswith("openai/gpt-oss") or lowered.startswith("qwen/qwen3")

    def _build_client(self) -> AsyncGroq:
        if not self.is_configured:
            raise GroqServiceError(
                "GROQ_API_KEY is not configured. Add it to the project-root .env to enable AI negotiation reasoning.",
                status_code=503,
                code="groq_unconfigured",
            )
        kwargs: dict[str, Any] = {
            "api_key": self.api_key,
            "timeout": self.timeout,
        }
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return AsyncGroq(**kwargs)

    async def check_health(self) -> dict[str, Any]:
        if not self.is_configured:
            return {
                "configured": False,
                "reachable": False,
                "authenticated": False,
                "operational": False,
                "status": "Not configured",
                "detail": "GROQ_API_KEY is not set in the project-root .env.",
            }
        try:
            client = self._build_client()
            models = await asyncio.wait_for(client.models.list(), timeout=5.0)
            available_ids = [m.id for m in getattr(models, "data", [])]
            has_model = self.model in available_ids if available_ids else True
            return {
                "configured": True,
                "reachable": True,
                "authenticated": True,
                "operational": has_model,
                "status": "Operational" if has_model else "Unavailable",
                "detail": (
                    f"Authenticated with Groq API. Model '{self.model}' verified."
                    if has_model
                    else f"Authenticated with Groq API, but '{self.model}' was not listed in available models."
                ),
            }
        except AuthenticationError as exc:
            return {
                "configured": True,
                "reachable": True,
                "authenticated": False,
                "operational": False,
                "status": "Unavailable",
                "detail": f"Groq authentication failed: {exc}",
            }
        except (APIConnectionError, APITimeoutError, APIStatusError, Exception) as exc:
            return {
                "configured": True,
                "reachable": False,
                "authenticated": False,
                "operational": False,
                "status": "Unavailable",
                "detail": f"Groq API error: {exc}",
            }

    async def generate_negotiation_strategy(
        self,
        *,
        business_context: dict[str, Any],
        supplier_context: dict[str, Any],
        deal_context: dict[str, Any],
        retrieved_memories: list[dict[str, Any]],
        hindsight_reflection: str,
        previous_negotiated_price: float | None,
    ) -> dict[str, Any]:
        """Generate structured, memory-grounded counteroffer & reasoning using Groq."""
        client = self._build_client()

        currency = business_context.get("currency", "₹")
        quoted_price = float(deal_context["quoted_price"])
        target_price = float(deal_context["target_price"])

        memories_text = "\n".join(
            f"- [{m.get('memory_type', 'experience')}] "
            f"{' '.join(str(m.get('text', '')).split())[:MAX_MEMORY_TEXT_CHARACTERS]}"
            for m in retrieved_memories[:MAX_MEMORY_ITEMS]
        ) or "No relevant historical supplier memory was retrieved. This recommendation is based on the current negotiation information."

        system_prompt = (
            "You are an expert MSME Procurement & Supply-Chain Negotiation AI Strategist. "
            "You advise small and medium manufacturing/trading businesses.\n"
            "You MUST ground every counteroffer and explanation in:\n"
            "1) Retrieved Hindsight memories and reflection from past deals with this supplier.\n"
            "2) Business negotiation style, target margin, and price increase tolerance.\n"
            "3) Quantitative comparison between current supplier quote, historical negotiated price, and target price.\n"
            "4) Distinguish historical facts from AI-generated estimates.\n"
            "If no relevant historical memory was retrieved, explicitly say so and NEVER invent past deals.\n"
            "If Hindsight reflection is unavailable, state that and rely only on retrieved memories.\n"
            "Respond ONLY with valid JSON matching the exact schema requested."
        )

        user_prompt = f"""
Analyze this procurement negotiation and produce an evidence-based counteroffer strategy.

BUSINESS PROFILE:
- Name: {business_context['name']}
- Industry: {business_context['industry']}
- Currency: {currency}
- Negotiation Style: {business_context['negotiation_style']}
- Target Margin (%): {business_context['target_margin_pct']}
- Max Price Increase Tolerance (%): {business_context['max_price_tolerance_pct']}
- Preferred Payment Terms: {business_context['preferred_payment_terms']}

SUPPLIER PROFILE:
- Name: {supplier_context['name']}
- Category: {supplier_context['category']}
- Current Payment Terms: {supplier_context['payment_terms']}
- Lead Time (days): {supplier_context['lead_time_days']}
- Reliability Score: {supplier_context['reliability_score']}/100

CURRENT DEAL INPUT:
- Item: {deal_context['item_name']}
- Quantity: {deal_context['quantity']} {deal_context['unit']}
- Current Quoted Price: {currency}{quoted_price:.2f} per {deal_context['unit']}
- Buyer Target Price: {currency}{target_price:.2f} per {deal_context['unit']}
- Requested Payment Terms: {deal_context.get('payment_terms') or business_context['preferred_payment_terms']}
- Supplier Message: {deal_context.get('supplier_message') or 'Standard quotation submitted.'}

HISTORICAL BENCHMARK EXTRACTED FROM HINDSIGHT:
- Previous Negotiated Final Price: {f"{currency}{previous_negotiated_price:.2f}" if previous_negotiated_price is not None else "None recorded in retrieved memory"}

RETRIEVED HINDSIGHT MEMORIES:
{memories_text}

HINDSIGHT REFLECTION SYNTHESIS:
{hindsight_reflection}

Return a strict JSON object with these keys:
{{
  "opening_counteroffer": <float, initial counteroffer <= recommended_counteroffer>,
  "recommended_counteroffer": <float, preferred target counteroffer <= quoted_price>,
  "walk_away_price": <float, final approval threshold >= recommended_counteroffer>,
  "acceptable_range_min": <float, lower acceptable bound>,
  "acceptable_range_max": <float, upper acceptable bound <= walk_away_price>,
  "recommended_strategy": "<concise tactical approach>",
  "reasoning": "<clear paragraph citing historical prices from Hindsight if present, percentage increase, and business preferences>",
  "historical_facts": ["<only facts directly from retrieved Hindsight memory>"],
  "ai_estimates": ["<AI-estimated ranges, risks, or market assumptions>"],
  "evidence_points": ["<bullet 1>", "<bullet 2>", "<bullet 3>"],
  "non_price_levers": ["<lever 1>", "<lever 2>", "<lever 3>"],
  "draft_reply_to_supplier": "<professional, ready-to-send negotiation message/email to the supplier>",
  "risk_level": "<low|medium|high>",
  "confidence_score": <float between 0.0 and 1.0>
}}
"""

        request_kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": MAX_COMPLETION_TOKENS,
            "response_format": {"type": "json_object"},
        }
        # Reasoning models (openai/gpt-oss-120b, qwen/qwen3-32b) require parsed/hidden reasoning_format with json_object
        if self._is_reasoning_model():
            request_kwargs["reasoning_format"] = "parsed"

        completion = None
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with groq_request_slot():
                    completion = await client.chat.completions.create(**request_kwargs)
                break
            except AuthenticationError as exc:
                logger.error("Groq authentication error for model=%s", self.model)
                raise GroqServiceError(
                    f"Groq authentication failed. Verify GROQ_API_KEY: {exc}",
                    status_code=503,
                    code="groq_auth_error",
                ) from exc
            except ProviderRateLimitWaitError as exc:
                raise GroqServiceError(
                    f"Groq rate limit is still active; retry in {exc.retry_after_seconds:.1f} seconds.",
                    status_code=429,
                    code="groq_rate_limit",
                ) from exc
            except RateLimitError as exc:
                last_exc = exc
                retry_after = get_retry_after_seconds(exc)
                delay = (
                    retry_after
                    if retry_after is not None
                    else exponential_backoff_seconds(attempt)
                )
                notify_provider_rate_limit(delay)
                logger.warning(
                    "Groq rate limit (attempt %d/%d); retry_after_seconds=%.1f model=%s",
                    attempt + 1,
                    self.max_retries + 1,
                    delay,
                    self.model,
                )
                if attempt < self.max_retries and delay <= MAX_PROVIDER_WAIT_SECONDS:
                    continue
                raise GroqServiceError(
                    f"Groq rate limit exceeded for model '{self.model}'; retry after {delay:.1f} seconds.",
                    status_code=429,
                    code="groq_rate_limit",
                ) from exc
            except (APIConnectionError, APITimeoutError) as exc:
                last_exc = exc
                logger.warning(
                    "Groq transient connection error (attempt %d/%d): %s",
                    attempt + 1,
                    self.max_retries + 1,
                    type(exc).__name__,
                )
                if attempt < self.max_retries:
                    await asyncio.sleep(exponential_backoff_seconds(attempt))
                    continue
                raise GroqServiceError(
                    f"Groq request failed after retries: {type(exc).__name__}",
                    status_code=502,
                    code="groq_timeout_or_connection",
                ) from exc
            except APIStatusError as exc:
                last_exc = exc
                status_code = getattr(exc, "status_code", 502) or 502
                if status_code >= 500 and attempt < self.max_retries:
                    await asyncio.sleep(exponential_backoff_seconds(attempt))
                    continue
                raise GroqServiceError(
                    f"Groq API returned HTTP {status_code}: {exc}",
                    status_code=502,
                    code="groq_api_failure",
                ) from exc
            except Exception as exc:
                raise GroqServiceError(
                    f"Groq inference failed: {exc}",
                    status_code=502,
                    code="groq_api_failure",
                ) from exc

        if completion is None:
            raise GroqServiceError(
                f"Groq inference failed: {last_exc}",
                status_code=502,
                code="groq_api_failure",
            )

        raw_content = completion.choices[0].message.content or "{}"
        parsed = self._parse_json_response(raw_content)
        usage = getattr(completion, "usage", None)
        if usage is not None:
            logger.info(
                "Groq inference usage model=%s prompt_tokens=%s completion_tokens=%s total_tokens=%s",
                self.model,
                getattr(usage, "prompt_tokens", "unknown"),
                getattr(usage, "completion_tokens", "unknown"),
                getattr(usage, "total_tokens", "unknown"),
            )

        rec = float(parsed.get("recommended_counteroffer", target_price))
        rec = round(min(max(rec, 0.01), quoted_price), 2)

        opening = float(parsed.get("opening_counteroffer", round(rec * 0.94, 2)))
        opening = round(min(max(opening, 0.01), rec), 2)

        walk_away = float(parsed.get("walk_away_price", round((rec + quoted_price) / 2, 2)))
        walk_away = round(max(walk_away, rec), 2)

        acc_min = float(parsed.get("acceptable_range_min", opening))
        acc_min = round(min(max(acc_min, 0.01), rec), 2)
        acc_max = float(parsed.get("acceptable_range_max", walk_away))
        acc_max = round(min(max(acc_max, rec), walk_away), 2)

        confidence = float(parsed.get("confidence_score", 0.85 if retrieved_memories else 0.65))
        confidence = round(min(max(confidence, 0.0), 1.0), 2)

        risk_level = str(parsed.get("risk_level", "medium")).lower()
        if risk_level not in ("low", "medium", "high"):
            risk_level = "medium"

        confidence_level = "high" if confidence >= 0.78 else ("medium" if confidence >= 0.5 else "low")

        return {
            "opening_counteroffer": opening,
            "recommended_counteroffer": rec,
            "walk_away_price": walk_away,
            "acceptable_range_min": acc_min,
            "acceptable_range_max": acc_max,
            "recommended_strategy": str(
                parsed.get("recommended_strategy", "Evidence-anchored multi-round counteroffer.")
            ).strip(),
            "reasoning": str(parsed.get("reasoning", "")).strip(),
            "historical_facts": [str(x) for x in parsed.get("historical_facts", [])][:6],
            "ai_estimates": [str(x) for x in parsed.get("ai_estimates", [])][:6],
            "evidence_points": [str(x) for x in parsed.get("evidence_points", [])][:6],
            "non_price_levers": [str(x) for x in parsed.get("non_price_levers", [])][:6],
            "draft_reply_to_supplier": str(parsed.get("draft_reply_to_supplier", "")).strip(),
            "risk_level": risk_level,
            "confidence_level": confidence_level,
            "confidence_score": confidence,
            "model_used": self.model,
        }

    @staticmethod
    def _parse_json_response(raw: str) -> dict[str, Any]:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", raw)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    pass
            raise GroqServiceError(
                "Groq returned malformed JSON during strategy synthesis.",
                status_code=502,
                code="groq_invalid_json",
            )
