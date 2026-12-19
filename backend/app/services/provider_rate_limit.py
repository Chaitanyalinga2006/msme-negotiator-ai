import asyncio
import random
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import AsyncIterator
from weakref import WeakKeyDictionary

MAX_PROVIDER_WAIT_SECONDS = 60.0


class ProviderRateLimitWaitError(Exception):
    def __init__(self, retry_after_seconds: float):
        super().__init__(f"Provider rate limit remains active for {retry_after_seconds:.1f} seconds.")
        self.retry_after_seconds = retry_after_seconds


@dataclass
class _LoopState:
    request_lock: asyncio.Lock
    available_at: float = 0.0


_states: WeakKeyDictionary[asyncio.AbstractEventLoop, _LoopState] = WeakKeyDictionary()


def _get_state() -> tuple[asyncio.AbstractEventLoop, _LoopState]:
    loop = asyncio.get_running_loop()
    state = _states.get(loop)
    if state is None:
        state = _LoopState(request_lock=asyncio.Lock())
        _states[loop] = state
    return loop, state


def is_provider_rate_limited(error: Exception) -> bool:
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "http_resp", None), "status", None)
    detail = str(error).lower()
    return (
        status == 429
        or "provider quota exhausted" in detail
        or "rate limit reached" in detail
        or "rate_limit_exceeded" in detail
    )


def _seconds_from_value(value: str) -> float | None:
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass

    duration = re.fullmatch(
        r"(\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|seconds?|m|minutes?)",
        value,
        re.IGNORECASE,
    )
    if duration:
        seconds = float(duration.group(1))
        unit = duration.group(2).lower()
        if unit in ("ms", "millisecond", "milliseconds"):
            seconds /= 1000
        elif unit in ("m", "minute", "minutes"):
            seconds *= 60
        return max(0.0, seconds)

    try:
        retry_at = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def get_retry_after_seconds(error: Exception) -> float | None:
    responses = (
        getattr(error, "response", None),
        getattr(error, "http_resp", None),
    )
    for response in responses:
        headers = getattr(response, "headers", None)
        if not headers:
            continue
        for header in ("retry-after", "x-ratelimit-reset-tokens"):
            value = headers.get(header)
            if value:
                delay = _seconds_from_value(str(value))
                if delay is not None:
                    return delay

    detail = str(error)
    relative = re.search(
        r"(?:please\s+)?try again in\s+(\d+(?:\.\d+)?)\s*(milliseconds?|ms|seconds?|secs?|s|minutes?|mins?|m)\b",
        detail,
        re.IGNORECASE,
    )
    if relative:
        value = float(relative.group(1))
        unit = relative.group(2).lower()
        if unit in ("ms", "millisecond", "milliseconds"):
            value /= 1000
        elif unit in ("m", "minute", "minutes", "min", "mins"):
            value *= 60
        return max(0.0, value)

    retry_at = re.search(r"retry at\s+([0-9T:.+\-Z]+)", detail, re.IGNORECASE)
    if retry_at:
        value = retry_at.group(1).replace("Z", "+00:00")
        try:
            retry_time = datetime.fromisoformat(value)
        except ValueError:
            return None
        if retry_time.tzinfo is None:
            retry_time = retry_time.replace(tzinfo=timezone.utc)
        return max(0.0, (retry_time - datetime.now(timezone.utc)).total_seconds())
    return None


def exponential_backoff_seconds(attempt: int, base_seconds: float = 1.0) -> float:
    delay = min(base_seconds * (2**attempt), MAX_PROVIDER_WAIT_SECONDS)
    return delay + random.uniform(0.0, min(1.0, delay * 0.1))


def notify_provider_rate_limit(delay_seconds: float) -> None:
    loop, state = _get_state()
    delay = max(0.0, delay_seconds)
    jitter = random.uniform(0.0, min(1.0, delay * 0.1))
    state.available_at = max(state.available_at, loop.time() + delay + jitter)


async def wait_for_provider_capacity() -> None:
    loop, state = _get_state()
    delay = max(0.0, state.available_at - loop.time())
    if delay > MAX_PROVIDER_WAIT_SECONDS:
        raise ProviderRateLimitWaitError(delay)
    if delay:
        await asyncio.sleep(delay)


@asynccontextmanager
async def groq_request_slot() -> AsyncIterator[None]:
    _, state = _get_state()
    await state.request_lock.acquire()
    try:
        await wait_for_provider_capacity()
        yield
    finally:
        state.request_lock.release()
