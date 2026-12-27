import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

from common.search import SearchProvider, SearchProviderError, SearchResult
from common.search.errors import SearchConfigurationError, SearchRateLimitTimeout
from common.search.factory import parse_retry_after, search_with_provider
from common.search.models import ExtractResult, SearchRequest
from common.search.rate_limiter import (
    LocalRateLimiter,
    get_provider_rate_limiter,
    initialize_rate_limiter,
    read_rate_limit_settings,
)


@pytest.mark.asyncio
async def test_local_limiter_spaces_concurrent_calls(monkeypatch):
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "50")
    limiter, _ = get_provider_rate_limiter("concurrent-test")
    starts = []

    async def request_turn():
        await limiter.acquire(1)
        starts.append(asyncio.get_running_loop().time())

    await asyncio.gather(*(request_turn() for _ in range(4)))
    assert all(right - left >= 0.015 for left, right in zip(starts, starts[1:]))


@pytest.mark.asyncio
async def test_no_burst_after_idle_or_event_loop_delay():
    limiter = LocalRateLimiter(100)
    await limiter.acquire(1)
    await asyncio.sleep(0.04)

    first = asyncio.get_running_loop().time()
    await limiter.acquire(1)
    second = asyncio.get_running_loop().time()
    await limiter.acquire(1)
    third = asyncio.get_running_loop().time()

    assert second - first < 0.02
    assert third - second >= 0.008


@pytest.mark.asyncio
async def test_timeout_and_cancelled_waiter_release_the_queue():
    limiter = LocalRateLimiter(20)
    await limiter.acquire(1)
    with pytest.raises(SearchRateLimitTimeout):
        await limiter.acquire(0.005)

    waiter = asyncio.create_task(limiter.acquire(1))
    await asyncio.sleep(0)
    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter

    await limiter.acquire(1)


@pytest.mark.asyncio
async def test_cooldown_extends_without_being_shortened():
    limiter = LocalRateLimiter(1000)
    limiter.extend_cooldown(0.04)
    limiter.extend_cooldown(0.005)

    started = asyncio.get_running_loop().time()
    await limiter.acquire(1)
    assert asyncio.get_running_loop().time() - started >= 0.03


@pytest.mark.asyncio
async def test_updated_cooldown_is_respected_by_a_waiter_already_in_queue():
    limiter = LocalRateLimiter(10)
    await limiter.acquire(1)
    waiter = asyncio.create_task(limiter.acquire(1))
    await asyncio.sleep(0.01)

    limiter.extend_cooldown(0.15)
    cooldown_started = asyncio.get_running_loop().time()
    await waiter

    assert asyncio.get_running_loop().time() - cooldown_started >= 0.12


@pytest.mark.asyncio
async def test_disabled_spacing_keeps_429_cooldown_and_does_not_rate_limit():
    limiter = LocalRateLimiter(1, enabled=False)
    started = asyncio.get_running_loop().time()
    await limiter.acquire(1)
    await limiter.acquire(1)
    assert asyncio.get_running_loop().time() - started < 0.02

    limiter.extend_cooldown(0.03)
    cooldown_started = asyncio.get_running_loop().time()
    await limiter.acquire(1)
    assert asyncio.get_running_loop().time() - cooldown_started >= 0.02


def test_rate_limit_configuration_validation(monkeypatch):
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "0.8")
    settings = read_rate_limit_settings()
    assert settings.enabled
    assert settings.calls_per_second == 0.8
    assert settings.min_interval_seconds == 1.25

    for invalid in ("0", "-1", "nan", "inf", "not-a-number"):
        monkeypatch.setenv("RATE_LIMITING_PER_SECOND", invalid)
        with pytest.raises(SearchConfigurationError):
            initialize_rate_limiter("test", "exa")

    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "1")
    for invalid in ("0", "-1", "nan", "inf", "invalid"):
        monkeypatch.setenv("RATE_LIMITING_MAX_WAIT_SECONDS", invalid)
        with pytest.raises(SearchConfigurationError):
            initialize_rate_limiter("test", "exa")


