import asyncio
from dataclasses import replace

import pytest

from common.search import SearchProvider, SearchResult
from common.search.cache import MemorySearchCache, SearchCacheSettings, read_search_cache_settings, search_cache_scope
from common.search.errors import SearchConfigurationError
from common.search import factory


def response(value='result'):
    return {'results': [{'url': 'https://example.test/report', 'content': value}]}


@pytest.mark.asyncio
async def test_fixed_expiry_does_not_slide_and_copies_are_isolated():
    now = [0.0]
    cache = MemorySearchCache(clock=lambda: now[0])
    calls = []
    async def load():
        calls.append(True)
        return response()
    settings = SearchCacheSettings(ttl_seconds=100, empty_ttl_seconds=1)
    first, status = await cache.get_or_load('key', load, settings)
    assert status == 'MISS'
    first['results'][0]['content'] = 'mutated'
    now[0] = 99
    second, status = await cache.get_or_load('key', load, settings)
    assert status == 'HIT' and second['results'][0]['content'] == 'result'
    now[0] = 100
    assert (await cache.get_or_load('key', load, settings))[1] == 'MISS'
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_empty_results_expire_earlier_and_errors_are_not_cached():
    now = [0.0]
    cache = MemorySearchCache(clock=lambda: now[0])
    calls = []
    async def empty():
        calls.append(True)
        return {'results': []}
    settings = SearchCacheSettings(ttl_seconds=100, empty_ttl_seconds=1)
    await cache.get_or_load('empty', empty, settings)
    assert (await cache.get_or_load('empty', empty, settings))[1] == 'HIT'
    now[0] = 1
    await cache.get_or_load('empty', empty, settings)
    assert len(calls) == 2
    async def fail():
        calls.append(False)
        raise RuntimeError('provider failed')
    for _ in range(2):
        with pytest.raises(RuntimeError):
            await cache.get_or_load('error', fail, settings)
    assert calls.count(False) == 2


@pytest.mark.asyncio
async def test_lru_byte_budget_and_oversized_responses():
    cache = MemorySearchCache()
    settings = SearchCacheSettings(max_entries=2, max_bytes=2000)
    async def load():
        return response()
    for key in ['one', 'two', 'one', 'three']:
        await cache.get_or_load(key, load, settings)
    assert set(cache.entries) == {'one', 'three'}
    assert cache.stats()['evicted'] == 1
    async def huge():
        return response('x' * 3000)
    await cache.get_or_load('huge', huge, settings)
    assert 'huge' not in cache.entries
    assert cache.bytes_used <= settings.max_bytes
    small = replace(settings, max_bytes=650)
    for key in ['a', 'b', 'c']:
        await cache.get_or_load(key, load, small)
    assert cache.bytes_used <= 650
    assert len(cache.entries) == 1


@pytest.mark.asyncio
async def test_identical_concurrent_searches_share_one_call_and_independent_copies():
    cache = MemorySearchCache()
    calls = []
    started, release = asyncio.Event(), asyncio.Event()
    async def load():
        calls.append(True)
        started.set()
        await release.wait()
        return response()
    tasks = [asyncio.create_task(cache.get_or_load('key', load, SearchCacheSettings())) for _ in range(8)]
    await started.wait()
    await asyncio.sleep(0)
    release.set()
    results = await asyncio.gather(*tasks)
    assert len(calls) == 1
    assert [s for _, s in results].count('SHARED') == 7
    results[0][0]['results'].clear()
    assert len(results[1][0]['results']) == 1


@pytest.mark.asyncio
async def test_one_cancelled_waiter_preserves_call_for_remaining_waiter():
    cache = MemorySearchCache()
    started, release = asyncio.Event(), asyncio.Event()
    async def load():
        started.set()
        await release.wait()
        return response()
    first = asyncio.create_task(cache.get_or_load('key', load, SearchCacheSettings()))
    await started.wait()
    second = asyncio.create_task(cache.get_or_load('key', load, SearchCacheSettings()))
    await asyncio.sleep(0)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    release.set()
    assert (await second)[1] == 'SHARED'
    assert cache.stats()['entries'] == 1


@pytest.mark.asyncio
async def test_last_cancelled_waiter_cancels_provider_and_cleans_flight():
    cache = MemorySearchCache()
    started, cancelled = asyncio.Event(), asyncio.Event()
    async def load():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
    task = asyncio.create_task(cache.get_or_load('key', load, SearchCacheSettings()))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.wait_for(cancelled.wait(), 1)
    await asyncio.sleep(0)
    assert cache.stats()['entries'] == cache.stats()['inflight'] == 0


@pytest.mark.asyncio
async def test_cold_and_disabled_bypass_reads_writes_and_sharing():
    cache = MemorySearchCache()
    calls = []
    async def load():
        calls.append(True)
        return response(str(len(calls)))
    settings = SearchCacheSettings()
    await cache.get_or_load('key', load, settings)
    with search_cache_scope(enabled=False):
        with search_cache_scope(enabled=True):
            assert (await cache.get_or_load('key', load, settings))[1] == 'BYPASS'
            assert (await cache.get_or_load('key', load, settings))[1] == 'BYPASS'
    assert (await cache.get_or_load('key', load, settings))[0]['results'][0]['content'] == '1'
    assert (await cache.get_or_load('key', load, replace(settings, enabled=False)))[1] == 'BYPASS'
    assert len(calls) == 4


