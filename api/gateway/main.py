import os
import logging
import ssl
import json
from pathlib import Path
from typing import Any, List
from urllib.parse import urlencode, quote
import aiohttp
from fastapi import FastAPI, Request, HTTPException, Depends, APIRouter, Query, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from pydantic import BaseModel
from dotenv import load_dotenv
from jose import jwt
from gateway.security import RequestSecurityMiddleware
from common.utils.logging_utils import configure_single_line_json_logging
from common.security.engine import KeycloakVerifier, USER_TOKEN_HEADER, internal_headers, resolve_integration_remote
from common.models.async_models import (
    TextoEntrada, 
    PublishRequest, 
    PreGeneratedAssertion,
    PublishWithAssertionsRequest,
    ExtractTextRequest
)

# ============================================================
# Cargar env y Logging
# ============================================================
load_dotenv()

log_level_str = os.getenv("LOG_LEVEL", "INFO").upper()
log_level = getattr(logging, log_level_str, logging.INFO)

configure_single_line_json_logging(log_level)
logger = logging.getLogger("api-gateway")


def positive_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
        if value <= 0:
            raise ValueError
        return value
    except ValueError:
        logger.warning("%s=%r no es un entero positivo; se usara %s", name, raw_value, default)
        return default


GATEWAY_MAX_REQUEST_BODY_BYTES = positive_int_env("GATEWAY_MAX_REQUEST_BODY_BYTES", 5_242_880)

api_docs_enabled = os.getenv("GATEWAY_API_DOCS_ENABLED", "true").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}

app = FastAPI(
    title="Unified API Gateway",
    root_path="/backend",
    docs_url="/docs" if api_docs_enabled else None,
    redoc_url="/redoc" if api_docs_enabled else None,
    openapi_url="/openapi.json" if api_docs_enabled else None,
)
app.add_middleware(
    RequestSecurityMiddleware,
    max_request_body_bytes=GATEWAY_MAX_REQUEST_BODY_BYTES,
    logger=logger,
)

# ============================================================
# Config / constantes (desde env)
# ============================================================
NEWS_HANDLER_URL = os.getenv("NEWS_HANDLER_URL", "http://news-handler.apis.svc.cluster.local:8072")
NEWS_CHAIN_URL = os.getenv("NEWS_CHAIN_URL", "http://news-chain.apis.svc.cluster.local:8073")
IPFS_API_URL = os.getenv("IPFS_API_URL", "http://ipfs-fastapi.apis.svc.cluster.local:8060")
GENERATE_ASSERTIONS_URL = os.getenv("GENERATE_ASSERTIONS_URL", "http://generate-asertions.apis.svc.cluster.local:8071")
ADMIN_URL = os.getenv("ADMIN_URL", "http://admin-service.apis.svc.cluster.local:8400")
BLOCKCHAIN_ENABLED = os.getenv("BLOCKCHAIN_ENABLED", "false").strip().lower() in {"1", "true", "on", "yes"}
ORDER_VALIDATION_DEADLINE_MINUTES = int(os.getenv("ORDER_VALIDATION_DEADLINE_MINUTES", "30"))
if not 0 <= ORDER_VALIDATION_DEADLINE_MINUTES <= 1440:
    raise ValueError("ORDER_VALIDATION_DEADLINE_MINUTES must be between 0 and 1440")
ORDER_VALIDATION_DEADLINE_HEADER = "X-Order-Validation-Deadline-Minutes"


@app.get("/capabilities", tags=["Capabilities"])
async def capabilities():
    return {"blockchain_enabled": BLOCKCHAIN_ENABLED, "evaluation": {
        "schema_version": "evaluation-context-v1", "default_level": "OFF",
        "levels": ["OFF", "SUMMARY", "FULL"], "requires_authorization": True,
        "full_requires_storage": True, "limits_profile": "evaluation-limits-v1"}}


def require_blockchain_enabled() -> None:
    if not BLOCKCHAIN_ENABLED:
        raise HTTPException(status_code=503, detail="BLOCKCHAIN_UNAVAILABLE")

KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "TrustNews")
KEYCLOAK_ISSUER_URL = os.getenv(
    "KEYCLOAK_ISSUER_URL",
    f"https://localhost:7443/auth/realms/{KEYCLOAK_REALM}",
).rstrip("/")
KEYCLOAK_SERVER_INNER_URL = os.getenv(
    "KEYCLOAK_SERVER_INNER_URL",
    "http://localhost:8080/auth",
).rstrip("/")
KEYCLOAK_JWKS_URL = os.getenv(
    "KEYCLOAK_JWKS_URL",
    f"{KEYCLOAK_SERVER_INNER_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs",
).rstrip("/")
KEYCLOAK_EXPECTED_AUDIENCE = os.getenv("KEYCLOAK_EXPECTED_AUDIENCE", "TrustNewsGateway").strip()
KEYCLOAK_ALLOWED_CLIENT_IDS = {
    value.strip()
    for value in os.getenv("KEYCLOAK_ALLOWED_CLIENT_IDS", "TrustNewsWeb").split(",")
    if value.strip()
}
_s03_user_verifier = KeycloakVerifier(
    issuer=KEYCLOAK_ISSUER_URL, jwks_url=KEYCLOAK_JWKS_URL,
    ca_file=os.getenv("S03_CA_FILE") or None,
) if os.getenv("S03_ENABLED", "false").lower() == "true" else None


def presenting_client_id(payload: dict[str, Any]) -> str:
    return str(payload.get("azp") or payload.get("client_id") or "").strip()


def validate_presenting_client(payload: dict[str, Any]) -> None:
    client_id = presenting_client_id(payload)
    if not client_id or client_id == "TrustNewsApi" or client_id not in KEYCLOAK_ALLOWED_CLIENT_IDS:
        raise HTTPException(status_code=401, detail="Cliente JWT no autorizado")

# ============================================================
# Autenticación (Simple Bearer para Swagger)
# ============================================================
security = HTTPBearer()

_integration_routes = json.loads((Path(__file__).resolve().parents[1] / "common/security/integration-routes.json").read_text())
GATEWAY_INTEGRATION_ACTIONS = {(row["method"], row["path"]): row["action"] for row in _integration_routes}
if len(GATEWAY_INTEGRATION_ACTIONS) != len(_integration_routes):
    raise ValueError("Duplicate integration route")


async def get_current_user(request: Request, auth: HTTPAuthorizationCredentials = Depends(security)):
    """Valida el token JWT pegado en Swagger o enviado por el cliente."""
    token = auth.credentials
    if _s03_user_verifier is not None:
        payload = await _s03_user_verifier.verify(
            token, audience=KEYCLOAK_EXPECTED_AUDIENCE, clients=None)
        presenter = presenting_client_id(payload)
        service_account = payload.get("preferred_username") == f"service-account-{presenter}"
        if presenter != "TrustNewsApi" and presenter in KEYCLOAK_ALLOWED_CLIENT_IDS and not service_account:
            return payload
        if (not service_account or presenter in {"TrustNewsApi", "TrustNewsWeb"}
                or presenter.startswith("assermetry-")):
            raise HTTPException(status_code=401, detail="Cliente JWT no autorizado")
        if os.getenv("S03_INTEGRATIONS_ENABLED", "false").lower() != "true":
            raise HTTPException(status_code=403, detail="API integrations disabled")
        route = request.scope.get("route")
        action = GATEWAY_INTEGRATION_ACTIONS.get((request.method, getattr(route, "path", "")))
        if not action:
            raise HTTPException(status_code=403, detail="Integration route denied")
        binding = await resolve_integration_remote(payload, token, action)
        return {**payload, "_s03_actor_type": "integration", "_s03_integration": binding}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(KEYCLOAK_JWKS_URL) as resp:
                if resp.status != 200:
                    raise HTTPException(status_code=500, detail="Error contactando Keycloak")
                jwks = await resp.json()

        unverified_header = jwt.get_unverified_header(token)
        rsa_key = {}
        for key in jwks["keys"]:
            if key["kid"] == unverified_header.get("kid"):
                rsa_key = {k: key[k] for k in ["kty", "kid", "use", "n", "e"]}
                break
        
        if not rsa_key:
            raise HTTPException(status_code=401, detail="Clave de token no válida")

        payload = jwt.decode(
            token,
            rsa_key,
            algorithms=["RS256"],
            issuer=KEYCLOAK_ISSUER_URL,
            audience=KEYCLOAK_EXPECTED_AUDIENCE,
            options={"verify_aud": True, "require_aud": True},
        )
        validate_presenting_client(payload)
        
        user = payload.get('preferred_username') or payload.get('client_id') or "service-account"
        logger.info(f"Token validado para: {user}")
        return payload

    except JWTError as e:
        logger.error(f"JWT Validation Error: {str(e)}")
        raise HTTPException(status_code=401, detail=f"Token inválido: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected Auth Error: {e}")
        raise HTTPException(status_code=401, detail="Error interno de autenticación")


