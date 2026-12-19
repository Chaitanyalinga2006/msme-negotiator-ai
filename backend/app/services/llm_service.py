import asyncio
import json
import logging
import re
from typing import Any, Literal
import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from app.core.config import get_settings
from app.services.groq_service import GroqService, GroqServiceError

logger = logging.getLogger("msme.llm")


class LLMServiceError(Exception):
    """Raised when the configured LLM provider is unconfigured, unauthenticated, or fails."""

    def __init__(
        self,
        message: str,
        status_code: int = 503,
        code: str = "llm_error",
        provider: str = "unknown",
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.provider = provider


class NegotiationStrategySchema(BaseModel):
    opening_counteroffer: float = Field(description="Initial counteroffer <= recommended_counteroffer")
    recommended_counteroffer: float = Field(description="Preferred target counteroffer <= quoted_price")
    walk_away_price: float = Field(description="Final approval ceiling >= recommended_counteroffer")
    acceptable_range_min: float = Field(description="Lower bound of acceptable negotiation range")
    acceptable_range_max: float = Field(description="Upper bound of acceptable negotiation range")
    recommended_strategy: str = Field(description="Concise tactical summary")
    reasoning: str = Field(description="Detailed reasoning citing retrieved Hindsight prices or stating none exist")
    historical_facts: list[str] = Field(description="Facts directly retrieved from Hindsight memory")
    ai_estimates: list[str] = Field(description="AI-estimated ranges, risks, or assumptions")
    evidence_points: list[str] = Field(description="Key quantitative evidence bullets")
    non_price_levers: list[str] = Field(description="Payment terms, volume, or delivery levers")
    draft_reply_to_supplier: str = Field(description="Ready-to-send negotiation message to supplier")
    risk_level: Literal["low", "medium", "high"] = Field(description="Negotiation risk level")
    confidence_score: float = Field(description="Confidence score between 0.0 and 1.0")


class LLMService:
    """
    Configurable multi-provider LLM reasoning service.
    Groq is the configured negotiation provider. Other adapters remain available
    for explicit configuration, but provider fallback is disabled by default.
    """

    def __init__(self, provider: str | None = None):
        settings = get_settings()
        self.settings = settings
        self.provider = (provider or settings.llm_provider or "gemini").lower()
        self.allow_fallback = settings.llm_allow_fallback
        self.temperature = settings.llm_temperature
        self.timeout = settings.llm_timeout_seconds
        self.max_retries = settings.llm_max_retries

    @property
    def active_model(self) -> str:
        if self.provider == "gemini":
            return self.settings.gemini_model
        if self.provider == "openrouter":
            return self.settings.openrouter_model
        return self.settings.groq_model

    @property
    def is_configured(self) -> bool:
        if self.provider == "gemini":
            return bool(self.settings.gemini_api_key.strip())
        if self.provider == "openrouter":
            return bool(self.settings.openrouter_api_key.strip())
        if self.provider == "groq":
            return bool(self.settings.groq_api_key.strip())
        return False

    async def check_health(self) -> dict[str, Any]:
        if self.provider == "groq":
            res = await GroqService().check_health()
            res["provider"] = "groq"
            res["model"] = self.settings.groq_model
            return res

        if self.provider == "gemini":
            key = self.settings.gemini_api_key.strip()
            if not key:
                return {
                    "provider": "gemini",
                    "model": self.settings.gemini_model,
                    "configured": False,
                    "reachable": False,
                    "authenticated": False,
                    "operational": False,
                    "status": "Not configured",
                    "detail": "GEMINI_API_KEY is not set in backend/.env.",
                }
            try:
                client = genai.Client(api_key=key)
                model_info = await asyncio.wait_for(
                    client.aio.models.get(model=self.settings.gemini_model),
                    timeout=6.0,
                )
                return {
                    "provider": "gemini",
                    "model": self.settings.gemini_model,
                    "configured": True,
                    "reachable": True,
                    "authenticated": True,
                    "operational": model_info is not None,
                    "status": "Operational",
                    "detail": f"Authenticated with Google Gemini API. Model '{self.settings.gemini_model}' verified.",
                }
            except Exception as exc:
                msg = str(exc)
                auth_fail = "API_KEY_INVALID" in msg or "401" in msg or "403" in msg
                return {
                    "provider": "gemini",
                    "model": self.settings.gemini_model,
                    "configured": True,
                    "reachable": auth_fail,
                    "authenticated": not auth_fail and False,
                    "operational": False,
                    "status": "Unavailable",
                    "detail": f"Gemini check failed: {exc}",
                }

        if self.provider == "openrouter":
            key = self.settings.openrouter_api_key.strip()
            if not key:
                return {
                    "provider": "openrouter",
                    "model": self.settings.openrouter_model,
                    "configured": False,
                    "reachable": False,
                    "authenticated": False,
                    "operational": False,
                    "status": "Not configured",
                    "detail": "OPENROUTER_API_KEY is not set in backend/.env.",
                }
            try:
                async with httpx.AsyncClient(timeout=5.0) as http:
                    resp = await http.get(
                        f"{self.settings.openrouter_base_url.rstrip('/')}/auth/key",
                        headers={"Authorization": f"Bearer {key}"},
                    )
                    if resp.status_code == 200:
                        return {
                            "provider": "openrouter",
                            "model": self.settings.openrouter_model,
                            "configured": True,
                            "reachable": True,
                            "authenticated": True,
                            "operational": True,
                            "status": "Operational",
                            "detail": f"Authenticated with OpenRouter. Model '{self.settings.openrouter_model}' active.",
                        }
                    return {
                        "provider": "openrouter",
                        "model": self.settings.openrouter_model,
                        "configured": True,
                        "reachable": True,
                        "authenticated": False,
                        "operational": False,
                        "status": "Unavailable",
                        "detail": f"OpenRouter auth check returned HTTP {resp.status_code}.",
                    }
            except Exception as exc:
                return {
                    "provider": "openrouter",
                    "model": self.settings.openrouter_model,
                    "configured": True,
                    "reachable": False,
                    "authenticated": False,
                    "operational": False,
                    "status": "Unavailable",
                    "detail": f"OpenRouter unreachable: {exc}",
                }

        return {
            "provider": self.provider,
            "model": self.active_model,
            "configured": False,
            "reachable": False,
            "authenticated": False,
            "operational": False,
            "status": "Unavailable",
            "detail": f"Unsupported LLM_PROVIDER '{self.provider}'.",
        }

    def _build_prompts(
        self,
        *,
        business_context: dict[str, Any],
        supplier_context: dict[str, Any],
        deal_context: dict[str, Any],
        retrieved_memories: list[dict[str, Any]],
        hindsight_reflection: str,
        previous_negotiated_price: float | None,
    ) -> tuple[str, str]:
        currency = business_context.get("currency", "₹")
        quoted_price = float(deal_context["quoted_price"])
        target_price = float(deal_context["target_price"])

        memories_text = "\n".join(
            f"- [{m.get('memory_type', 'experience')}] {m.get('text', '')}"
            for m in retrieved_memories
        ) or (
            "No relevant historical supplier memory was retrieved. "
            "This recommendation is based on the current negotiation information."
        )

        system_prompt = (
            "You are an expert MSME Procurement & Supply-Chain Negotiation AI Strategist. "
            "Ground every counteroffer and explanation in:\n"
            "1) Retrieved Hindsight memories and reflection from past deals with this supplier.\n"
            "2) Business negotiation style, target margin, and price increase tolerance.\n"
            "3) Quantitative comparison between current supplier quote, historical negotiated price, and target price.\n"
            "4) Distinguish historical facts from AI-generated estimates.\n"
            "If no relevant historical memory was retrieved, explicitly state that and NEVER invent past deals.\n"
            "Respond ONLY with valid JSON matching the exact schema."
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
"""
        return system_prompt, user_prompt

    def _normalize_output(
        self,
        parsed: dict[str, Any],
        *,
        quoted_price: float,
        target_price: float,
        has_memories: bool,
        provider_used: str,
        model_used: str,
    ) -> dict[str, Any]:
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

        confidence = float(parsed.get("confidence_score", 0.85 if has_memories else 0.65))
        confidence = round(min(max(confidence, 0.0), 1.0), 2)

        risk_level = str(parsed.get("risk_level", "medium")).lower()
        if risk_level not in ("low", "medium", "high"):
            risk_level = "medium"

        confidence_level = (
            "high" if confidence >= 0.78 else ("medium" if confidence >= 0.5 else "low")
        )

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
            "provider_used": provider_used,
            "model_used": model_used,
        }

    async def _run_gemini(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        quoted_price: float,
        target_price: float,
        has_memories: bool,
    ) -> dict[str, Any]:
        key = self.settings.gemini_api_key.strip()
        if not key:
            raise LLMServiceError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in backend/.env.",
                status_code=503,
                code="llm_unconfigured",
                provider="gemini",
            )
        client = genai.Client(api_key=key)
        model = self.settings.gemini_model
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model,
                        contents=f"{system_prompt}\n\n{user_prompt}",
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=NegotiationStrategySchema,
                            temperature=self.temperature,
                        ),
                    ),
                    timeout=self.timeout,
                )
                parsed = self._parse_json(response.text or "{}")
                logger.info("LLM negotiation completed: provider=gemini model=%s", model)
                return self._normalize_output(
                    parsed,
                    quoted_price=quoted_price,
                    target_price=target_price,
                    has_memories=has_memories,
                    provider_used="gemini",
                    model_used=model,
                )
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                if "API_KEY_INVALID" in msg or "401" in msg or "403" in msg:
                    raise LLMServiceError(
                        f"Gemini authentication failed: {exc}",
                        status_code=503,
                        code="llm_auth_error",
                        provider="gemini",
                    ) from exc
                if attempt < self.max_retries:
                    await asyncio.sleep(1.0 * (2**attempt))
                    continue
                raise LLMServiceError(
                    f"Gemini inference failed: {last_exc}",
                    status_code=502,
                    code="llm_api_failure",
                    provider="gemini",
                ) from exc
        raise LLMServiceError("Gemini inference failed.", status_code=502, provider="gemini")

    async def _run_openrouter(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        quoted_price: float,
        target_price: float,
        has_memories: bool,
    ) -> dict[str, Any]:
        key = self.settings.openrouter_api_key.strip()
        if not key:
            raise LLMServiceError(
                "OPENROUTER_API_KEY is not configured. Set OPENROUTER_API_KEY in backend/.env.",
                status_code=503,
                code="llm_unconfigured",
                provider="openrouter",
            )
        model = self.settings.openrouter_model
        url = f"{self.settings.openrouter_base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-Title": "MSME Negotiator AI",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as http:
            resp = await http.post(url, json=payload, headers=headers)
            if resp.status_code in (401, 403):
                raise LLMServiceError(
                    f"OpenRouter authentication failed ({resp.status_code}).",
                    status_code=503,
                    code="llm_auth_error",
                    provider="openrouter",
                )
            if resp.status_code >= 400:
                raise LLMServiceError(
                    f"OpenRouter API error ({resp.status_code}): {resp.text[:300]}",
                    status_code=502,
                    code="llm_api_failure",
                    provider="openrouter",
                )
            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"]
            parsed = self._parse_json(raw_text)
            logger.info("LLM negotiation completed: provider=openrouter model=%s", model)
            return self._normalize_output(
                parsed,
                quoted_price=quoted_price,
                target_price=target_price,
                has_memories=has_memories,
                provider_used="openrouter",
                model_used=model,
            )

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
        quoted_price = float(deal_context["quoted_price"])
        target_price = float(deal_context["target_price"])
        has_memories = bool(retrieved_memories)

        system_prompt, user_prompt = self._build_prompts(
            business_context=business_context,
            supplier_context=supplier_context,
            deal_context=deal_context,
            retrieved_memories=retrieved_memories,
            hindsight_reflection=hindsight_reflection,
            previous_negotiated_price=previous_negotiated_price,
        )

        if self.provider == "groq":
            try:
                res = await GroqService().generate_negotiation_strategy(
                    business_context=business_context,
                    supplier_context=supplier_context,
                    deal_context=deal_context,
                    retrieved_memories=retrieved_memories,
                    hindsight_reflection=hindsight_reflection,
                    previous_negotiated_price=previous_negotiated_price,
                )
                res["provider_used"] = "groq"
                logger.info("LLM negotiation completed: provider=groq model=%s", res["model_used"])
                return res
            except GroqServiceError as exc:
                raise LLMServiceError(
                    exc.message,
                    status_code=exc.status_code,
                    code=exc.code,
                    provider="groq",
                ) from exc

        if self.provider == "gemini":
            try:
                return await self._run_gemini(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    quoted_price=quoted_price,
                    target_price=target_price,
                    has_memories=has_memories,
                )
            except LLMServiceError as primary_err:
                if (
                    self.allow_fallback
                    and primary_err.status_code >= 500
                    and primary_err.code != "llm_unconfigured"
                    and self.settings.openrouter_api_key.strip()
                ):
                    logger.warning(
                        "Primary Gemini failed (%s); falling back explicitly to OpenRouter.",
                        primary_err.code,
                    )
                    return await self._run_openrouter(
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        quoted_price=quoted_price,
                        target_price=target_price,
                        has_memories=has_memories,
                    )
                raise

        if self.provider == "openrouter":
            return await self._run_openrouter(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                quoted_price=quoted_price,
                target_price=target_price,
                has_memories=has_memories,
            )

        raise LLMServiceError(
            f"Unsupported LLM_PROVIDER '{self.provider}'.",
            status_code=500,
            code="llm_invalid_provider",
            provider=self.provider,
        )

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any]:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{[\s\S]*\}", raw)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    pass
            raise LLMServiceError(
                "LLM returned malformed JSON during strategy synthesis.",
                status_code=502,
                code="llm_invalid_json",
            )