def test_disabled_rate_limiter_ignores_unused_rate(monkeypatch):
    monkeypatch.setenv("RATE_LIMITING_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "nan")
    settings = read_rate_limit_settings()
    assert not settings.enabled
    assert settings.calls_per_second is None


def test_parse_retry_after_seconds_and_http_date():
    now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
    assert parse_retry_after("2.5") == 2.5
    assert parse_retry_after(format_datetime(now + timedelta(seconds=4)), now=now) == 4
    assert parse_retry_after("invalid", now=now) is None


class RetryingProvider(SearchProvider):
    name = "rate-limit-retry-test"

    def __init__(self, *, retry_after="0.03"):
        self.search_starts = []
        self.calls = 0
        self.retry_after = retry_after

    def supports_extract(self, *, require_live: bool = False) -> bool:
        return True

    async def search(self, request: SearchRequest):
        self.search_starts.append(asyncio.get_running_loop().time())
        self.calls += 1
        if self.calls == 1:
            raise SearchProviderError(
                self.name,
                "rate limited",
                status_code=429,
                retry_after=self.retry_after,
                error_code="PROVIDER_RATE_LIMITED",
            )
        return [SearchResult(url="https://example.org/report")]

    async def extract(self, url: str, *, require_live: bool = False) -> ExtractResult:
        self.search_starts.append(asyncio.get_running_loop().time())
        return ExtractResult(requested_url=url, status="unsupported")


class NoExtractProvider(SearchProvider):
    name = "no-extract-rate-limit-test"

    async def search(self, request: SearchRequest):
        return [SearchResult(url="https://example.org/report")]


@pytest.mark.asyncio
async def test_search_retries_obey_cooldown_and_extraction_shares_provider_limiter(monkeypatch):
    import common.search.factory as factory

    monkeypatch.setenv("RATE_LIMITING_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "100")
    monkeypatch.setenv("RATE_LIMITING_MAX_WAIT_SECONDS", "1")
    monkeypatch.setenv("SEARCH_MAX_RETRIES", "2")
    monkeypatch.setenv("SEARCH_RETRY_DELAY", "0")
    monkeypatch.setenv("SEARCH_RETRY_JITTER_RATIO", "0")
    provider = RetryingProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)

    result = await search_with_provider(provider.name, "query", 1)
    assert result["results"][0]["url"] == "https://example.org/report"
    assert provider.search_starts[1] - provider.search_starts[0] >= 0.025

    before_extract = asyncio.get_running_loop().time()
    await factory.extract_with_provider(provider.name, "https://example.org/report")
    assert provider.search_starts[-1] - before_extract >= 0
    assert provider.search_starts[-1] - provider.search_starts[1] >= 0.008


@pytest.mark.asyncio
async def test_unsupported_extract_does_not_consume_a_provider_turn(monkeypatch):
    import common.search.factory as factory

    monkeypatch.setenv("RATE_LIMITING_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "1")
    monkeypatch.setenv("RATE_LIMITING_MAX_WAIT_SECONDS", "0.05")
    provider = NoExtractProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)

    result = await factory.extract_with_provider(provider.name, "https://example.org/report")
    assert result.status == "unsupported"
    search = await search_with_provider(provider.name, "query", 1)
    assert search["results"][0]["url"] == "https://example.org/report"


@pytest.mark.asyncio
async def test_429_without_retry_after_uses_exponential_backoff(monkeypatch):
    import common.search.factory as factory

    monkeypatch.setenv("RATE_LIMITING_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "1000")
    monkeypatch.setenv("RATE_LIMITING_MAX_WAIT_SECONDS", "1")
    monkeypatch.setenv("SEARCH_MAX_RETRIES", "2")
    monkeypatch.setenv("SEARCH_RETRY_DELAY", "0")
    monkeypatch.setenv("SEARCH_RETRY_JITTER_RATIO", "0")
    provider = RetryingProvider(retry_after=None)
    monkeypatch.setitem(factory._providers, provider.name, provider)

    await search_with_provider(provider.name, "query", 1)

    assert provider.search_starts[1] - provider.search_starts[0] >= 0.045


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider_name", "module_name"),
    [
        ("exa", "common.search.exa"),
        ("tavily", "common.search.tavily"),
    ],
)
async def test_provider_adapters_preserve_retry_after_on_429(
    monkeypatch, provider_name, module_name,
):
    import importlib
    import httpx

    import common.search.factory as factory

    module = importlib.import_module(module_name)
    request = httpx.Request("POST", "https://search.example")
    response = httpx.Response(429, headers={"Retry-After": "3"}, request=request)

    class Client:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, *args, **kwargs):
            return response

    monkeypatch.setattr(module.httpx, "AsyncClient", Client)
    monkeypatch.setenv("API_KEY_PROVIDER", "test-key")
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setenv("RATE_LIMITING_ENABLED", "false")
    monkeypatch.setenv("SEARCH_MAX_RETRIES", "1")

    with pytest.raises(SearchProviderError) as error:
        await search_with_provider(provider_name, "query", 1)

    assert error.value.status_code == 429
    assert error.value.retry_after == "3"
    assert error.value.error_code == "PROVIDER_RATE_LIMITED"


def test_provider_limiters_are_shared_per_provider_and_independent_across_providers(monkeypatch):
    monkeypatch.setenv("RATE_LIMITING_PER_SECOND", "10")
    exa_first, _ = get_provider_rate_limiter("exa")
    exa_second, _ = get_provider_rate_limiter("exa")
    tavily, _ = get_provider_rate_limiter("tavily")

    assert exa_first is exa_second
    assert exa_first is not tavily