# ============================================================
# Helpers
# ============================================================
async def proxy_request(request: Request, target_url: str, extra_headers: dict[str, str] | None = None):
    protected_target = None
    if target_url.startswith(NEWS_HANDLER_URL.rstrip("/") + "/"):
        protected_target = "assermetry-news-handler"
    elif target_url.startswith(ADMIN_URL.rstrip("/") + "/"):
        protected_target = "assermetry-admin"
    elif target_url.startswith(GENERATE_ASSERTIONS_URL.rstrip("/") + "/"):
        protected_target = "assermetry-generate"
    if os.getenv("S03_ENABLED", "false").lower() == "true" and protected_target:
        if not target_url.startswith("https://"):
            raise HTTPException(status_code=503, detail="Protected target requires HTTPS")
        user_auth = request.headers.get("authorization", "")
        if not user_auth.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="User token required")
        headers = {"Content-Type": request.headers.get("content-type", "application/json")}
        headers.update(await internal_headers(protected_target, user_auth[7:]))
        idempotency_key = request.headers.get("idempotency-key")
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
    else:
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length", USER_TOKEN_HEADER, ORDER_VALIDATION_DEADLINE_HEADER.lower())}
    if extra_headers:
        headers.update(extra_headers)
    # Recuperamos el body en bytes. FastAPI ya lo ha parseado y validado
    # con Pydantic en el endpoint, pero lo mantiene en memoria.
    body = await request.body()
    
    ssl_context = ssl.create_default_context(cafile=os.getenv("S03_CA_FILE") or None) if protected_target and os.getenv("S03_ENABLED", "false").lower() == "true" else None
    async with aiohttp.ClientSession() as session:
        try:
            async with session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=body,
                ssl=ssl_context,
            ) as response:
                resp_content = await response.read()
                try:
                    content_json = await response.json()
                    return JSONResponse(content=content_json, status_code=response.status)
                except:
                    return JSONResponse(content=resp_content.decode(), status_code=response.status)
        except Exception as e:
            logger.error(f"Error conectando con {target_url}: {e}")
            raise HTTPException(status_code=502, detail="Error de comunicación interna")


# Función auxiliar para extraer el client_id con la fórmula solicitada
def get_computed_client_id(payload: dict) -> str:
    if payload.get("_s03_actor_type") == "integration":
        quota_id = payload.get("_s03_integration", {}).get("quota_id")
        if not isinstance(quota_id, str) or not quota_id:
            raise HTTPException(status_code=403, detail="Integration quota unavailable")
        return quota_id
    sub = payload.get("sub", "unknown_sub")
    # Keep the historical owner key stable; azp/client_id is only an
    # authentication constraint, not part of the user's effective identity.
    token_client_id = payload.get("client_id")
    
    if token_client_id:
        return f"{token_client_id}_{sub}"
    else:
        return f"user_{sub}"
    
def is_admin_user(payload: dict) -> bool:
    """Extrae los roles del token JWT y comprueba si tiene el rol trust-admin."""
    if payload.get("_s03_actor_type") == "integration":
        return False
    realm_access = payload.get("realm_access", {})
    roles = realm_access.get("roles", [])
    return "trust-admin" in roles


def is_read_all_user(payload: dict) -> bool:
    if payload.get("_s03_actor_type") == "integration":
        return False
    if os.getenv("S03_ENABLED", "false").lower() != "true":
        return is_admin_user(payload)
    return "trust-read-all" in (payload.get("realm_access") or {}).get("roles", [])


async def require_admin_user(auth_payload: dict = Depends(get_current_user)) -> dict:
    """Require a verified JWT with the realm role for every LLM admin route."""
    if not is_admin_user(auth_payload):
        raise HTTPException(status_code=403, detail="Se requiere el rol trust-admin")
    return auth_payload


