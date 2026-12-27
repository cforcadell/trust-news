import asyncio
import logging
import math
import os
from dataclasses import dataclass

from .errors import SearchConfigurationError, SearchRateLimitTimeout


logger = logging.getLogger("common.search")


@dataclass(frozen=True)
class RateLimitSettings:
    enabled: bool
    calls_per_second: float | None
    max_wait_seconds: float

    @property
    def min_interval_seconds(self) -> float:
        return 1.0 / self.calls_per_second if self.calls_per_second else 0.0


def _read_bool(name: str, default: str) -> bool:
    value = os.getenv(name, default).strip().lower()
    if value in {"true", "1", "yes", "on"}:
        return True
    if value in {"false", "0", "no", "off"}:
        return False
    raise SearchConfigurationError(f"{name} must be a boolean")


def _read_positive_finite(name: str, default: str) -> float:
    try:
        value = float(os.getenv(name, default))
    except (TypeError, ValueError) as exc:
        raise SearchConfigurationError(f"{name} must be a positive finite number") from exc
    if not math.isfinite(value) or value <= 0:
        raise SearchConfigurationError(f"{name} must be a positive finite number")
    return value


def read_rate_limit_settings() -> RateLimitSettings:
    enabled = _read_bool("RATE_LIMITING_ENABLED", "true")
    calls_per_second = (
        _read_positive_finite("RATE_LIMITING_PER_SECOND", "0.8") if enabled else None
    )
    max_wait_seconds = _read_positive_finite("RATE_LIMITING_MAX_WAIT_SECONDS", "30")
    return RateLimitSettings(enabled, calls_per_second, max_wait_seconds)


class LocalRateLimiter:
    """Fair, process-local spacing limiter with no burst accumulation."""

    def __init__(self, calls_per_second: float, *, enabled: bool = True):
        if enabled and (not math.isfinite(calls_per_second) or calls_per_second <= 0):
            raise SearchConfigurationError("Rate limit must be a positive finite number")
        self.enabled = enabled
        self.min_interval_seconds = 1.0 / calls_per_second if enabled else 0.0
        self._lock = asyncio.Lock()
        self._next_allowed_at = 0.0
        self._cooldown_until = 0.0

    async def acquire(self, timeout_seconds: float) -> float:
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise SearchRateLimitTimeout("Timed out waiting for search provider rate limit")

        loop = asyncio.get_running_loop()
        started_at = loop.time()
        try:
            async with asyncio.timeout(timeout_seconds):
                async with self._lock:
                    while True:
                        now = loop.time()
                        scheduled_at = (
                            max(self._next_allowed_at, self._cooldown_until)
                            if self.enabled else self._cooldown_until
                        )
                        wait_seconds = scheduled_at - now
                        if wait_seconds > 0:
                            await asyncio.sleep(wait_seconds)
                            continue
                        if self.enabled:
                            # Reserve from the actual grant time, not the scheduled
                            # time, so event-loop delays cannot create a burst.
                            self._next_allowed_at = now + self.min_interval_seconds
                        return now - started_at
        except TimeoutError as exc:
            raise SearchRateLimitTimeout(
                "Timed out waiting for search provider rate limit"
            ) from exc

    def extend_cooldown(self, delay_seconds: float) -> None:
        if not math.isfinite(delay_seconds) or delay_seconds <= 0:
            return
        until = asyncio.get_running_loop().time() + delay_seconds
        self._cooldown_until = max(self._cooldown_until, until)

_limiters: dict[tuple[str, RateLimitSettings], LocalRateLimiter] = {}
_service_name = "unknown"


def get_provider_rate_limiter(provider: str) -> tuple[LocalRateLimiter, RateLimitSettings]:
    settings = read_rate_limit_settings()
    key = (provider.strip().lower(), settings)
    limiter = _limiters.get(key)
    if limiter is None:
        limiter = LocalRateLimiter(
            settings.calls_per_second or 1.0,
            enabled=settings.enabled,
        )
        _limiters[key] = limiter
    return limiter, settings


def initialize_rate_limiter(service: str, provider: str) -> None:
    global _service_name
    limiter, settings = get_provider_rate_limiter(provider)
    _service_name = service
    logger.info(
        "Search rate limiter initialized service=%s provider=%s enabled=%s "
        "calls_per_second=%s min_interval_ms=%s scope=local_process",
        service,
        provider,
        settings.enabled,
        settings.calls_per_second,
        round(limiter.min_interval_seconds * 1000),
    )


def rate_limiter_service_name() -> str:
    return _service_name
