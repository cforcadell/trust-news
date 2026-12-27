import asyncio
import email.utils
import hashlib
import itertools
import json
import threading
import logging
import math
import os
import random
from datetime import datetime, timezone

from .cache import read_search_cache_settings, search_response_cache
from .limits import effective_max_results
from .errors import SearchConfigurationError, SearchProviderError, SearchRateLimitTimeout
from .exa import ExaSearchProvider
from .models import ExtractResult, SearchRequest
from .provider import SearchProvider
from .tavily import TavilySearchProvider
from .rate_limiter import (
    get_provider_rate_limiter,
    rate_limiter_service_name,
    read_rate_limit_settings,
)


_providers: dict[str, SearchProvider] = {"tavily": TavilySearchProvider(), "exa": ExaSearchProvider()}
logger = logging.getLogger("common.search")
_provider_identities = {}
_provider_generations = itertools.count()
_provider_identity_lock = threading.Lock()


def _response_cache_key(provider, request):
    with _provider_identity_lock:
        identity = _provider_identities.get(provider.name)
        if identity is None or identity[0] is not provider:
            identity = (provider, next(_provider_generations))
            _provider_identities[provider.name] = identity
    payload = {
        "operation": "search", "provider": provider.name, "generation": identity[1],
        "settings": provider.cache_config(), "request": request.model_dump(),
        "credential_scope": hashlib.sha256(os.getenv("API_KEY_PROVIDER", "").encode()).hexdigest(),
    }
    payload["request"]["max_results"] = effective_max_results(request.max_results)
    payload["request"]["include_domains"] = sorted(set(request.include_domains))
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()



def register_search_provider(name: str, provider: SearchProvider) -> None:
    _providers[name.strip().lower()] = provider


def get_search_provider(name: str | None = None) -> SearchProvider:
    key = (name or os.getenv("SEARCH_PROVIDER", "tavily")).strip().lower()
    if key not in _providers:
        raise SearchConfigurationError(f"Unknown search provider: {key}")
    return _providers[key]


def get_search_plan(name: str | None = None) -> dict:
    """Provider-neutral capabilities and effective settings for cache and orchestration."""
    provider = get_search_provider(name)
    primary = provider.profile_mode("primary")
    fallback = provider.profile_mode("fallback")
    return {
        "provider": provider.name,
        "primary_mode": primary,
        "fallback_mode": fallback if fallback and fallback != primary else None,
        "primary_requires_selection": bool(primary and primary != provider.default_mode()),
        "cache_config": provider.cache_config(),
    }


async def extract_with_provider(provider_name: str | None, url: str, *, require_live: bool = False) -> ExtractResult:
    """Resolve a provider capability without coupling evidence search to its API."""
    provider = get_search_provider(provider_name)
    if not provider.supports_extract(require_live=require_live):
        return await provider.extract(url, require_live=require_live)
    return await _execute_with_retries(
        provider,
        "extract",
        lambda: provider.extract(url, require_live=require_live),
    )


async def search_with_provider(
    provider_name: str | None,
    query: str,
    max_sources: int,
    include_domains: list[str] | None = None,
    external_source_policy: str = "none",
    search_type: str | None = None,
    search_profile: str = "primary",
) -> dict:
    provider = get_search_provider(provider_name)
    mode = provider.legacy_mode(search_type) if search_type else provider.profile_mode(search_profile)
    if search_profile == "fallback" and not mode:
        raise SearchConfigurationError(f"Search provider {provider.name} has no fallback profile")
    request = SearchRequest(
        query=query, max_results=max_sources, include_domains=include_domains or [],
        external_source_policy=external_source_policy,
        search_type=search_type,
        search_profile=search_profile, search_mode=mode,
    )
    request.max_results = effective_max_results(request.max_results)
    async def load():
        results = await _execute_with_retries(provider, "search", lambda: provider.search(request))
        return {"results": [item.model_dump(exclude_none=True) for item in results],
                "search_profile": search_profile, "search_mode": mode, "search_type": mode}
    response, status = await search_response_cache.get_or_load(
        _response_cache_key(provider, request), load, read_search_cache_settings())
    logger.info("Search response cache provider=%s status=%s scope=local_process", provider.name, status)
    response["provider_cache"] = {"status": status, "scope": "local_process"}
    return response


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    if not value:
        return None
    try:
        seconds = float(value.strip())
        return seconds if math.isfinite(seconds) and seconds >= 0 else None
    except ValueError:
        pass
    try:
        retry_at = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return max(0.0, (retry_at - current).total_seconds())