async def proxy_admin_request(request: Request, target_url: str, auth_payload: dict):
    """Forward only safe transport headers and a Gateway-derived audit identity."""
    body = await request.body()
    headers = {"Content-Type": request.headers.get("content-type", "application/json")}
    request_id = request.headers.get("x-request-id")
    if request_id:
        headers["X-Request-ID"] = request_id
    if os.getenv("S03_ENABLED", "false").lower() == "true":
        if not target_url.startswith("https://"):
            raise HTTPException(status_code=503, detail="Protected target requires HTTPS")
        user_auth = request.headers.get("authorization", "")
        if not user_auth.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="User token required")
        headers.update(await internal_headers("assermetry-admin", user_auth[7:]))
    else:
        headers["X-Assermetry-Admin-User"] = str(
            auth_payload.get("preferred_username") or auth_payload.get("sub") or "gateway-admin"
        )
    try:
        ssl_context = ssl.create_default_context(cafile=os.getenv("S03_CA_FILE") or None) if os.getenv("S03_ENABLED", "false").lower() == "true" else None
        async with aiohttp.ClientSession() as session:
            async with session.request(request.method, target_url, headers=headers, data=body, ssl=ssl_context) as response:
                content = await response.read()
                try:
                    return JSONResponse(content=await response.json(), status_code=response.status)
                except Exception:
                    return JSONResponse(content=content.decode(), status_code=response.status)
    except Exception as exc:
        logger.error("Error connecting to Admin LLM API: %s", exc.__class__.__name__)
        raise HTTPException(status_code=502, detail="Error de comunicación interna") from exc

# ============================================================
# Router Principal
# ============================================================
router = APIRouter(dependencies=[Depends(get_current_user)])

admin_llm_router = APIRouter(
    prefix="/admin/llm",
    tags=["LLM Administration"],
    dependencies=[Depends(require_admin_user)],
)

admin_clients_router = APIRouter(
    prefix="/admin/clients",
    tags=["Client Administration"],
    dependencies=[Depends(require_admin_user)],
)


@admin_clients_router.api_route("", methods=["GET", "POST"])
async def admin_clients(request: Request, auth_payload: dict = Depends(require_admin_user)):
    suffix = f"?{request.url.query}" if request.url.query else ""
    return await proxy_admin_request(request, f"{ADMIN_URL.rstrip('/')}/clients{suffix}", auth_payload)


@admin_clients_router.api_route("/{client_id}", methods=["GET", "PATCH", "DELETE"])
async def admin_client(client_id: str, request: Request, auth_payload: dict = Depends(require_admin_user)):
    return await proxy_admin_request(request, f"{ADMIN_URL.rstrip('/')}/clients/{quote(client_id, safe='')}", auth_payload)


def admin_target(path: str, query: str = "") -> str:
    suffix = f"?{query}" if query else ""
    return f"{ADMIN_URL.rstrip('/')}/llm/{path}{suffix}"


@admin_llm_router.get("/components")
async def list_llm_components(request: Request, auth_payload: dict = Depends(require_admin_user)):
    return await proxy_admin_request(request, admin_target("components"), auth_payload)


@admin_llm_router.get("/models/openrouter")
async def list_openrouter_models(request: Request, auth_payload: dict = Depends(require_admin_user)):
    query = request.url.query
    target = f"{ADMIN_URL.rstrip('/')}/ai/openrouter/recommendations"
    if query:
        target = f"{target}?{query}"
    return await proxy_admin_request(request, target, auth_payload)


@admin_llm_router.api_route("/components/{component}", methods=["GET", "PUT"])
async def llm_component(component: str, request: Request, auth_payload: dict = Depends(require_admin_user)):
    # Reuse the administrative component route for the consensus configuration.
    target = (f"{ADMIN_URL.rstrip('/')}/config/validator-type-weights" if component == "consensus"
              else admin_target(f"components/{quote(component, safe='')}"))
    return await proxy_admin_request(request, target, auth_payload)


@admin_llm_router.get("/validators")
async def list_llm_validators(
    request: Request,
    type: str | None = Query(None),
    strategy: str | None = Query(None),
    auth_payload: dict = Depends(require_admin_user),
):
    query = urlencode({key: value for key, value in {"type": type, "strategy": strategy}.items() if value is not None})
    return await proxy_admin_request(request, admin_target("validators", query), auth_payload)


@admin_llm_router.api_route("/validators/{validator_id}", methods=["GET", "PUT"])
async def llm_validator(validator_id: str, request: Request, auth_payload: dict = Depends(require_admin_user)):
    return await proxy_admin_request(request, admin_target(f"validators/{quote(validator_id, safe='')}"), auth_payload)