@pytest.mark.parametrize('name,value', [
    ('SEARCH_CACHE_TTL_SECONDS', '86401'), ('SEARCH_CACHE_TTL_SECONDS', 'nan'),
    ('SEARCH_CACHE_TTL_SECONDS', '0'), ('SEARCH_CACHE_EMPTY_TTL_SECONDS', '3601'),
    ('SEARCH_CACHE_MAX_BYTES', '0'), ('SEARCH_CACHE_MAX_ENTRIES', '-1'),
    ('SEARCH_CACHE_ENABLED', 'invalid'),
])
def test_invalid_settings_fail_explicitly(name, value, monkeypatch):
    monkeypatch.setenv(name, value)
    with pytest.raises(SearchConfigurationError):
        read_search_cache_settings()


def test_ttl_accepts_exactly_24_hours(monkeypatch):
    monkeypatch.setenv('SEARCH_CACHE_TTL_SECONDS', '86400')
    assert read_search_cache_settings().ttl_seconds == 86400


class CountingProvider(SearchProvider):
    name = 'counting-cache-test'
    def __init__(self):
        self.calls = 0
    def cache_config(self):
        import os
        return {**super().cache_config(), 'mode': os.getenv('TEST_CACHE_MODE', 'a')}
    async def search(self, request):
        self.calls += 1
        return [SearchResult(url='https://example.test/report', content=str(self.calls))]


@pytest.mark.asyncio
async def test_factory_key_covers_request_provider_configuration_and_credential_scope(monkeypatch):
    provider = CountingProvider()
    monkeypatch.setitem(factory._providers, provider.name, provider)
    monkeypatch.setattr(factory, 'search_response_cache', MemorySearchCache())
    monkeypatch.setenv('RATE_LIMITING_ENABLED', 'false')
    first = await factory.search_with_provider(provider.name, 'query', 2)
    assert first['provider_cache']['status'] == 'MISS'
    assert (await factory.search_with_provider(provider.name, 'query', 2))['provider_cache']['status'] == 'HIT'
    for options in [{'query': 'other'}, {'max_sources': 3}, {'include_domains': ['example.test']},
                    {'external_source_policy': 'official_first'}]:
        kwargs = {'query': 'query', 'max_sources': 2, **options}
        assert (await factory.search_with_provider(provider.name, **kwargs))['provider_cache']['status'] == 'MISS'
    monkeypatch.setenv('TEST_CACHE_MODE', 'b')
    assert (await factory.search_with_provider(provider.name, 'query', 2))['provider_cache']['status'] == 'MISS'
    monkeypatch.setenv('API_KEY_PROVIDER', 'new-test-credential')
    assert (await factory.search_with_provider(provider.name, 'query', 2))['provider_cache']['status'] == 'MISS'
    replacement = CountingProvider()
    monkeypatch.setitem(factory._providers, provider.name, replacement)
    assert (await factory.search_with_provider(provider.name, 'query', 2))['provider_cache']['status'] == 'MISS'
    assert replacement.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('provider_name', ['exa', 'tavily'])
async def test_provider_http_response_is_reused(monkeypatch, provider_name):
    calls = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {'results': [{'url': 'https://example.test/report', 'title': 'Report'}]}
    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, **kwargs):
            calls.append(url)
            return Response()
    import httpx
    monkeypatch.setattr(httpx, 'AsyncClient', Client)
    monkeypatch.setattr(factory, 'search_response_cache', MemorySearchCache())
    monkeypatch.setenv('RATE_LIMITING_ENABLED', 'false')
    monkeypatch.setenv('API_KEY_PROVIDER', 'test-credential')
    for expected in ['MISS', 'HIT']:
        result = await factory.search_with_provider(provider_name, 'same query', 2)
        assert result['provider_cache']['status'] == expected
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_uncacheable_value_does_not_break_successful_operation():
    cache = MemorySearchCache()
    async def load():
        return {'results': [{'score': float('nan')}]}
    result, status = await cache.get_or_load('key', load, SearchCacheSettings())
    assert status == 'MISS' and result['results']
    assert cache.stats()['entries'] == 0


@pytest.mark.asyncio
async def test_failed_shared_call_can_be_retried():
    cache = MemorySearchCache()
    started, release = asyncio.Event(), asyncio.Event()
    calls = []
    async def fail():
        calls.append(True)
        started.set()
        await release.wait()
        raise RuntimeError('failure')
    first = asyncio.create_task(cache.get_or_load('key', fail, SearchCacheSettings()))
    await started.wait()
    second = asyncio.create_task(cache.get_or_load('key', fail, SearchCacheSettings()))
    await asyncio.sleep(0)
    release.set()
    results = await asyncio.gather(first, second, return_exceptions=True)
    assert all(isinstance(item, RuntimeError) for item in results)
    assert len(calls) == 1
    assert cache.stats()['entries'] == cache.stats()['inflight'] == 0
    async def succeed():
        return response()
    assert (await cache.get_or_load('key', succeed, SearchCacheSettings()))[1] == 'MISS'
