import json
import asyncio
import base64
import time

import httpx
import pytest
import rsa
from jose import jwt
from fastapi import FastAPI

from common.security import engine


def test_policy_files_are_explicit_and_unique():
    for path in ("api/admin/s03-policy.json", "api/news-handler/s03-policy.json", "api/common/security/runtime-policy.json"):
        with open(path, encoding="utf-8") as handle:
            rows = json.load(handle)
        policies = [engine.Policy.parse(row) for row in rows]
        assert len({(policy.method, policy.path) for policy in policies}) == len(policies)
        assert all(policy.callers and policy.action for policy in policies)


def test_owner_scope_requires_human():
    with pytest.raises(ValueError, match="requires a user"):
        engine.Policy.parse({
            "method": "GET", "path": "/item/{id}", "action": "item:read",
            "callers": ["caller"], "user_required": False, "roles": [], "scope": "own",
        })


def test_internal_route_denies_untrusted_callers_and_wrong_user(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "jwt", object())
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/item/{item_id}")
    async def get_item(item_id: str):
        return {"item_id": item_id}

    path = tmp_path / "policy.json"
    path.write_text(json.dumps([{
        "method": "GET", "path": "/item/{item_id}", "action": "item:read",
        "callers": ["gateway"], "user_required": True, "roles": [], "scope": "own",
    }]), encoding="utf-8")

    async def fake_verify(self, token, *, audience, clients):
        if token == "service":
            if audience != "resource" or "gateway" not in clients:
                raise AssertionError("unexpected service policy")
            return {"azp": "gateway", "sub": "service-sub", "preferred_username": "service-account-gateway"}
        if token == "user":
            if "web" not in clients:
                raise AssertionError("unexpected user policy")
            return {"azp": "web", "sub": "user-sub", "iss": "https://issuer", "realm_access": {"roles": []}}
        if token == "wrong-service":
            return {"azp": "other", "sub": "service-sub", "preferred_username": "service-account-other"}
        raise AssertionError("unexpected token")

    monkeypatch.setattr(engine.KeycloakVerifier, "verify", fake_verify)

    async def owner_check(request, call):
        return request.path_params["item_id"] == "owned" and call.user_sub == "user-sub"

    guard = engine.InternalSecurity(app, audience="resource", issuer="https://issuer",
                                    jwks_url="https://issuer/certs", policy_file=str(path),
                                    user_clients=frozenset({"web"}), owner_check=owner_check)
    guard.install()
    async def requests():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/item/owned")).status_code == 401
            assert (await client.get("/item/owned", headers={"Authorization": "Bearer service"})).status_code == 401
            assert (await client.get("/item/owned", headers={"Authorization": "Bearer wrong-service", engine.USER_TOKEN_HEADER: "user"})).status_code == 401
            headers = {"Authorization": "Bearer service", engine.USER_TOKEN_HEADER: "user"}
            assert (await client.get("/item/other", headers=headers)).status_code == 403
            assert (await client.get("/item/owned", headers=headers)).status_code == 200

    asyncio.run(asyncio.wait_for(requests(), timeout=10))


def test_route_without_policy_cannot_start(monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "jwt", object())
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/uncovered")
    async def uncovered():
        return {}

    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")
    guard = engine.InternalSecurity(app, audience="resource", issuer="https://issuer",
                                    jwks_url="https://issuer/certs", policy_file=str(path),
                                    user_clients=frozenset({"web"}))
    with pytest.raises(ValueError, match="Missing policy"):
        guard.install()


@pytest.mark.asyncio
@pytest.mark.parametrize("algorithm", ["HS256", "HS384", "HS512"])
async def test_verifier_rejects_non_rs256_before_fetching_keys(algorithm):
    verifier = engine.KeycloakVerifier(issuer="https://issuer", jwks_url="https://issuer/certs")

    async def forbidden_key(kid):
        raise AssertionError("Non-RS256 tokens must be rejected before JWKS access")

    verifier._key = forbidden_key
    token = jwt.encode({"sub": "user"}, "local-test-secret", algorithm=algorithm, headers={"kid": "local"})

    with pytest.raises(engine.HTTPException) as exc:
        await verifier.verify(token, audience="resource", clients=frozenset({"web"}))

    assert exc.value.status_code == 401


def test_real_signature_issuer_audience_and_client():
    public, private = rsa.newkeys(1024)
    def b64(value):
        return base64.urlsafe_b64encode(value.to_bytes((value.bit_length() + 7) // 8, "big")).decode().rstrip("=")

    key = {"kty": "RSA", "kid": "local", "use": "sig", "n": b64(public.n), "e": b64(public.e)}
    verifier = engine.KeycloakVerifier(issuer="https://issuer", jwks_url="https://issuer/certs")

    async def fake_key(kid):
        assert kid == "local"
        return key

    verifier._key = fake_key
    now = int(time.time())
    claims = {"sub": "user", "iss": "https://issuer", "aud": "resource", "azp": "web", "iat": now, "exp": now + 60}

    def signed(values):
        return jwt.encode(values, private.save_pkcs1().decode(), algorithm="RS256", headers={"kid": "local"})

    async def checks():
        assert (await verifier.verify(signed(claims), audience="resource", clients=frozenset({"web"})))["sub"] == "user"
        for changed in ({"iss": "https://wrong"}, {"aud": "wrong"}, {"azp": "wrong"}, {"exp": now - 1}):
            with pytest.raises(Exception) as exc:
                await verifier.verify(signed({**claims, **changed}), audience="resource", clients=frozenset({"web"}))
            assert exc.value.status_code == 401
        with pytest.raises(Exception) as exc:
            await verifier.verify(signed({**claims, "sub": ""}), audience="resource", clients=frozenset({"web"}))
        assert exc.value.status_code == 401

    asyncio.run(checks())


@pytest.mark.asyncio
@pytest.mark.parametrize("first_status,second_status,expected_tokens", [(401, 200, 2), (401, 401, 2), (403, 200, 1)])
async def test_order_eligibility_refreshes_only_rejected_service_token(monkeypatch, first_status, second_status, expected_tokens):
    from common.utils.order_lifecycle import order_execution_allowed
    from common.utils.kafka_delivery import retryable_handler_error, handler_http_status

    tokens = []
    calls = []

    def respond(request):
        if request.method == "POST":
            token = f"token-{len(tokens) + 1}"
            tokens.append(token)
            return httpx.Response(200, json={"access_token": token, "expires_in": 300})
        calls.append(request.headers["Authorization"])
        status = first_status if len(calls) == 1 else second_status
        return httpx.Response(status, json={"allowed": status == 200})

    original_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original_client(
        transport=httpx.MockTransport(respond), **kwargs))
    monkeypatch.setenv("S03_ENABLED", "true")
    monkeypatch.setattr(engine, "_outbound_client", engine.ServiceTokenClient(
        token_url="https://issuer.example/token", client_id="validator", client_secret="test-secret"))

    if first_status == 401 and second_status == 200:
        assert await order_execution_allowed("order", assertion_id="1", validator_id="validator")
        assert calls == ["Bearer token-1", "Bearer token-2"]
        # Concurrent stale callers reuse the replacement rather than refreshing it again.
        assert (await engine.internal_headers("assermetry-news-handler",
                                              rejected_authorization="Bearer token-1"))["Authorization"] == "Bearer token-2"
    else:
        with pytest.raises(httpx.HTTPStatusError) as error:
            await order_execution_allowed("order", assertion_id="1", validator_id="validator")
        assert handler_http_status(error.value) == (second_status if first_status == 401 else first_status)
        assert not retryable_handler_error(error.value)
    assert len(tokens) == expected_tokens