@router.get("/auth/is-admin", tags=["Auth"])
async def check_admin_status(auth_payload: dict = Depends(get_current_user)):
    """Return administrative UI permissions for the authenticated user."""
    return {
        "is_admin": is_admin_user(auth_payload),
        "can_view_all_orders": is_read_all_user(auth_payload),
    }



@router.post("/assertions/generate", tags=["Assertions"])
async def proxy_extraer(
    request: Request,
    body: TextoEntrada,
    auth_payload: dict = Depends(get_current_user)
):
    # 1. Obtener datos del JWT
    client_id = get_computed_client_id(auth_payload)

    # 2. Construir URL correcta
    target_url = f"{GENERATE_ASSERTIONS_URL}/extraer?client_id={client_id}"

    # 3. Proxy
    return await proxy_request(request, target_url)

@router.post("/orders/publishNew", tags=["Orders"])
async def proxy_publish_new(
    request: Request, 
    auth_payload: dict = Depends(get_current_user)
):
    # Pasamos directamente el dict a nuestra función
    client_id = get_computed_client_id(auth_payload)
    
    # Inyectar el client_id como query param al microservicio
    target_url = f"{NEWS_HANDLER_URL}/publishNew?client_id={client_id}"
    
    return await proxy_request(request, target_url, {ORDER_VALIDATION_DEADLINE_HEADER: str(ORDER_VALIDATION_DEADLINE_MINUTES)})

@router.post("/orders/publishWithAssertions", tags=["Orders"])
async def proxy_publish_with_assertions(
    request: Request, 
    auth_payload: dict = Depends(get_current_user)
):
    client_id = get_computed_client_id(auth_payload)
    
    target_url = f"{NEWS_HANDLER_URL}/publishWithAssertions?client_id={client_id}"
    
    return await proxy_request(request, target_url, {ORDER_VALIDATION_DEADLINE_HEADER: str(ORDER_VALIDATION_DEADLINE_MINUTES)})

@router.post("/extract_text_from_url", tags=["News Import"])
async def proxy_extract_text_from_url(
    request: Request,
    body: ExtractTextRequest,
    auth_payload: dict = Depends(get_current_user)
):
    target_url = f"{NEWS_HANDLER_URL}/extract_text_from_url"
    return await proxy_request(request, target_url)

from fastapi import Query

# ============================================================
# Endpoint modificado para aceptar view_all
# ============================================================
@router.get("/orders/list", tags=["Orders"])
async def proxy_get_news(
    request: Request, 
    view_all: bool = Query(False), 
    auth_payload: dict = Depends(get_current_user)
):
    client_id = get_computed_client_id(auth_payload)
    can_view_all_orders = is_read_all_user(auth_payload)
    if view_all and not can_view_all_orders:
        raise HTTPException(status_code=403, detail="Se requiere el rol trust-read-all para ver todas las órdenes")
    effective_admin = str(view_all).lower()
    
    target_url = f"{NEWS_HANDLER_URL}/news?client_id={client_id}&admin={effective_admin}"
    return await proxy_request(request, target_url)

@router.get("/ipfs/{cid}", tags=["IPFS"])
async def proxy_get_ipfs(cid: str, request: Request):
    return await proxy_request(request, f"{IPFS_API_URL}/ipfs/{cid}")

@router.get("/blockchain/tx/{hash}", tags=["Blockchain"])
async def proxy_get_tx(hash: str, request: Request):
    require_blockchain_enabled()
    return await proxy_request(request, f"{NEWS_CHAIN_URL}/tx/{hash}")

@router.get("/blockchain/block/{block_id}", tags=["Blockchain"])
async def proxy_get_block(block_id: int, request: Request):
    """
    Obtiene información detallada de un bloque específico y sus transacciones.
    """
    require_blockchain_enabled()
    # Cambia NEWS_CHAIN_URL por la URL de tu microservicio de blockchain
    return await proxy_request(request, f"{NEWS_CHAIN_URL}/block/{block_id}")

@router.get("/blockchain/post/{post_id}", tags=["Blockchain"])
async def proxy_get_blockchain_post(post_id: int, request: Request):
    """
    Recupera la información completa de un Post directamente desde el Smart Contract,
    incluyendo su CID de IPFS, aserciones y todas las validaciones asociadas.
    """
    require_blockchain_enabled()
    # Se redirige al microservicio que maneja la lógica de web3 (news-chain)
    return await proxy_request(request, f"{NEWS_CHAIN_URL}/blockchain/post/{post_id}")