async def _execute_with_retries(provider: SearchProvider, operation: str, call):
    settings = read_rate_limit_settings()
    limiter, _ = get_provider_rate_limiter(provider.name)
    deadline = asyncio.get_running_loop().time() + settings.max_wait_seconds
    attempts = max(1, int(os.getenv("SEARCH_MAX_RETRIES", "2")))
    base_delay = max(0.0, float(os.getenv("SEARCH_RETRY_DELAY", "0.25")))
    max_delay = max(base_delay, float(os.getenv("SEARCH_RETRY_MAX_DELAY", "5")))
    jitter_ratio = float(os.getenv("SEARCH_RETRY_JITTER_RATIO", "0.2"))
    if not 0 <= jitter_ratio <= 1:
        raise SearchConfigurationError("SEARCH_RETRY_JITTER_RATIO must be between 0 and 1")

    for attempt in range(1, attempts + 1):
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            logger.warning(
                "Search rate limit wait budget exhausted service=%s provider=%s operation=%s",
                rate_limiter_service_name(),
                provider.name,
                operation,
            )
            raise SearchRateLimitTimeout("Search provider rate limit wait budget exhausted")
        try:
            waited = await limiter.acquire(remaining)
        except SearchRateLimitTimeout:
            logger.warning(
                "Search rate limit wait timed out service=%s provider=%s operation=%s",
                rate_limiter_service_name(),
                provider.name,
                operation,
            )
            raise
        started = asyncio.get_running_loop().time()
        try:
            result = await call()
            logger.info(
                "Search provider call service=%s provider=%s operation=%s attempt=%s "
                "rate_wait_ms=%s latency_ms=%s outcome=success",
                rate_limiter_service_name(),
                provider.name,
                operation,
                attempt,
                round(waited * 1000),
                round((asyncio.get_running_loop().time() - started) * 1000),
            )
            return result
        except SearchConfigurationError as exc:
            logger.warning(
                "Search provider configuration failed service=%s provider=%s operation=%s error_type=%s",
                rate_limiter_service_name(),
                provider.name,
                operation,
                type(exc).__name__,
            )
            raise
        except Exception as exc:
            status_code = exc.status_code if isinstance(exc, SearchProviderError) else None
            logger.warning(
                "Search provider call service=%s provider=%s operation=%s attempt=%s "
                "rate_wait_ms=%s latency_ms=%s outcome=failed status_code=%s error_code=%s",
                rate_limiter_service_name(),
                provider.name,
                operation,
                attempt,
                round(waited * 1000),
                round((asyncio.get_running_loop().time() - started) * 1000),
                status_code,
                getattr(exc, "error_code", None),
            )
            retryable = not isinstance(exc, SearchProviderError) or status_code in {
                408, 429, 500, 502, 503, 504,
            } or getattr(exc, "error_code", None) in {
                "PROVIDER_TIMEOUT", "PROVIDER_NETWORK_ERROR", "PROVIDER_TRANSPORT_ERROR",
                "PROVIDER_UNAVAILABLE",
            }
            if not retryable:
                raise

            if status_code == 429:
                retry_after = parse_retry_after(
                    exc.retry_after if isinstance(exc, SearchProviderError) else None
                )
                cooldown = retry_after
                if cooldown is None:
                    exponential = min(max_delay, max(0.05, base_delay) * (2 ** (attempt - 1)))
                    cooldown = exponential * random.uniform(1 - jitter_ratio, 1 + jitter_ratio)
                limiter.extend_cooldown(cooldown)
                logger.warning(
                    "Search provider rate limited service=%s provider=%s "
                    "retry_after_seconds=%s cooldown_seconds=%s",
                    rate_limiter_service_name(),
                    provider.name,
                    retry_after,
                    round(cooldown, 3),
                )
            elif attempt < attempts:
                exponential = min(max_delay, base_delay * (2 ** (attempt - 1)))
                delay = exponential * random.uniform(1 - jitter_ratio, 1 + jitter_ratio)
                remaining = deadline - asyncio.get_running_loop().time()
                if delay >= remaining:
                    raise SearchProviderError(
                        provider.name,
                        "Search provider retry delay exceeds the configured wait budget",
                        error_code="SEARCH_RETRY_BUDGET_EXHAUSTED",
                    ) from exc
                await asyncio.sleep(delay)

            if attempt >= attempts:
                if isinstance(exc, SearchProviderError):
                    raise
                raise SearchProviderError(
                    provider.name, str(exc) or exc.__class__.__name__
                ) from exc

    raise SearchProviderError(provider.name, "Search provider attempts exhausted")