# ============================================================
# Validators cache endpoints
# ============================================================
@router.get("/validators/cache", tags=["Validators"])
async def proxy_list_validators_cache(
    request: Request,
    recover_ipfs: bool = Query(False),
    auth_payload: dict = Depends(get_current_user)
):
    """
    Enruta la petición para listar validadores cacheados, protegida por JWT.
    """
    target_url = f"{NEWS_HANDLER_URL}/validators/cache?recover_ipfs={str(recover_ipfs).lower()}"
    return await proxy_request(request, target_url)

@router.get("/validators/cache/{validator_hash}", tags=["Validators"])
async def proxy_get_validator_cache(
    validator_hash: str,
    request: Request,
    auth_payload: dict = Depends(get_current_user)
):
    """
    Enruta la petición para recuperar el detalle de configuración de un validador cacheado.
    """
    target_url = f"{NEWS_HANDLER_URL}/validators/cache/{validator_hash}"
    return await proxy_request(request, target_url)

@router.get("/validators/cache/{validator_hash}/validations", tags=["Validators"])
async def proxy_get_validator_cache_validations(
    validator_hash: str,
    request: Request,
    include_validations: bool = Query(False),
    include_order_link: bool = Query(False),
    provider: str = Query(None),
    model: str = Query(None),
    auth_payload: dict = Depends(get_current_user)
):
    """
    Enruta la petición para recuperar las validaciones asociadas a un validador cacheado.
    """
    # This endpoint is owner-scoped, including for trust-admin. Never forward
    # a client-supplied identity or use a realm role as global data access.
    if not isinstance(auth_payload.get("sub"), str) or not auth_payload["sub"].strip():
        raise HTTPException(status_code=401, detail="Identidad autenticada ausente")
    query_params = {
        "client_id": get_computed_client_id(auth_payload),
        "include_validations": str(include_validations).lower(),
        "include_order_link": str(include_order_link).lower(),
    }
    if provider:
        query_params["provider"] = provider
    if model:
        query_params["model"] = model

    target_url = f"{NEWS_HANDLER_URL}/validators/cache/{quote(validator_hash, safe='')}/validations?{urlencode(query_params)}"
    return await proxy_request(request, target_url)

@router.get("/orders/{order_id}", tags=["Orders"])
async def proxy_get_order(order_id: str, request: Request, auth_payload: dict = Depends(get_current_user)):
    client_id = get_computed_client_id(auth_payload)
    admin = str(is_read_all_user(auth_payload)).lower()
    
    target_url = f"{NEWS_HANDLER_URL}/orders/{order_id}?client_id={client_id}&admin={admin}"
    if request.query_params.get("include_evaluation") == "true":
        target_url += "&include_evaluation=true"
    return await proxy_request(request, target_url)

@router.get("/orders/checkOrderConsistency/{order_id}", tags=["Orders"])
async def proxy_check_order_consistency(
    order_id: str, 
    request: Request, 
    auth_payload: dict = Depends(get_current_user)
):
    """
    Enruta la petición para comprobar la consistencia de una orden (Order -> IPFS -> Blockchain).
    """
    require_blockchain_enabled()
    client_id = get_computed_client_id(auth_payload)
    admin = str(is_read_all_user(auth_payload)).lower()
    
    # Si la función vive en news-chain, cambia NEWS_HANDLER_URL por NEWS_CHAIN_URL
    target_url = f"{NEWS_HANDLER_URL}/checkOrderConsistency/{order_id}?client_id={client_id}&admin={admin}"
    return await proxy_request(request, target_url)

@router.get("/orders/{order_id}/events", tags=["Orders"])
async def proxy_get_news_events(order_id: str, request: Request, auth_payload: dict = Depends(get_current_user)):
    client_id = get_computed_client_id(auth_payload)
    admin = str(is_read_all_user(auth_payload)).lower()
    
    target_url = f"{NEWS_HANDLER_URL}/news/{order_id}/events?client_id={client_id}&admin={admin}"
    return await proxy_request(request, target_url)

app.include_router(router)
app.include_router(admin_llm_router)
app.include_router(admin_clients_router)

if __name__ == "__main__":
    import uvicorn
    # La configuración común ya está instalada. Evita que Uvicorn vuelva a
    # sustituirla por sus formatters de texto en el arranque programático.
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8500")),
        log_config=None,
    )
