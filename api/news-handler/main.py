from common.models.evaluation import evaluation_policy
from common.utils.evaluation_context import authorize_evaluation, may_read_evaluation
from common.utils.evaluation_projection import project_evaluation, project_message, public_evaluation, hydrate_evaluation
# fake_news_orchestrator_typed.py
import os
import uuid
import json
import asyncio
import logging
import hashlib
import re
import httpx
from common.utils.public_fetch import FetchError as PublicFetchError, FetchPolicy, fetch_sync as public_fetch_sync
import time # Añadir import de time
import lxml.html

from bs4 import BeautifulSoup
from typing import Any, Dict, List, Optional, Tuple
from common.utils.hash_utils import hash_text_to_multihash,hash_text_to_hash
from fastapi import FastAPI, HTTPException, Query,APIRouter, Request
from pydantic import ValidationError
from common.utils.kafka_delivery import supervise_consumer, ProcessingKafkaConsumer as AIOKafkaConsumer
from common.utils.kafka_delivery import BoundedKafkaProducer as AIOKafkaProducer, consumer_size_kwargs, consume_at_least_once
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from bson import ObjectId
from datetime import datetime, timedelta, timezone
from common.models.veredicto import Validacion
from common.models.async_models import (
    GenerateAssertionsRequest,
    AssertionsGeneratedResponse,
    AssertionsNotGeneratedResponse,
    UploadIpfsRequest,
    IpfsUploadedResponse,
    RegisterBlockchainRequest,
    BlockchainRegisteredResponse,
    RequestValidationRequest,
    ValidationCompletedResponse,
    Document as DocModel,
    Metadata as MetadataModel,
    Assertion,
    AssertionExtended,
    ValidatorAddress,
    ConsistencyCheckResult,
    Multihash,
    ExtractedTextResponse,
    ExtractTextRequest,
    PreGeneratedAssertion,
    PublishWithAssertionsRequest,
    PublishRequest,
    ValidatorConfigEvent,
    ValidatorConfig,
    ValidatorWithValidationsResponse,
    ValidationMode,
    ValidationExecutionStatus,
    LightValidationRequest,
    LightValidationResponse,
    ValidatorType,
    default_validator_type_weights,
)
from common.utils.kafka_contracts import (
    ACTION_TO_MODEL_RESPONSE,
    DEFAULT_KAFKA_BOOTSTRAP,
    DEFAULT_TOPIC_LIGHT_VALIDATION_REQUESTS,
    DEFAULT_TOPIC_REQUESTS_BLOCKCHAIN,
    DEFAULT_TOPIC_REQUESTS_GENERATE,
    DEFAULT_TOPIC_REQUESTS_IPFS,
    DEFAULT_TOPIC_REQUESTS_VALIDATE,
    DEFAULT_TOPIC_RESPONSES,
    kafka_security_kwargs as build_kafka_security_kwargs,
)
from common.models.order_models import EventRecord as EventModel
from common.utils.quotas_client import fetch_client_quotas as fetch_admin_client_quotas
from common.utils.ipfs_client import get_ipfs_text
from common.utils.scoring import (
    attach_assertion_assessments, calculate_order_assertion_results as calculate_order_assertion_results_common,
    validation_weight_snapshot, PHASE1_POLICY, PHASE1_CONFIG_ID, phase1_weights, phase1_weight_snapshot,
)
from common.utils.validator_registry import light_validators_for_category
from common.utils.mongo import build_mongo_uri_from_env
from common.utils.logging_utils import configure_single_line_json_logging
from common.security.engine import AuthenticatedCall, InternalSecurity, USER_TOKEN_HEADER, settings_from_env
from common.utils.quotas_client import integration_quota_operation, integration_quota_payload
from common.models.protocol_models import (
    AssertionsDocumentV2,
    EnrichedAssertion,
    SourceDocumentStorage,
    build_assertions_document_v2,
    build_assertion_validation_payload_v2,
)
from common.utils.order_lifecycle import AUTOMATIC_STATUS, PENDING_STATUS, completed_status, deadline_fields, expected_pairs, missing_pairs, mongo_utc_datetime

# =========================================================
# Cargar .env
# =========================================================
load_dotenv()

# =========================================================
# Config / Logging
# =========================================================
log_level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)
configure_single_line_json_logging(log_level)
logger = logging.getLogger("fake-news-orchestrator")

KAFKA_BROKER = os.getenv("KAFKA_BROKER", DEFAULT_KAFKA_BOOTSTRAP)
KAFKA_MAX_MESSAGE_BYTES = int(os.getenv("KAFKA_MAX_MESSAGE_BYTES", str(4 * 1024 * 1024)))
KAFKA_USERNAME = os.getenv("KAFKA_USERNAME", "app")
KAFKA_PASSWORD = os.getenv("KAFKA_PASSWORD", "")
KAFKA_SECURITY_PROTOCOL = os.getenv("KAFKA_SECURITY_PROTOCOL", "SSL")
KAFKA_MECHANISM = os.getenv("KAFKA_MECHANISM", "PLAIN")

TOPIC_REQUESTS_GENERATE = os.getenv("TOPIC_REQUESTS_GENERATE", DEFAULT_TOPIC_REQUESTS_GENERATE)
TOPIC_REQUESTS_IPFS = os.getenv("TOPIC_REQUESTS_IPFS", DEFAULT_TOPIC_REQUESTS_IPFS)
TOPIC_REQUESTS_BLOCKCHAIN = os.getenv("TOPIC_REQUESTS_BLOCKCHAIN", DEFAULT_TOPIC_REQUESTS_BLOCKCHAIN)
TOPIC_REQUESTS_VALIDATE = os.getenv("TOPIC_REQUESTS_VALIDATE", DEFAULT_TOPIC_REQUESTS_VALIDATE)
TOPIC_RESPONSES = os.getenv("TOPIC_RESPONSES", DEFAULT_TOPIC_RESPONSES)
TOPIC_LIGHT_VALIDATION_REQUESTS = os.getenv("TOPIC_LIGHT_VALIDATION_REQUESTS", DEFAULT_TOPIC_LIGHT_VALIDATION_REQUESTS)
TOPIC_LIGHT_VALIDATION_RESPONSES = os.getenv("TOPIC_LIGHT_VALIDATION_RESPONSES", DEFAULT_TOPIC_RESPONSES)
LIGHT_VALIDATOR_HEALTH_TIMEOUT_SECONDS = float(os.getenv("LIGHT_VALIDATOR_HEALTH_TIMEOUT_SECONDS", "2.0"))
BLOCKCHAIN_ENABLED = os.getenv("BLOCKCHAIN_ENABLED", "false").strip().lower() in {"1", "true", "on", "yes"}

MONGO_URI = build_mongo_uri_from_env()
MONGO_DBNAME = os.getenv("MONGO_DBNAME", "newsdb")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "news")
MONGO_EVENTS_COLLECTION = os.getenv("MONGO_EVENTS_COLLECTION", "events")
MONGO_VALIDATIONS_COLLECTION = os.getenv("MONGO_VALIDATIONS_COLLECTION", "validations")
MONGO_CONFIG_COLLECTION = os.getenv("MONGO_CONFIG_COLLECTION", "config")
MONGO_VALIDATOR_REGISTRY_COLLECTION = os.getenv("MONGO_VALIDATOR_REGISTRY_COLLECTION", "validator_registry")
VALIDATOR_TYPE_WEIGHTS_CONFIG_ID = "validator_type_weights"

MAX_WORKERS = int(os.getenv("MAX_WORKERS", "1"))

ADMIN_URL = os.getenv("ADMIN_URL", "http://admin:8000")

IPFS_FASTAPI_URL = os.getenv("IPFS_FASTAPI_URL", "http://ipfs-fastapi:8060")
NEWS_CHAIN_URL = os.getenv("NEWS_CHAIN_URL", "http://news-chain:8073")
GENERATE_ASSERTIONS_URL = os.getenv("GENERATE_ASSERTIONS_URL", "http://generate-asertions:8071")

IMPORT_URL_TIMEOUT_SECONDS = float(os.getenv("IMPORT_URL_TIMEOUT_SECONDS", "10"))
IMPORT_URL_RETRIES = int(os.getenv("IMPORT_URL_RETRIES", "2"))
IMPORT_URL_MAX_REDIRECTS = int(os.getenv("IMPORT_URL_MAX_REDIRECTS", "3"))
IMPORT_URL_MAX_BYTES = int(os.getenv("IMPORT_URL_MAX_BYTES", str(2 * 1024 * 1024)))
IMPORT_URL_USER_AGENT = os.getenv("IMPORT_URL_USER_AGENT", "Mozilla/5.0 (compatible; TrustNewsArticleExtractor/1.0)")
ORDER_VALIDATION_DEADLINE_HEADER = "X-Order-Validation-Deadline-Minutes"
ORDER_VALIDATION_SWEEP_SECONDS = 30


def validation_deadline_minutes(request: Request) -> int:
    raw = request.headers.get(ORDER_VALIDATION_DEADLINE_HEADER, "0")
    try:
        minutes = int(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid validation deadline") from exc
    if not 0 <= minutes <= 1440:
        raise HTTPException(status_code=400, detail="Invalid validation deadline")
    return minutes



# =========================================================
# App & globals
# =========================================================
S03_ENABLED = os.getenv("S03_ENABLED", "false").lower() == "true"
app = FastAPI(title="Fake News Orchestrator (Typed)", docs_url=None if S03_ENABLED else "/docs",
              redoc_url=None if S03_ENABLED else "/redoc", openapi_url=None if S03_ENABLED else "/openapi.json")
producer: Optional[AIOKafkaProducer] = None
consumer: Optional[AIOKafkaConsumer] = None
deadline_task: Optional[asyncio.Task] = None
mongo_client: Optional[AsyncIOMotorClient] = None
db = None
orders_collection = None
validators_cache = {}
validators_cache_lock = asyncio.Lock()
order_locks = {}
orders_collection = None
events_collection = None
validations_collection = None
config_collection = None
validator_registry_collection = None
validator_type_weights = default_validator_type_weights()


async def s03_owner_check(request: Request, call: AuthenticatedCall) -> bool:
    """Resolve membership and owner from Mongo rather than forwarded identity."""
    if call.actor_type == "integration":
        if not all((call.integration_id, call.org_id, call.quota_id)):
            return False
        if request.query_params.get("admin", "false").lower() == "true":
            return False
        requested_client = request.query_params.get("client_id")
        if requested_client and requested_client != call.quota_id:
            return False
        order_id = request.path_params.get("order_id")
        if order_id:
            order = await orders_collection.find_one({"order_id": order_id},
                                                     {"org_id": 1, "integration_id": 1})
            return bool(order and order.get("org_id") == call.org_id
                        and order.get("integration_id") == call.integration_id)
        if call.action == "orders:search":
            request.state.s03_org_ids = {call.org_id}
            request.state.s03_client_ids = {call.quota_id}
            request.state.s03_integration_id = call.integration_id
            return True
        if requested_client != call.quota_id:
            return False
        request.state.s03_org_id = call.org_id
        request.state.s03_integration_id = call.integration_id
        return True
    if db is None or not call.user_sub or not call.user_issuer:
        return False
    global_read_actions = {"orders:read", "orders:list", "events:read", "orders:consistency:read"}
    if request.query_params.get("admin", "false").lower() == "true" and call.action in global_read_actions and "trust-read-all" in call.user_roles:
        return True
    if request.query_params.get("admin", "false").lower() == "true":
        return False
    memberships = await db["s03_memberships"].find(
        {"issuer": call.user_issuer, "subject": call.user_sub, "active": True},
        {"org_id": 1, "legacy_client_ids": 1},
    ).to_list(length=100)
    org_ids = {row.get("org_id") for row in memberships if row.get("org_id")}
    client_ids = {value for row in memberships for value in row.get("legacy_client_ids", []) if isinstance(value, str)}
    if not org_ids:
        return False
    requested_client = request.query_params.get("client_id")
    if requested_client and requested_client not in client_ids:
        return False
    order_id = request.path_params.get("order_id")
    if order_id:
        order = await orders_collection.find_one({"order_id": order_id}, {"org_id": 1, "client_id": 1})
        if not order:
            return False
        return (order.get("org_id") in org_ids if order.get("org_id") else order.get("client_id") in client_ids)
    if call.action == "orders:search":
        request.state.s03_org_ids = org_ids
        request.state.s03_client_ids = client_ids
        return True
    if not requested_client or requested_client not in client_ids:
        return False
    request.state.s03_org_id = next((row["org_id"] for row in memberships if requested_client in row.get("legacy_client_ids", [])), None)
    return request.state.s03_org_id is not None


async def reserve_order_integration_quota(request: Request, client_id: str, body: dict):
    """Reserve once for an order and replay a completed operation."""
    integration = S03_ENABLED and request.state.s03_call.actor_type == "integration"
    key = request.headers.get("idempotency-key") or (None if integration else uuid.uuid4().hex)
    payload = integration_quota_payload(key,
                                        "news_generation", body, client_id, request.url.path)
    reservation = await integration_quota_operation(
        ADMIN_URL, client_id, "reserve", payload, request.headers.get(USER_TOKEN_HEADER, ""),
        integration=integration)
    if reservation.get("created"):
        return payload, None
    if reservation["state"] == "consumed":
        previous = await orders_collection.find_one(
            {"client_id": client_id, "idempotency_key": payload["operation_id"]},
            {"_id": 0, "order_id": 1, "status": 1, "validation_mode": 1,
             "validation_deadline_minutes": 1, "evaluation": 1})
        if previous:
            return payload, previous
    raise HTTPException(status_code=409, detail="Integration operation already in progress")


async def finish_order_quota(request: Request, client_id: str, payload: dict, step: str) -> None:
    integration = S03_ENABLED and request.state.s03_call.actor_type == "integration"
    await integration_quota_operation(ADMIN_URL, client_id, step, payload,
                                      request.headers.get(USER_TOKEN_HEADER, ""),
                                      integration=integration)



def assertion_dump_for_news(assertion: EnrichedAssertion) -> dict:
    item = assertion.model_dump(mode="json")
    item["idAssertion"] = str(assertion.assertion_id)
    item.pop("assertion_id", None)
    item.pop("assertion_index", None)
    return item


def assert_no_order_id_in_protocol_document(document: AssertionsDocumentV2) -> None:
    dumped = document.model_dump(mode="json", exclude_none=True)
    if "order_id" in json.dumps(dumped, ensure_ascii=False):
        raise ValueError("assertions-document-v2 for IPFS must not contain order_id")


def protocol_assertions_for_mongo(document: AssertionsDocumentV2) -> list:
    return [assertion_dump_for_news(a) for a in document.assertions]


def chain_assertions_for_contract(document: AssertionsDocumentV2) -> list:
    return [a.to_chain_assertion() for a in document.assertions]


# =========================================================
# Helpers DB & Kafka security
# =========================================================
def kafka_security_kwargs():
    return build_kafka_security_kwargs(
        KAFKA_SECURITY_PROTOCOL,
        KAFKA_MECHANISM,
        KAFKA_USERNAME,
        KAFKA_PASSWORD,
        logger,
    )

async def save_order_doc(order_doc: dict):
    global orders_collection
    configuration = await config_collection.find_one({"_id": PHASE1_CONFIG_ID})
    order_doc["consensus_snapshot"] = {
        "version": PHASE1_POLICY["version"],
        "weights": phase1_weights((configuration or {}).get("weights")),
        "config_updated_at": (configuration or {}).get("updated_at"),
    }
    await orders_collection.insert_one(order_doc)


def created_by_username(request: Request) -> Optional[str]:
    """Return the creator name from the independently verified S03 identity."""
    call = getattr(request.state, "s03_call", None)
    if call is None:
        return None
    if call.actor_type == "integration":
        return call.integration_id
    if call.actor_type == "human":
        return call.user_username
    return None

async def update_order(order_id: str, update: dict):
    global orders_collection
    mongo_update = {}

    if "$push" in update:
        mongo_update["$push"] = update.pop("$push")

    if "$unset" in update:
        mongo_update["$unset"] = update.pop("$unset")

    if "$set" in update:
        mongo_update["$set"] = update.pop("$set")
    elif update:
        mongo_update["$set"] = update

    # 🔍 DEBUG: Log update operation
    if "$set" in mongo_update and "post_id" in mongo_update["$set"]:
        post_id = mongo_update["$set"]["post_id"]
        logger.debug(f"🔄 Updating order {order_id} with post_id={post_id} (type={type(post_id).__name__})")
    
    result = await orders_collection.update_one({"order_id": order_id}, mongo_update)
    
    if result.matched_count == 0:
        logger.error(f"❌ Order {order_id} not found in MongoDB - update FAILED")
    elif result.modified_count > 0:
        logger.debug(f"✅ Order {order_id} updated successfully (modified_count={result.modified_count})")
    else:
        logger.debug(f"⚠️ Order {order_id} matched but not modified (modified_count=0)")

async def get_order_doc(order_id: str) -> Optional[dict]:
    doc = await orders_collection.find_one({"order_id": order_id})
    return doc

async def get_order_id_by_post_id(post_id: str) -> Optional[str]:
    query_post_id = int(post_id) if str(post_id).isdigit() else post_id
    doc = await orders_collection.find_one({"post_id": query_post_id})
    return doc["order_id"] if doc else None


async def load_validator_type_weights():
    global validator_type_weights
    defaults = default_validator_type_weights()
    try:
        document = await config_collection.find_one({"_id": VALIDATOR_TYPE_WEIGHTS_CONFIG_ID})
        configured = (document or {}).get("weights") or {}
        validator_type_weights = {
            name: float(configured.get(name, default_weight))
            for name, default_weight in defaults.items()
        }
        logger.info(f"Validator type weights loaded: {validator_type_weights}")
    except Exception as e:
        validator_type_weights = defaults
        logger.warning(f"Could not load validator type weights; using defaults: {e}")
    return validator_type_weights


async def fetch_validators_from_chain() -> list[dict]:
    """Fetch the current validator snapshot without mutating the local cache."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{NEWS_CHAIN_URL}/blockchain/validators",
            params={"recover_ipfs": True},
        )
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("validators"), list):
        raise ValueError("news-chain validators response must contain a validators list")
    return data["validators"]


async def load_validators_cache_from_registry() -> bool:
    """Restore validators without contacting blockchain services."""
    global validators_cache
    if validator_registry_collection is None:
        return False
    records = await validator_registry_collection.find({}).to_list(length=None)
    restored = {
        str(record["_id"]).lower(): record["data"]
        for record in records
        if isinstance(record.get("data"), dict) and record["data"].get("validator")
    }
    if not restored:
        return False
    async with validators_cache_lock:
        validators_cache = {**restored, **validators_cache}
    logger.info("Loaded %s validators from MongoDB registry", len(restored))
    return True


async def persist_validator_registry_entry(key: str, entry: dict) -> None:
    if validator_registry_collection is not None:
        await validator_registry_collection.replace_one(
            {"_id": key}, {"_id": key, "data": entry}, upsert=True
        )


def merge_refreshed_validator(previous: dict, refreshed: dict) -> dict:
    """Keep a newer event update when the chain snapshot has not caught up yet."""
    previous_updated_at = parse_iso_datetime(previous.get("updated_at"))
    refreshed_updated_at = parse_iso_datetime(refreshed.get("updated_at"))
    event_is_newer = previous.get("_cache_origin") == "validator-event" and (
        refreshed_updated_at is None
        or (previous_updated_at is not None and previous_updated_at >= refreshed_updated_at)
    )
    if event_is_newer:
        return {**refreshed, **previous}
    return {
        **previous,
        **refreshed,
        "metrics_reset_at": refreshed.get("metrics_reset_at") or previous.get("metrics_reset_at"),
    }


async def load_validators_cache_from_chain(*, only_if_empty: bool = False) -> bool:
    """Atomically install a non-empty news-chain snapshot, preserving the last valid cache."""
    global validators_cache
    if only_if_empty:
        async with validators_cache_lock:
            if validators_cache:
                return True

    try:
        validators = await fetch_validators_from_chain()
    except Exception as e:
        logger.warning(f"⚠️ Could not load validators cache from news-chain: {e}")
        return False

    if not validators:
        logger.warning("⚠️ News-chain returned no validators; preserving the last valid cache")
        return False

    async with validators_cache_lock:
        if only_if_empty and validators_cache:
            return True

        previous_cache = validators_cache if isinstance(validators_cache, dict) else {}
        refreshed_cache = {}
        for validator in validators:
            if not isinstance(validator, dict):
                continue
            validator_hash = str(validator.get("validator", "")).strip().lower()
            if not validator_hash:
                continue
            previous = previous_cache.get(validator_hash, {})
            config = validator.get("config") or {}
            validator_type = validator.get("validator_type") or config.get("type") or int(ValidatorType.LLM_MEMORY_VALIDATION)
            refreshed = {
                **validator,
                "validator": validator.get("validator") or validator_hash,
                "validator_type": validator_type,
                "reputation": float(validator.get("reputation", 1.0) or 1.0),
                "_cache_origin": "news-chain",
            }
            refreshed_cache[validator_hash] = merge_refreshed_validator(previous, refreshed)

        if not refreshed_cache:
            logger.warning("⚠️ News-chain returned no usable validators; preserving the last valid cache")
            return False

        for validator_hash, previous in previous_cache.items():
            if validator_hash not in refreshed_cache and previous.get("_cache_origin") == "validator-event":
                refreshed_cache[validator_hash] = previous

        validators_cache = refreshed_cache
        for key, entry in refreshed_cache.items():
            await persist_validator_registry_entry(key, entry)
        logger.info(f"✅ Validators cache loaded from news-chain: {len(validators_cache)} validators")
        return True


async def update_validator_cache_from_event(payload: dict):
    """Listen validator config events and keep the local cache coherent for BLOCKCHAIN and LIGHT flows."""
    global validators_cache
    validator = str(payload.get("validator", ""))
    if not validator:
        return

    if not validators_cache and BLOCKCHAIN_ENABLED:
        loaded = await load_validators_cache_from_chain(only_if_empty=True)
        if loaded:
            logger.info("✅ Validators cache initialized before applying validator config event")

    validator_key = validator.lower()
    async with validators_cache_lock:
        current_cache = validators_cache if isinstance(validators_cache, dict) else {}
        existing = current_cache.get(validator_key, {})
        incoming_categories = payload.get("categories")
        if incoming_categories is None:
            incoming_categories = existing.get("categories", [])

        config = payload.get("config") or existing.get("config") or {}
        validator_type = payload.get("validator_type") or existing.get("validator_type") or config.get("type") or int(ValidatorType.LLM_MEMORY_VALIDATION)
        updated_validator = {
            **existing,
            "validator": validator,
            "ipfs_hash": payload.get("ipfs_hash") or existing.get("ipfs_hash"),
            "config": config,
            "categories": incoming_categories or [],
            "validator_type": validator_type,
            "reputation": float(payload.get("reputation", existing.get("reputation", 1.0)) or 1.0),
            "updated_at": payload.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            "metrics_reset_at": payload.get("metrics_reset_at") or existing.get("metrics_reset_at"),
            "source": payload.get("source") or existing.get("source") or "validator-event",
            "_cache_origin": "validator-event",
        }
        await persist_validator_registry_entry(validator_key, updated_validator)
        validators_cache = {**current_cache, validator_key: updated_validator}
    logger.info(
        f"✅ Validators cache updated from event | validator={validator} "
        f"categories={updated_validator.get('categories', [])}"
    )


def get_cached_validator_config(validator: str) -> Optional[dict]:
    if not validator:
        return None
    return validators_cache.get(str(validator).lower())


def parse_iso_datetime(value) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def validator_stats_since(validator: dict) -> Optional[datetime]:
    return parse_iso_datetime((validator or {}).get("metrics_reset_at"))


def datetime_to_event_ms(value: Optional[datetime]) -> Optional[int]:
    if not value:
        return None
    return int(value.timestamp() * 1000)


async def find_validation_request_timestamp_ms(order_id: str, id_assertion: str, id_validator: str) -> Optional[int]:
    assertion_id = str(id_assertion or "")
    query = {
        "order_id": order_id,
        "action": {"$in": ["request_validation", "validation_requested", "light_validation_request"]},
        "$or": [
            {"payload.idValidator": {"$regex": f"^{re.escape(str(id_validator or ''))}$", "$options": "i"}},
            {"payload.validator_id": {"$regex": f"^{re.escape(str(id_validator or ''))}$", "$options": "i"}},
        ],
        "payload.idAssertion": assertion_id
    }
    event = await events_collection.find_one(query, {"timestamp": 1}, sort=[("timestamp", 1)])
    timestamp = (event or {}).get("timestamp")
    if isinstance(timestamp, (int, float)):
        return int(timestamp)
    if isinstance(timestamp, str):
        parsed = parse_iso_datetime(timestamp)
        return datetime_to_event_ms(parsed)
    return None


async def calculate_validation_response_time_seconds(order_id: str, id_assertion: str, id_validator: str, response_ms: int) -> Optional[float]:
    request_ms = await find_validation_request_timestamp_ms(order_id, id_assertion, id_validator)
    if request_ms is None:
        return None
    return max(0.0, round((response_ms - request_ms) / 1000.0, 3))


async def get_validator_stats(validator: str, since: Optional[datetime] = None, allowed_order_ids: Optional[List[str]] = None) -> dict:
    """Count requests/responses for the current validator configuration window."""
    validator_filter = {"$regex": f"^{re.escape(str(validator or ''))}$", "$options": "i"}
    since_ms = datetime_to_event_ms(since)

    request_query = {
        "action": {"$in": ["request_validation", "validation_requested", "light_validation_request"]},
        "$or": [
            {"payload.idValidator": validator_filter},
            {"payload.validator_id": validator_filter},
        ]
    }
    if since_ms is not None:
        request_query["timestamp"] = {"$gte": since_ms}
    if allowed_order_ids is not None:
        request_query["order_id"] = {"$in": allowed_order_ids}
    requests_sent = await events_collection.count_documents(request_query)

    validation_query = {"idValidator": validator_filter, "execution_status": ValidationExecutionStatus.COMPLETED.value}
    if allowed_order_ids is not None:
        validation_query["order_id"] = {"$in": allowed_order_ids}
    if since is not None:
        validation_query["created_at"] = {"$gte": since.isoformat()}
    successful_responses = await validations_collection.count_documents(validation_query)

    avg_response_time_seconds = None
    pipeline = [
        {"$match": {**validation_query, "response_time_seconds": {"$type": "number"}}},
        {"$group": {"_id": None, "avg": {"$avg": "$response_time_seconds"}}}
    ]
    async for row in validations_collection.aggregate(pipeline):
        avg_response_time_seconds = round(float(row.get("avg", 0)), 3)

    return {
        "requests_sent": requests_sent,
        "successful_responses": successful_responses,
        "avg_response_time_seconds": avg_response_time_seconds
    }


async def enrich_validator_for_ui(validator: dict, allowed_order_ids: Optional[List[str]] = None) -> dict:
    enriched = dict(validator)
    validator_hash = enriched.get("validator", "")
    enriched["stats"] = await get_validator_stats(validator_hash, validator_stats_since(enriched), allowed_order_ids)
    enriched.setdefault("categories", [])
    return enriched


def validator_summary_for_ui(validator: dict) -> dict:
    summary = dict(validator)
    config = summary.get("config") or {}
    summary.setdefault("categories", [])
    summary["validator_type"] = summary.get("validator_type") or config.get("type") or int(ValidatorType.LLM_MEMORY_VALIDATION)
    summary["reputation"] = float(summary.get("reputation", 1.0) or 1.0)
    summary.pop("stats", None)
    summary.pop("_cache_origin", None)
    return summary


def attach_validator_config_snapshots(order: dict) -> dict:
    validations = order.get("validations") or {}
    if not isinstance(validations, dict):
        return order

    for validators_by_assertion in validations.values():
        if not isinstance(validators_by_assertion, dict):
            continue
        for validator_hash, validation in validators_by_assertion.items():
            if not isinstance(validation, dict):
                continue
            if "effective_weight" not in validation:
                validation["legacy_dynamic_weight"] = True
            if not validation.get("validator_config"):
                validator_config = get_cached_validator_config(validator_hash)
                if validator_config:
                    validation["validator_config"] = validator_summary_for_ui(validator_config)
    return order


def normalize_validation_mode(value) -> ValidationMode:
    if isinstance(value, ValidationMode):
        return value
    return ValidationMode(str(value or ValidationMode.BLOCKCHAIN.value).upper())


def require_available_validation_mode(value) -> ValidationMode:
    mode = normalize_validation_mode(value)
    if mode == ValidationMode.BLOCKCHAIN and not BLOCKCHAIN_ENABLED:
        raise HTTPException(status_code=503, detail="BLOCKCHAIN_UNAVAILABLE: blockchain disabled")
    return mode


def get_light_validators_for_category(category_id: int) -> List[dict]:
    return light_validators_for_category(validators_cache.values(), category_id)

def assignment_consensus_weights(order: dict, assignments: list) -> dict:
    snapshot = order.get("consensus_snapshot")
    if not snapshot:
        return {}
    return {
        str(validator): phase1_weight_snapshot(get_cached_validator_config(validator), snapshot["weights"])
        for assignment in assignments
        for validator in assignment.get("validatorAddresses", [])
    }


def order_validation_weight(order: dict, validator_id: str, config: dict | None, payload: dict | None = None) -> dict:
    snapshot = order.get("consensus_snapshot")
    if snapshot:
        frozen = (order.get("consensus_validator_weights") or {}).get(str(validator_id))
        base = frozen or phase1_weight_snapshot(config, snapshot["weights"])
        evidence = (payload or {}).get("evidence_search_response") or {}
        fallback = evidence.get("fallback") or {}
        effective = evidence.get("effective_evidence_search_strategy")
        allowed = base.get("fallback_behaviour", "DISABLED")
        if (base.get("evidence_search_strategy") == "LOCAL"
                and fallback.get("applied") is True
                and fallback.get("reason") in {"NO_ELIGIBLE_LOCAL_SOURCES", "NO_CITABLE_EVIDENCE"}
                and effective == allowed and effective in {"EXT_ONLY_OFFICIAL", "EXT_OFFICIAL_FIRST"}):
            adjusted = phase1_weight_snapshot({"validator_type": 3, "evidence_search_strategy": effective}, snapshot["weights"])
            return {**base, "validator_type_weight": adjusted["validator_type_weight"],
                    "effective_weight": adjusted["effective_weight"], "preselected_domains": False,
                    "effective_evidence_search_strategy": effective, "fallback_weight_applied": True}
        return base
    return validation_weight_snapshot(config, validator_type_weights)


def calculate_order_assertion_results(order: dict) -> dict:
    return calculate_order_assertion_results_common(
        order,
        get_cached_validator_config,
        validator_type_weights,
    )



def persisted_consensus_results(order: dict) -> dict:
    results = calculate_order_assertion_results(order)
    for result in results.values():
        for detail in result["details"]:
            for key in ("description", "sources", "sources_declared", "evidence_used", "evidence_validation"):
                detail.pop(key, None)
    return results


def attach_consensus_detail_evidence(order: dict):
    for assertion_id, result in (order.get("assertion_results") or {}).items():
        for detail in result.get("details", []):
            validation = (order.get("validations") or {}).get(assertion_id, {}).get(detail["validator"], {})
            payload = validation.get("payload") or {}
            detail["description"] = validation.get("text", "")
            for key in ("sources", "sources_declared", "evidence_used"):
                detail[key] = validation.get(key) or payload.get(key) or []
            detail["evidence_validation"] = validation.get("evidence_validation") or payload.get("evidence_validation")


def validator_healthcheck_url(validator: dict) -> Optional[str]:
    config = validator.get("config") or {}
    explicit_health_url = (
        validator.get("healthcheck_url")
        or validator.get("health_url")
        or config.get("healthcheck_url")
        or config.get("health_url")
    )
    if explicit_health_url:
        return str(explicit_health_url)

    service_url = (
        validator.get("service_url")
        or validator.get("validator_service_url")
        or config.get("service_url")
        or config.get("validator_service_url")
    )
    if not service_url:
        return None
    return f"{str(service_url).rstrip('/')}/health"


async def light_validator_is_healthy(validator: dict, health_cache: Dict[str, bool]) -> bool:
    validator_id = str(validator.get("validator") or "")
    cache_key = validator_id.lower()
    if cache_key in health_cache:
        return health_cache[cache_key]

    health_url = validator_healthcheck_url(validator)
    if not health_url:
        logger.warning(f"[LIGHT] Validator has no service_url/healthcheck_url; skipping validator={validator_id}")
        health_cache[cache_key] = False
        return False

    try:
        async with httpx.AsyncClient(timeout=LIGHT_VALIDATOR_HEALTH_TIMEOUT_SECONDS) as client:
            resp = await client.get(health_url)
        is_healthy = 200 <= resp.status_code < 300
    except Exception as e:
        logger.warning(f"[LIGHT] Validator healthcheck failed; skipping validator={validator_id} url={health_url} error={e}")
        health_cache[cache_key] = False
        return False

    if not is_healthy:
        logger.warning(
            f"[LIGHT] Validator healthcheck not OK; skipping validator={validator_id} "
            f"url={health_url} status={resp.status_code}"
        )
    health_cache[cache_key] = is_healthy
    return is_healthy


async def dispatch_light_validation_requests(order_id: str, text: str, assertions_document: AssertionsDocumentV2, client_id: Optional[str] = None):
    order = await get_order_doc(order_id)
    if not order or order.get("status") not in {"DOCUMENT_CREATED", PENDING_STATUS}:
        return 0
    if order.get("validation_dispatch_completed"):
        return order.get("validators_pending", 0)
    existing = order.get("status") == PENDING_STATUS
    validators_info = []
    validation_requests = {}
    no_validator_assertions = []
    total_pending = 0
    validator_health_cache: Dict[str, bool] = {}
    requests_to_send = []
    assignments = {str(item["idAssertion"]): item for item in order.get("validators", [])}

    for index, assertion in enumerate(assertions_document.assertions):
        assertion_id = str(assertion.assertion_id)
        category_id = assertion.categoryId
        assertion_text = assertion.text
        if existing:
            assignment = assignments.get(assertion_id, {})
            validator_ids = assignment.get("validatorAddresses", [])
        else:
            candidate_validators = get_light_validators_for_category(category_id)
            validators = [validator for validator in candidate_validators
                          if await light_validator_is_healthy(validator, validator_health_cache)]
            validator_ids = [str(v.get("validator")) for v in validators]
            validators_info.append({
                "idAssertion": assertion_id, "validatorAddresses": validator_ids,
                "text": assertion_text, "categoryId": category_id,
                "topic_code": assertion.topic_code.value, "evidence_kind": assertion.evidence_kind.value,
                "reputation": {str(v.get("validator")): float(v.get("reputation", 1.0) or 1.0) for v in validators},
            })
        validation_requests[assertion_id] = validator_ids

        if not validator_ids:
            no_validator_assertions.append(assertion_id)
            logger.warning(f"[LIGHT] No active validators for category | order_id={order_id} assertion={assertion_id} category={category_id}")
            continue

        for validator_id in validator_ids:
            if existing and (assertion_id, validator_id) not in missing_pairs(order):
                continue
            correlation_id = f"{order_id}:{assertion_id}:{validator_id}"
            payload_v2 = build_assertion_validation_payload_v2(
                mode=ValidationMode.LIGHT,
                assertion=assertion,
                storage=SourceDocumentStorage.INLINE,
                post_id=None,
                cid=None,
                order_id=order_id,
                evaluation=evaluation_policy((await get_order_doc(order_id) or {}).get("evaluation")),
                origin_url=assertions_document.post.source_url,
                origin_domain=assertions_document.post.source_domain,
            )
            msg = LightValidationRequest(
                evaluation=payload_v2.correlation.evaluation,
                order_id=order_id,
                payload={
                    "order_id": order_id,
                    "postId": None,
                    "validation_mode": ValidationMode.LIGHT,
                    "assertion_index": assertion.assertion_index,
                    "idAssertion": assertion_id,
                    "assertion_text": assertion_text,
                    "categoryId": category_id,
                    "validator_id": validator_id,
                    "original_text": text,
                    "client_id": client_id,
                    "correlation_id": correlation_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "assertion_validation_payload": payload_v2,
                }
            )
            requests_to_send.append(msg)
            total_pending += 1

    if not existing:
        status = "VALIDATION_PENDING" if total_pending else "NO_VALIDATORS_AVAILABLE"
        order = await get_order_doc(order_id)
        minutes = int((order or {}).get("validation_deadline_minutes") or 0)
        timing = deadline_fields(minutes) if total_pending else {}
        await update_order(order_id, {
            "$set": {
                "validators": validators_info,
                **({
                    "consensus_validator_weights": assignment_consensus_weights(order, validators_info),
                    "assertion_results": persisted_consensus_results({
                        **order, "validators": validators_info, "status": status,
                    }),
                } if order and order.get("consensus_snapshot") else {}),
                "validation_requests": validation_requests,
                "validators_pending": total_pending,
                "assertions_without_validator": no_validator_assertions,
                "status": status,
                "validation_revision": 0,
                **timing,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
        })
    for msg in requests_to_send:
        await producer.send_and_wait(TOPIC_LIGHT_VALIDATION_REQUESTS, msg.model_dump_json().encode("utf-8"))
        await log_event(order_id, msg.action, TOPIC_LIGHT_VALIDATION_REQUESTS, msg.payload.model_dump(mode="json"))
        logger.info("[news-handler] mode=LIGHT publishing assertion-validation-payload-v2 assertion_id=%s", msg.payload.idAssertion)
    await orders_collection.update_one({"order_id": order_id, "status": PENDING_STATUS},
                                       {"$set": {"validation_dispatch_completed": True}})
    return total_pending


async def start_light_flow(order_id: str, text: str, assertions_document: AssertionsDocumentV2, client_id: Optional[str] = None):
    logger.info(f"[LIGHT] Starting lightweight validation flow | order_id={order_id}")
    logger.info(f"[LIGHT] Skipping IPFS and blockchain publication | order_id={order_id}")
    assertions_list = protocol_assertions_for_mongo(assertions_document)
    document = assertions_document.model_dump(mode="json")
    transition = await orders_collection.update_one({"order_id": order_id, "status": {"$in": ["CREATED", "ASSERTIONS_REQUESTED"]}}, {
        "$set": {
            "validation_mode": ValidationMode.LIGHT.value,
            "assertions": assertions_list,
            "document": document,
            "cid": None,
            "tx_hash": None,
            "hash_text": hash_text_to_multihash(text).digest,
            "status": "DOCUMENT_CREATED",
            "validations": {},
            "validation_requests": {},
            "validators": [],
            "validators_pending": 0,
            "updated_at": datetime.now(timezone.utc).isoformat()
        },
        "$unset": {"assertions_document_cid": ""}
    })
    if not transition.modified_count:
        order = await get_order_doc(order_id)
        if not order or order.get("status") not in {"DOCUMENT_CREATED", PENDING_STATUS}:
            return
        assertions_document = AssertionsDocumentV2(**order["document"])
    logger.info(f"[LIGHT] Generated assertions-document-v2 | order_id={order_id} count={len(assertions_list)}")
    await dispatch_light_validation_requests(order_id, text, assertions_document, client_id)

# ===========================
# Helpers para hashes
# ===========================
def ipfs_get_text(cid: str) -> str:
    return get_ipfs_text(IPFS_FASTAPI_URL, cid)

async def get_order_lock(order_id: str):
    if order_id not in order_locks:
        order_locks[order_id] = asyncio.Lock()
    return order_locks[order_id]


async def persist_validation_result(order_id: str, assertion_id: str, validator_id: str, entry: dict) -> str | None:
    """Atomically accept one response while the order is open; return its resulting status."""
    for _ in range(8):
        order = await get_order_doc(order_id)
        if not order or order.get("status") != PENDING_STATUS:
            return None
        deadline = order.get("validation_deadline_at")
        if isinstance(deadline, datetime) and mongo_utc_datetime(deadline) <= datetime.now(timezone.utc):
            return None
        validations = order.get("validations") or {}
        if validator_id in validations.get(assertion_id, {}):
            return None
        if (assertion_id, validator_id) not in missing_pairs(order, validations):
            return None
        validations.setdefault(assertion_id, {})[validator_id] = entry
        remaining = missing_pairs(order, validations)
        status = PENDING_STATUS if remaining else completed_status(validations, order.get("generation_execution_metrics"))
        now = datetime.now(timezone.utc).isoformat()
        update = {
            "validations": validations,
            "validators_pending": len(remaining),
            "validation_revision": int(order.get("validation_revision") or 0) + 1,
            "updated_at": now,
            "status": status,
        }
        if not remaining:
            update.update(closed_at=now, closure_reason="ALL_VALIDATIONS_REPORTED", unanswered_validations_count=0)
        if order.get("consensus_snapshot"):
            update["assertion_results"] = persisted_consensus_results({**order, **update})
        condition = {"order_id": order_id, "status": PENDING_STATUS, "validation_revision": order.get("validation_revision")}
        if isinstance(deadline, datetime):
            condition["validation_deadline_at"] = {"$gt": datetime.now(timezone.utc)}
        result = await orders_collection.update_one(condition, {"$set": update})
        if result.modified_count:
            return status
    raise RuntimeError("Concurrent validation updates did not converge")


async def expire_validation_order(order_id: str, now: datetime | None = None) -> bool:
    """Close an expired order from the same persisted snapshot used by response writes."""
    now = now or datetime.now(timezone.utc)
    for _ in range(8):
        order = await get_order_doc(order_id)
        if not order or order.get("status") != PENDING_STATUS:
            return False
        deadline = order.get("validation_deadline_at")
        if not isinstance(deadline, datetime) or mongo_utc_datetime(deadline) > now:
            return False
        missing = sorted(missing_pairs(order))
        automatic = bool(missing)
        status = AUTOMATIC_STATUS if automatic else completed_status(order.get("validations") or {}, order.get("generation_execution_metrics"))
        closed_at = now.isoformat()
        result = await orders_collection.update_one(
            {"order_id": order_id, "status": PENDING_STATUS, "validation_revision": order.get("validation_revision"), "validation_deadline_at": {"$lte": now}},
            {"$set": {
                "status": status,
                "validators_pending": 0,
                "validation_revision": int(order.get("validation_revision") or 0) + 1,
                "closed_at": closed_at,
                "updated_at": closed_at,
                "closure_reason": "VALIDATION_DEADLINE_EXCEEDED" if automatic else "ALL_VALIDATIONS_REPORTED",
                "unanswered_validations_count": len(missing),
                "unanswered_validations": [{"idAssertion": aid, "validator_id": vid} for aid, vid in missing],
                **({"closure_event_recorded": False} if automatic else {}),
                **({"assertion_results": persisted_consensus_results({**order, "status": status})}
                   if order.get("consensus_snapshot") else {}),
            }},
        )
        if result.modified_count:
            logger.info("[%s] Validation deadline closed order status=%s unanswered=%s", order_id, status, len(missing))
            return True
    raise RuntimeError("Concurrent deadline updates did not converge")


async def record_automatic_closure_event(order: dict) -> None:
    order_id = order["order_id"]
    event_key = f"{order_id}:validation_deadline_exceeded"
    await events_collection.update_one(
        {"event_key": event_key},
        {"$setOnInsert": {
            "event_key": event_key,
            "order_id": order_id,
            "action": "validation_deadline_exceeded",
            "topic": "order_lifecycle",
            "timestamp": order["closed_at"],
            "payload": {
                "status": AUTOMATIC_STATUS,
                "deadline_at": mongo_utc_datetime(order["validation_deadline_at"]).isoformat(),
                "received_validations_count": len(expected_pairs(order)) - order["unanswered_validations_count"],
                "unanswered_validations_count": order["unanswered_validations_count"],
                "unanswered_validations": order["unanswered_validations"],
            },
        }},
        upsert=True,
    )
    await orders_collection.update_one(
        {"order_id": order_id, "status": AUTOMATIC_STATUS},
        {"$set": {"closure_event_recorded": True}},
    )


async def record_late_validation(order_id: str, assertion_id: str, validator_id: str) -> None:
    """Record one audit event per unanswered response after its order deadline."""
    order = await get_order_doc(order_id)
    if not order:
        return
    deadline = order.get("validation_deadline_at")
    if not isinstance(deadline, datetime) or mongo_utc_datetime(deadline) > datetime.now(timezone.utc):
        return
    if validator_id in (order.get("validations") or {}).get(assertion_id, {}):
        return
    event_key = f"{order_id}:late_validation:{assertion_id}:{validator_id}"
    await events_collection.update_one(
        {"event_key": event_key},
        {"$setOnInsert": {
            "event_key": event_key,
            "order_id": order_id,
            "action": "validation_response_late",
            "topic": "order_lifecycle",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": {"idAssertion": assertion_id, "validator_id": validator_id,
                        "status": order.get("status"), "deadline_at": mongo_utc_datetime(deadline).isoformat()},
        }},
        upsert=True,
    )


async def reconcile_validation_deadlines() -> None:
    """Restart-safe, bounded sweep of deadlines and pending audit events."""
    while True:
        try:
            now = datetime.now(timezone.utc)
            cursor = orders_collection.find(
                {"status": PENDING_STATUS, "validation_deadline_at": {"$lte": now}},
                {"order_id": 1},
            ).sort("validation_deadline_at", 1).limit(100)
            async for order in cursor:
                await expire_validation_order(order["order_id"], now)
            audit_cursor = orders_collection.find(
                {"status": AUTOMATIC_STATUS, "closure_event_recorded": False},
            ).limit(100)
            async for order in audit_cursor:
                await record_automatic_closure_event(order)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Validation deadline reconciliation failed")
        await asyncio.sleep(ORDER_VALIDATION_SWEEP_SECONDS)

# =========================================================
# 🟢 Helpers para logging de eventos y validaciones
# =========================================================
async def log_event(order_id: str, action: str, topic: str, payload: dict):
    global db
    if not order_id:
        logger.warning(f"Evento con order_id vacío ignorado: action={action}, topic={topic}")
        return

    policy = evaluation_policy((await get_order_doc(order_id) or {}).get("evaluation"))
    payload = project_evaluation(payload, policy, order_id=order_id, stage=action)
    events_col = events_collection
    
    event_doc = {
        "order_id": order_id,
        "action": action,
        "topic": topic,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }
    await events_col.insert_one(event_doc)
    logger.info(f"[{order_id}] 🟢 Evento '{action}' registrado en MongoDB ({topic}).")

async def log_validation(order_id: str, post_id: str, id_assertion: str, id_validator: str, approval: Optional[Validacion], tx_hash: str, payload: dict, execution_status: ValidationExecutionStatus, response_time_seconds: Optional[float] = None):
    global db
    if not order_id:
        logger.warning(f"Intento de log_validation sin order_id, ignorado.")
        return

    policy = evaluation_policy((await get_order_doc(order_id) or {}).get("evaluation"))
    payload = project_evaluation(payload, policy, order_id=order_id, validation_id=f"{id_assertion}:{id_validator}")
    validations_col = validations_collection
    recorded_at = datetime.now(timezone.utc).isoformat()
    val_doc = {
        "order_id": order_id,
        "postId": post_id,
        "idAssertion": id_assertion,
        "idValidator": id_validator,
        "approval": approval,
        "execution_status": execution_status.value,
        "error": payload.get("error"),
        "error_details": payload.get("error_details"),
        "tx_hash": tx_hash,
        "payload": payload,
        "timestamp": recorded_at,
        "created_at": recorded_at,
        "response_time_seconds": response_time_seconds
    }
    for field in (
        "validator_type",
        "validator_type_weight",
        "evidence_search_strategy",
        "preselected_domains",
        "reputation_at_validation",
        "effective_weight",
        "weights_policy_version",
        "legacy_dynamic_weight",
    ):
        if field in payload:
            val_doc[field] = payload[field]
    await validations_col.update_one(
        {"order_id": order_id, "idAssertion": id_assertion, "idValidator": id_validator},
        {"$setOnInsert": val_doc}, upsert=True,
    )
    logger.info(f"[{order_id}] 🟢 Validación registrada en MongoDB (Assertion={id_assertion}, Validator={id_validator}).")

# =========================================================
# Función auxiliar para consultar cuotas
# =========================================================
async def reconcile_validation_log(order_id, assertion_id, validator_id):
    order = await get_order_doc(order_id)
    if not order:
        return
    entry = (order.get("validations") or {}).get(assertion_id, {}).get(validator_id)
    if entry is None:
        await record_late_validation(order_id, assertion_id, validator_id)
        return
    status = ValidationExecutionStatus(entry.get("execution_status", "COMPLETED"))
    await log_validation(order_id, str(order.get("post_id") or order_id), assertion_id, validator_id,
                         entry.get("approval"), entry.get("tx_hash"), entry, status,
                         entry.get("response_time_seconds"))


async def fetch_client_quotas(client_id: str, *, order_id: str | None = None, user_token: str | None = None) -> dict:
    return await fetch_admin_client_quotas(ADMIN_URL, client_id, order_id=order_id, user_token=user_token)


# ===========================
# manejo blockchain
# ===========================
async def dispatch_blockchain_validation_requests(order_id):
    order = await get_order_doc(order_id)
    if not order or order.get("status") != PENDING_STATUS or order.get("validation_dispatch_completed"):
        return
    policy = evaluation_policy(order.get("evaluation"))
    document = AssertionsDocumentV2(**order["document"])
    assertions = {str(item.assertion_id): item for item in document.assertions}
    for assignment in order.get("validators", []):
        assertion = assertions[str(assignment["idAssertion"])]
        for validator_id in assignment["validatorAddresses"]:
            if (str(assertion.assertion_id), validator_id) not in missing_pairs(order):
                continue
            payload_v2 = build_assertion_validation_payload_v2(
                mode=ValidationMode.BLOCKCHAIN, assertion=assertion, storage=SourceDocumentStorage.IPFS,
                order_id=order_id, post_id=order["post_id"], cid=order.get("cid"), evaluation=policy,
                origin_url=document.post.source_url, origin_domain=document.post.source_domain)
            message = RequestValidationRequest(evaluation=policy, order_id=order_id, payload={
                "postId": str(order["post_id"]), "idValidator": validator_id,
                "idAssertion": str(assertion.assertion_id), "text": assertion.text,
                "assertion_validation_payload": payload_v2})
            await producer.send_and_wait(TOPIC_REQUESTS_VALIDATE, message.model_dump_json().encode())
            await log_event(order_id, message.action, TOPIC_REQUESTS_VALIDATE, message.payload.model_dump(mode="json"))

    await orders_collection.update_one({"order_id": order_id, "status": PENDING_STATUS},
                                       {"$set": {"validation_dispatch_completed": True}})


async def handle_blockchain_request(order_id: str, cid: str):
    global producer

    req = RegisterBlockchainRequest(
        evaluation=evaluation_policy((await get_order_doc(order_id) or {}).get("evaluation")),
        action="register_blockchain",
        order_id=order_id,
        payload={
            "schema_version": "register-blockchain-v2",
            "cid": cid,
            "publisher": "news-handler",
        },
    )
    await producer.send_and_wait(
        TOPIC_REQUESTS_BLOCKCHAIN,
        req.model_dump_json().encode("utf-8"),
    )
    logger.info(f"[{order_id}] Mensaje enviado al topic {TOPIC_REQUESTS_BLOCKCHAIN}")
    await log_event(order_id, req.action, TOPIC_REQUESTS_BLOCKCHAIN, req.payload.model_dump(mode="json"))
    return req


# =========================================================
# Procesador genérico de mensajes Kafka (reutilizable)
# =========================================================

async def process_kafka_message(data: dict):
    """
    data: dict ya decodificado del JSON del mensaje Kafka.
    Maneja: assertions_generated, ipfs_uploaded, blockchain_registered, validation_completed.
    """
    try:
        action = data.get("action")
        order_id = data.get("order_id")
        if not action :
            logger.warning("⚠️ Mensaje Kafka sin 'action' ")
            return
        if action == "new_validator_config":
            payload = data.get("payload", {}) if isinstance(data.get("payload"), dict) else {}
            try:
                parsed_event = ValidatorConfigEvent(**data)
                payload = parsed_event.payload.model_dump()
            except ValidationError as e:
                logger.warning(f"⚠️ Validator config event failed schema validation, applying raw payload: {e}")
            await update_validator_cache_from_event(payload)
            await log_event("validator-config", action, TOPIC_RESPONSES, payload)
            return


        # ============================================================
        # 🔁 Resolver order_id a partir de postId si no viene informado
        # ============================================================
        if not order_id or order_id == "":
            post_id = (
                data.get("payload", {}).get("postId")
                if isinstance(data.get("payload"), dict)
                else None
            )

            if not post_id:
                logger.warning(
                    "⚠️ Mensaje Kafka sin 'order_id' ni 'postId', ignorado."
                )
                return

            order_id = await get_order_id_by_post_id(str(post_id))

            if not order_id:
                logger.warning(
                    f"⚠️ No se pudo resolver order_id para postId={post_id}, ignorando evento."
                )
                return

            logger.info(
                f"🔁 order_id resuelto por postId | postId={post_id} → order_id={order_id}"
            )

        # 🔒 A partir de aquí order_id EXISTE siempre


        order_snapshot = await get_order_doc(order_id)
        policy = evaluation_policy((order_snapshot or {}).get("evaluation"))
        if data.get("evaluation") is not None and action not in {"request_validation", "blockchain_registered"}:
            if evaluation_policy(data["evaluation"]) != policy:
                await log_event(order_id, "evaluation_policy_mismatch", TOPIC_RESPONSES,
                                {"action": action, "code": "EVALUATION_POLICY_MISMATCH"})
                return
        data = project_message(data, policy)

        # Si existe un modelo de respuesta para esa acción, validamos
        model_cls = ACTION_TO_MODEL_RESPONSE.get(action)
        parsed = None
        if model_cls:
            try:
                parsed = model_cls(**data)
                logger.info(f"[{order_id}] ✅ Mensaje '{action}' validado con {model_cls.__name__}")
            except ValidationError as e:
                logger.error(f"[{order_id}] ❌ Error de validación para '{action}': {e}")
                # Log evento de error (payload original)
                await log_event(order_id, f"{action}_invalid", TOPIC_RESPONSES, {"code": "INVALID_MESSAGE", "error_count": e.error_count()})
                return
        else:
            # Si no existe modelo para la acción entrante, registrar y continuar
            logger.warning(f"[{order_id}] ⚠️ Acción entrante no mapeada a modelo: {action}")
            await log_event(order_id, "unknown_message", TOPIC_RESPONSES, {"code": "UNKNOWN_ACTION"})
            return

        # Registrar evento de entrada
        await log_event(order_id, action, TOPIC_RESPONSES, parsed.payload.model_dump(mode="json"))

        logger.info(f"📨 [{order_id}] Procesando acción '{action}'...")

        # ================================================================
        # 1️⃣ assertions_generated
        # ================================================================
        if action == "assertions_generated":
            doc = await get_order_doc(order_id)
            if not doc or doc.get("status") not in {"CREATED", "ASSERTIONS_REQUESTED", "DOCUMENT_CREATED", PENDING_STATUS}:
                return
            if doc.get("status") in {"DOCUMENT_CREATED", PENDING_STATUS}:
                if normalize_validation_mode(doc.get("validation_mode")) == ValidationMode.LIGHT:
                    await start_light_flow(order_id, doc.get("text", ""), AssertionsDocumentV2(**doc["document"]), doc.get("client_id"))
                    return
                if doc.get("status") == PENDING_STATUS:
                    return
                # Resume the same canonical IPFS document.
                upload_req = UploadIpfsRequest(evaluation=parsed.evaluation, action="upload_ipfs",
                                               order_id=order_id, payload={"document": doc["document"]})
                await producer.send_and_wait(TOPIC_REQUESTS_IPFS, upload_req.model_dump_json().encode())
                await update_order(order_id, {"status": "IPFS_PENDING"})
                return

            await update_order(order_id, {"generation_execution_metrics": parsed.payload.execution_metrics,
                                          "generation_evaluation_capture": parsed.payload.evaluation_capture})
            if parsed.payload.evaluation_trace is not None:
                await update_order(order_id, {"generation_evaluation_trace": parsed.payload.evaluation_trace.model_dump(mode="json")})

            assertions_document = parsed.payload.assertions_document
            validation_mode = assertions_document.mode
            expected_mode = normalize_validation_mode(doc.get("validation_mode", ValidationMode.BLOCKCHAIN))
            if validation_mode != expected_mode:
                raise ValueError("Generated document mode does not match the order validation mode")
            if validation_mode == ValidationMode.BLOCKCHAIN and doc.get("status") not in {
                "CREATED", "ASSERTIONS_REQUESTED"
            }:
                logger.info("[%s] Duplicate or stale blockchain assertions result ignored", order_id)
                return
            assertions_list = protocol_assertions_for_mongo(assertions_document)
            chain_assertions = chain_assertions_for_contract(assertions_document)
            num_assertions = len(assertions_list)

            if validation_mode == ValidationMode.LIGHT:
                await start_light_flow(order_id, doc.get("text", ""), assertions_document, doc.get("client_id"))
                return

            logger.info(f"[BLOCKCHAIN] Using existing blockchain validation flow | order_id={order_id}")
            
            # 🟢 Control de cuotas de seguridad final (antes de enviar al workflow pesado de IPFS/Blockchain)
            client_id = doc.get("client_id")
            if client_id and not doc.get("quota_operation_id"):
                try:
                    quotas = await fetch_client_quotas(client_id, order_id=order_id)
                    cons_news = quotas.get("consumed", {}).get("news_generation", 0)
                    lim_news = quotas.get("limits", {}).get("news_generation", 0)
                    
                    cons_val = quotas.get("consumed", {}).get("blockchain_validation", 0)
                    lim_val = quotas.get("limits", {}).get("blockchain_validation", 0)

                    # Reglas: "news_generation" excedida o "blockchain_validation" excedida con lo que viene
                    if (cons_news > lim_news) or ((cons_val + num_assertions) > lim_val):
                        logger.warning(f"[{order_id}] ⛔ QUOTA_EXCEDED. News: {cons_news}/{lim_news} | Vals: {cons_val}+{num_assertions}/{lim_val}")
                        
                        # Cortamos ejecución: guardamos status, las aserciones generadas, pero NO vamos a IPFS.
                        await update_order(order_id, {
                            "status": "QUOTA_EXCEDED",
                            "assertions": assertions_list
                        })
                        return # Finalizamos aquí.
                    # Admin accounts for the generation event once, using its functional identity.
                    
                except Exception as e:
                    logger.error(f"[{order_id}] ❌ Error validando cuotas desde el worker: {e}")
                    return

            assert_no_order_id_in_protocol_document(assertions_document)
            document = assertions_document.model_dump(mode="json")
            await update_order(order_id, {
                "$set": {
                    "assertions": assertions_list,
                    "document": document,
                    "status": "DOCUMENT_CREATED",
                    "validations": {},
                    "validation_requests": {},
                    "validators": [],
                    "validators_pending": 0,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            })
            logger.info(f"[news-handler] mode=BLOCKCHAIN uploading assertions-document-v2 to IPFS")
            logger.info(f"[news-handler] verified IPFS document does not contain order_id")

            # Enviar upload_ipfs request usando UploadIpfsRequest
            try:
                upload_req = UploadIpfsRequest(
                    evaluation=parsed.evaluation,
                    action="upload_ipfs",
                    order_id=order_id,
                    payload={"document": document}
                )
                await producer.send_and_wait(TOPIC_REQUESTS_IPFS, upload_req.model_dump_json().encode("utf-8"))
                logger.info(f"[{order_id}] 🌐 Documento enviado al servicio IPFS ({TOPIC_REQUESTS_IPFS}).")
                await log_event(order_id, upload_req.action, TOPIC_REQUESTS_IPFS, upload_req.payload.model_dump(mode="json"))
            except ValidationError as e:
                logger.exception(f"[{order_id}] Error validando upload_ipfs request: {e}")

            await update_order(order_id, {"status": "IPFS_PENDING"})

        # ================================================================
        # 1B assertions_not_generated
        # ================================================================
        elif action == "assertions_not_generated":
            now = datetime.now(timezone.utc).isoformat()
            failure = {"status": "ASSERTIONS_NOT_AVAILABLE", "closed_at": now, "updated_at": now,
                       "closure_reason": "ASSERTIONS_NOT_AVAILABLE",
                       "generation_execution_metrics": parsed.payload.execution_metrics,
                       "generation_evaluation_capture": parsed.payload.evaluation_capture,
                       "assertions_error": {"provider": parsed.payload.publisher, "error": parsed.payload.error,
                                            "attempts": parsed.payload.attempts,
                                            "error_details": parsed.payload.error_details.model_dump(mode="json")
                                            if parsed.payload.error_details else None}}
            if parsed.payload.evaluation_trace is not None:
                failure["generation_evaluation_trace"] = parsed.payload.evaluation_trace.model_dump(mode="json")
            transition = await orders_collection.update_one(
                {"order_id": order_id, "status": {"$in": ["CREATED", "ASSERTIONS_REQUESTED"]}},
                {"$set": failure})
            if not transition.modified_count:
                logger.info("[%s] Duplicate or stale generation failure ignored", order_id)
                return
            logger.warning(
                f"[{order_id}] ASSERTIONS_NOT_AVAILABLE tras "
                f"{parsed.payload.attempts} intentos con {parsed.payload.publisher}: "
                f"{parsed.payload.error}"
            )

        # ================================================================
        # 2️⃣ ipfs_uploaded
        # ================================================================
        elif action == "ipfs_uploaded":
            cid = parsed.payload.cid
            if not cid:
                logger.warning(f"[{order_id}] ⚠️ Falta 'cid' en payload.")
                return

            doc = await get_order_doc(order_id)
            if not doc:
                logger.warning(f"[{order_id}] ⚠️ Documento no encontrado para IPFS update.")
                return

            if doc.get("status") not in {"DOCUMENT_CREATED", "IPFS_PENDING", "IPFS_UPLOADED"}:
                return
            if "assertions" not in doc:
                logger.error(f"[{order_id}] ❌ Documento incompleto para IPFS update.")
                return

            await update_order(order_id, {
                "$set": {
                    "cid": cid,
                    "status": "IPFS_UPLOADED"
                },
                "$unset": {"assertions_document_cid": ""}
            })
            logger.info(f"[{order_id}] ✅ IPFS subido con CID={cid}")
            logger.info(f"[news-handler] mode=BLOCKCHAIN ipfs_cid={cid}")

            try:
                AssertionsDocumentV2(**doc["document"])
                await handle_blockchain_request(order_id, cid)
            except ValidationError as exc:
                error_details = {
                    "stage": "REGISTER_REQUEST",
                    "code": "BLOCKCHAIN_REQUEST_FAILED",
                    "message": str(exc),
                    "retryable": not isinstance(exc, ValidationError),
                }
                await update_order(order_id, {
                    "$set": {
                        "status": "BLOCKCHAIN_ERROR",
                        "blockchain_error": error_details,
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                })
                logger.exception(f"[{order_id}] Error enviando petición de registro blockchain")
                return

            await update_order(order_id, {
                "$set": {
                    "status": "BLOCKCHAIN_REQUESTED",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
                "$unset": {"blockchain_error": ""},
            })
            logger.info(f"[{order_id}] ⛓️ Petición de registro blockchain confirmada por Kafka.")

        # ================================================================
        # 3️⃣ blockchain_registered
        # ================================================================
        elif action == "blockchain_registered":
            payload = parsed.payload.model_dump()
            raw_post_id = payload.get("postId")
            # 🔍 CRITICAL: Convert postId to int immediately to avoid type mismatch
            try:
                postId = int(raw_post_id) if raw_post_id is not None else None
                logger.debug(f"[{order_id}] 📊 blockchain_registered received postId={postId} (type={type(postId).__name__})")
            except (ValueError, TypeError) as e:
                logger.error(f"[{order_id}] ❌ Failed to convert postId to int: {raw_post_id} - {e}")
                postId = None
            
            tx_hash = payload.get("tx_hash")
            hash_text = payload.get("hash_text")
            assertions_payload = payload.get("assertions", [])

            if postId is None:
                logger.error(f"[{order_id}] ❌ blockchain_registered payload missing postId or invalid type, aborting update.")
                return

            if not assertions_payload:
                logger.warning(f"[{order_id}] ⚠️ blockchain_registered sin assertions, abortando.")
                return

            doc = await get_order_doc(order_id)
            if not doc:
                logger.warning(f"[{order_id}] ❌ Documento no encontrado en MongoDB.")
                return
            if doc.get("status") == PENDING_STATUS or str(doc.get("status", "")).startswith("VALIDATED"):
                await dispatch_blockchain_validation_requests(order_id)
                logger.info("[%s] Duplicate blockchain registration reconciled", order_id)
                return

            if doc.get("status") not in {"IPFS_UPLOADED", "BLOCKCHAIN_REQUESTED"}:
                return

            canonical_assertions = {
                str(item.get("assertion_id")): item
                for item in (doc.get("document", {}).get("assertions") or [])
            }
            validators_info = []
            for i, a in enumerate(assertions_payload):
                assertion_id = a.get("idAssertion")
                canonical_assertion = canonical_assertions.get(str(assertion_id), {})
                assertion_text = canonical_assertion.get("text", "")
                category_id = int(a.get("categoryId", 0))


                raw_validators = a.get("validatorAddresses") 
                validator_addresses = set()
                for v in raw_validators:
                    if isinstance(v, dict):
                        addr = v.get("address")
                    else:
                        addr = v
                    if addr:
                        validator_addresses.add(str(addr))
                validator_addresses = list(validator_addresses)

                logger.info(f"[{order_id}] 🧩 Aserción #{i+1}: id={assertion_id}, texto='{(assertion_text or '')[:70]}...', categoria={category_id}")
                logger.debug(f"[{order_id}] ⚙️ Validadores únicos: {validator_addresses}")

                validators_info.append({
                    "idAssertion": assertion_id,
                    "validatorAddresses": validator_addresses,
                    "text": assertion_text,
                    "categoryId": category_id,
                    "topic_code": canonical_assertion.get("topic_code"),
                    "evidence_kind": canonical_assertion.get("evidence_kind"),
                })

            # 🔍 DEBUG: Log before update
            total_pending = sum(len(v["validatorAddresses"]) for v in validators_info)
            timing = deadline_fields(int(doc.get("validation_deadline_minutes") or 0)) if total_pending else {}
            update_payload = {
                "$set": {
                    "validators": validators_info,
                    **({"consensus_validator_weights": assignment_consensus_weights(doc, validators_info)}
                       if doc.get("consensus_snapshot") else {}),
                    "validators_pending": total_pending,
                    "status": PENDING_STATUS if total_pending else "NO_VALIDATORS_AVAILABLE",
                    "validation_revision": 0,
                    **timing,
                    "post_id": postId,
                    "tx_hash": tx_hash,
                    "hash_text": hash_text
                },
                "$unset": {"assertions_document_cid": ""}
            }
            logger.debug(f"[{order_id}] 📤 Updating order with post_id={postId} (type={type(postId).__name__}), status=VALIDATION_PENDING")
            
            if doc.get("consensus_snapshot"):
                update_payload["$set"]["assertion_results"] = persisted_consensus_results(
                    {**doc, **update_payload["$set"]})
            transition = await orders_collection.update_one(
                {"order_id": order_id, "status": doc.get("status")}, update_payload,
            )
            if not transition.modified_count:
                logger.info("[%s] Duplicate blockchain registration ignored after status change", order_id)
                return
            
            logger.info(f"[{order_id}] ✅ Validadores guardados en MongoDB ({len(validators_info)} aserciones). post_id={postId} type={type(postId).__name__}")

            await dispatch_blockchain_validation_requests(order_id)

        elif action == "blockchain_registration_failed":
            failure = parsed.payload.model_dump()
            if not order_snapshot or order_snapshot.get("status") not in {"DOCUMENT_CREATED", "IPFS_PENDING", "IPFS_UPLOADED", "BLOCKCHAIN_REQUESTED"}:
                return
            await update_order(order_id, {
                "$set": {
                    "status": "BLOCKCHAIN_ERROR",
                    "blockchain_error": failure,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            })
            logger.error(
                f"[{order_id}] Registro blockchain fallido "
                f"stage={failure.get('stage')} code={failure.get('code')}: {failure.get('message')}"
            )

        # ================================================================
        # 4 request_validation  
        # ================================================================
        elif action == "request_validation":
            payload = parsed.payload.model_dump()

            postId = str(payload.get("postId"))
            id_val = payload.get("idValidator")
            id_assert = str(payload.get("idAssertion"))
            text_assert = payload.get("text", "")
            context = payload.get("context")

            logger.info(
                f"[{order_id}] 📥 RequestValidation recibida -> "
                f"postId={postId}, assertion={id_assert}, validator={id_val}"
            )

            if not id_val or not id_assert:
                logger.warning(f"[{order_id}] ⚠️ request_validation sin idValidator o idAssertion.")
                return

            lock = await get_order_lock(order_id)
            async with lock:
                doc = await get_order_doc(order_id)
                if not doc or doc.get("status") != PENDING_STATUS:
                    logger.warning(f"[{order_id}] ❌ Orden no activa para request_validation.")
                    return

                validators_cfg = doc.get("validators", [])
                assertion_cfg = None

                for v in validators_cfg:
                    if str(v.get("idAssertion")) == id_assert:
                        assertion_cfg = v
                        break

                if not assertion_cfg:
                    logger.warning(
                        f"[{order_id}] ⚠️ request_validation para aserción desconocida: {id_assert}"
                    )
                    return

                validator_addresses = set(assertion_cfg.get("validatorAddresses", []))
                if id_val not in validator_addresses:
                    logger.warning(
                        f"[{order_id}] ⚠️ Validator {id_val} no esperado para aserción {id_assert}"
                    )
                    return

                # Registrar request recibida (auditoría / trazabilidad)
                # await log_event(
                #     order_id,
                #     "request_validation_received",
                #     TOPIC_RESPONSES,
                #     payload
                # )

                # Inicializar estructura de validaciones si no existe
                validations = doc.get("validations", {})
                if id_assert not in validations:
                    validations[id_assert] = {}

                # Si ya hay validación hecha, ignoramos
                if id_val in validations[id_assert]:
                    logger.info(
                        f"[{order_id}] ⚠️ request_validation duplicada ignorada "
                        f"(Assertion={id_assert}, Validator={id_val})"
                    )
                    return

                # Guardar request como pendiente (opcional pero útil)
                pending_requests = doc.get("validation_requests", {})

                # 1. Obtenemos lo que haya guardado (si no hay nada, devuelve una lista vacía)
                current_requests = pending_requests.get(id_assert, [])

                # 2. Lo convertimos a set (vital porque de Mongo siempre viene como lista)
                requests_set = set(current_requests)

                # 3. Añadimos el nuevo validador sin miedo
                requests_set.add(id_val)

                # 4. Lo guardamos de vuelta en el diccionario
                pending_requests[id_assert] = requests_set

                # Persistir
                await update_order(order_id, {
                    "$set": {
                        "validation_requests": {
                            k: list(v) for k, v in pending_requests.items()
                        }
                    }
                })

                logger.info(
                    f"[{order_id}] 🧾 RequestValidation registrada "
                    f"(Assertion={id_assert}, Validator={id_val})"
                )

        # ================================================================
        # 5 validation_completed
        # ================================================================
        elif action == "light_validation_completed":
            payload = parsed.payload.model_dump()
            id_val = payload.get("validator_id")
            id_assert = str(payload.get("idAssertion"))
            execution_status = ValidationExecutionStatus(payload["execution_status"])
            approval_raw = payload.get("verdict")
            status_val = Validacion(approval_raw) if execution_status == ValidationExecutionStatus.COMPLETED else None
            description = payload.get("description", "")
            category_id = payload.get("categoryId")
            correlation_id = payload.get("correlation_id")
            error = payload.get("error")

            logger.info(f"[LIGHT] Validation response received | order_id={order_id} assertion={id_assert} validator={id_val} verdict={status_val}")

            if not id_val or not id_assert:
                logger.warning(f"[LIGHT] validation response without validator/assertion | order_id={order_id}")
                return

            lock = await get_order_lock(order_id)
            async with lock:
                doc = await get_order_doc(order_id)
                if not doc:
                    logger.warning(f"[LIGHT] Order not found for validation response | order_id={order_id}")
                    return

                if normalize_validation_mode(doc.get("validation_mode")) != ValidationMode.LIGHT:
                    logger.warning(f"[LIGHT] Ignoring LIGHT response for non-LIGHT order | order_id={order_id}")
                    return

                response_ms = int(time.time() * 1000)
                response_time_seconds = await calculate_validation_response_time_seconds(order_id, id_assert, id_val, response_ms)
                validator_config_snapshot = get_cached_validator_config(id_val)
                weight_snapshot = order_validation_weight(doc, id_val, validator_config_snapshot, payload)
                entry = {
                    "approval": status_val,
                    "text": description,
                    "tx_hash": None,
                    "validator_alias": (validator_config_snapshot or {}).get("config", {}).get("name", ""),
                    "validator_config": validator_config_snapshot,
                    "validation_mode": ValidationMode.LIGHT.value,
                    "categoryId": category_id,
                    "correlation_id": correlation_id,
                    "sources": payload.get("sources", []),
                    "sources_declared": payload.get("sources_declared", []),
                    "evidence_used": payload.get("evidence_used", []),
                    "evidence_validation": payload.get("evidence_validation"),
                    "evaluation_citation_trace": payload.get("evaluation_citation_trace"),
                    "evaluation_capture": payload.get("evaluation_capture"),
                    "execution_metrics": payload.get("execution_metrics"),
                    "llm_usage": payload.get("llm_usage"),
                    "resolved_model": payload.get("resolved_model"),
                    "evidence_search_response": payload.get("evidence_search_response"),
                    "search_policy": payload.get("search_policy"),
                    "confidence": payload.get("confidence"),
                    "execution_status": execution_status.value,
                    "error": error,
                    "error_details": payload.get("error_details"),
                    "response_time_seconds": response_time_seconds,
                    **weight_snapshot,
                }
                status = await persist_validation_result(order_id, id_assert, str(id_val), entry)
                if status is None:
                    logger.info("[LIGHT] Late, duplicate or unexpected validation ignored | order_id=%s assertion=%s validator=%s", order_id, id_assert, id_val)
                    await reconcile_validation_log(order_id, id_assert, str(id_val))
                    return
                validation_payload = {**payload, "validator_config": validator_config_snapshot, **weight_snapshot}
                validation_payload.pop("assertion_index", None)
                await log_validation(order_id, order_id, id_assert, id_val, status_val, None, validation_payload, execution_status, response_time_seconds)
                if status != PENDING_STATUS:
                    logger.info("[LIGHT] All validation responses completed | order_id=%s status=%s", order_id, status)

        elif action == "validation_completed":
            payload = parsed.payload.model_dump()
            postId = str(payload.get("postId", ""))
            id_val = payload.get("idValidator")
            id_assert = str(payload.get("idAssertion"))
            execution_status = ValidationExecutionStatus(payload["execution_status"])
            approval_raw = payload.get("approval")
            status_val = Validacion(approval_raw) if execution_status == ValidationExecutionStatus.COMPLETED else None

            assertion_text = payload.get("text", "")
            tx_hash = payload.get("tx_hash", "")
            validator_alias = payload.get("validator_alias", "")

            logger.info(f"[{order_id}] 🧩 Validación recibida -> postId={postId}, Assertion={id_assert}, Validator={id_val}, Approval={status_val}")

            if not id_val or not id_assert:
                logger.warning(f"[{order_id}] ⚠️ validation_completed sin idValidator o idAssertion, ignorando.")
                return

            lock = await get_order_lock(order_id)
            async with lock:
                doc = await get_order_doc(order_id)
                if not doc:
                    logger.warning(f"[{order_id}] ❌ Documento no encontrado para validation_completed.")
                    return

                response_ms = int(time.time() * 1000)
                response_time_seconds = await calculate_validation_response_time_seconds(order_id, id_assert, id_val, response_ms)
                validator_config_snapshot = get_cached_validator_config(id_val)
                weight_snapshot = order_validation_weight(doc, id_val, validator_config_snapshot, payload)

                entry = {
                    "approval": status_val,
                    "text": assertion_text,
                    "tx_hash": tx_hash,
                    "validator_alias": validator_alias,
                    "validator_config": validator_config_snapshot,
                    "sources": payload.get("sources", []),
                    "sources_declared": payload.get("sources_declared", []),
                    "evidence_used": payload.get("evidence_used", []),
                    "evidence_validation": payload.get("evidence_validation"),
                    "evaluation_citation_trace": payload.get("evaluation_citation_trace"),
                    "evaluation_capture": payload.get("evaluation_capture"),
                    "execution_metrics": payload.get("execution_metrics"),
                    "llm_usage": payload.get("llm_usage"),
                    "resolved_model": payload.get("resolved_model"),
                    "evidence_search_response": payload.get("evidence_search_response"),
                    "search_policy": payload.get("search_policy"),
                    "execution_status": execution_status.value,
                    "error": payload.get("error"),
                    "error_details": payload.get("error_details"),
                    "response_time_seconds": response_time_seconds,
                    **weight_snapshot,
                }

                status = await persist_validation_result(order_id, id_assert, str(id_val), entry)
                if status is None:
                    logger.info("[%s] Late, duplicate or unexpected validation ignored assertion=%s validator=%s", order_id, id_assert, id_val)
                    await reconcile_validation_log(order_id, id_assert, str(id_val))
                    return
                logger.info(f"[{order_id}] ✅ Validación registrada Assertion={id_assert}, Validator={id_val}.")

                # Registrar validación en colección 'validations'
                await log_validation(
                    order_id,
                    postId,
                    id_assert,
                    id_val,
                    status_val,
                    tx_hash,
                    {**payload, "validator_config": validator_config_snapshot, **weight_snapshot},
                    execution_status,
                    response_time_seconds,
                )

                if status != PENDING_STATUS:
                    logger.info("[%s] All validation responses completed status=%s", order_id, status)

        else:
            logger.warning(f"[{order_id}] ⚠️ Acción desconocida recibida: {action}")

    except Exception as e:
        logger.exception(f"❌ Error procesando mensaje Kafka: {e}")
        raise

# =========================================================
# Kafka consumer loop
# =========================================================
async def consume_responses_loop():
    global consumer
    logger.info("Starting consume_responses_loop (listening to responses)")

    consumer = AIOKafkaConsumer(
        TOPIC_RESPONSES,
        TOPIC_LIGHT_VALIDATION_RESPONSES,
        bootstrap_servers=KAFKA_BROKER,
        fetch_max_bytes=KAFKA_MAX_MESSAGE_BYTES * 4,
        max_partition_fetch_bytes=KAFKA_MAX_MESSAGE_BYTES,
        group_id="fake-news-orchestrator-group",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        **kafka_security_kwargs()
    )
    try:
        await consumer.start()
        logger.info(f"Kafka consumer subscribed to {TOPIC_RESPONSES} and {TOPIC_LIGHT_VALIDATION_RESPONSES}")

        async def process(value):
            try:
                data = json.loads(value)
            except ValueError:
                logger.warning("Invalid response JSON")
                raise
            await process_kafka_message(data)
        await consume_at_least_once(consumer, process, name="responses")
    except Exception as e:
        logger.exception("Fatal error in consume_responses_loop: %s", e)
    finally:
        await consumer.stop()
        
# =========================================================
# Sub-Endpoints/Funciones Auxiliares de Consistencia
# =========================================================




async def _check_order_retrieval(order_id: str) -> Tuple[List[ConsistencyCheckResult], Optional[Dict[str, Any]]]:
    """Prueba 1: Recuperar Order y validar el OrderId llamando directamente a get_order."""
    logger.info(f"-> INICIO: Chequeo de recuperación de Order para ID: {order_id}")
    results: List[ConsistencyCheckResult] = []
    order_data = None
    
    try:
        # 1. Llamada directa a la función get_order con 'await'
        order_data = await get_order(order_id)
        
        # 2. Validación del OrderId (si get_order devuelve datos)
        if order_data and order_data.get("order_id") == order_id:
            results.append(ConsistencyCheckResult(
                test="Recuperando Order por OrderId",
                toCompare="Valor buscado: " + order_id,
                compared="Valor Recuperado: " + order_data.get("order_id"),
                result="OK"
            ))
            logger.info(f"<- FIN: Order Retrieval OK. Order ID: {order_id}")
        else:
            details = "Order ID recuperado no coincide o el cuerpo está vacío/formato incorrecto."
            results.append(ConsistencyCheckResult(
                test="Recuperando Order con OrderId",
                toCompare=order_id,
                compared=order_data.get("order_id") if order_data else "N/A",
                result="KO",
                details=details
            ))
            logger.error(f"<- FIN: Order Retrieval KO. Detalles: {details}")

    except HTTPException as e:
        # 3. Captura la excepción de FastAPI (404 Not Found) lanzada por get_order
        details = f"Error {e.status_code} al llamar a get_order: {e.detail}"
        results.append(ConsistencyCheckResult(
            test="Recuperando Order con OrderId",
            toCompare=order_id,
            result="KO",
            details=details
        ))
        logger.error(f"<- FIN: Order Retrieval KO. {details}")
    except Exception as e:
        # 4. Captura cualquier otra excepción inesperada
        details = f"Error inesperado: {str(e)}"
        results.append(ConsistencyCheckResult(
            test="Recuperando Order con OrderId",
            toCompare=order_id,
            result="KO",
            details=details
        ))
        logger.error(f"<- FIN: Order Retrieval KO. {details}")
        
    return results, order_data

# --------------------------------------------------------------------------------

async def _check_ipfs_consistency(client: httpx.AsyncClient, order_data: Dict[str, Any]) -> Tuple[List[ConsistencyCheckResult], Optional[Dict[str, Any]]]:
    """Pruebas 2, 3, 4, 5: Comparar Order con el contenido de IPFS."""
    cid = order_data.get("cid")
    logger.info(f"-> INICIO: Chequeo de consistencia IPFS para CID: {cid}")
    results: List[ConsistencyCheckResult] = []
    ipfs_content = None
    order_text = order_data.get("text", "")
    order_assertions = order_data.get("assertions", [])

    if not cid:
        logger.warning("-> FIN: Chequeo IPFS SKIPPED. CID no disponible en Order.")
        results.append(ConsistencyCheckResult(test="Recuperando documento ipfs", result="SKIP", details="CID no disponible en Order."))
        return results, None

    # --- Prueba 2: Recuperar documento ipfs ---
    try:
        ipfs_url = f"{IPFS_FASTAPI_URL}/ipfs/{cid}"
        logger.info(f"--- Prueba 2: Llamando a IPFS en {ipfs_url}")
        response = await client.get(ipfs_url)
        response.raise_for_status()
        ipfs_response = response.json()
        ipfs_content = json.loads(ipfs_response.get("content", "{}"))
        
        test_ok = ipfs_response.get("cid") == cid
        results.append(ConsistencyCheckResult(
            test=f"Recuperando documento de ipfs por cid ",
            toCompare="Orden:"+cid,
            compared="Ipfs:"+ipfs_response.get("cid"),
            result="OK" if test_ok else "KO",
            details=None if test_ok else "CID devuelto no coincide."
        ))
        logger.info(f"--- Prueba 2 (IPFS Retrieval): {'OK' if test_ok else 'KO'}")

    except httpx.HTTPStatusError as e:
        details = f"HTTP Error: {e.response.status_code}"
        results.append(ConsistencyCheckResult(test=f"Recuperando documento ipfs con cid {cid}", toCompare=cid, result="KO", details=details))
        logger.error(f"--- Prueba 2 (IPFS Retrieval) KO. {details}")
        return results, None
    except Exception as e:
        details = f"Error inesperado: {str(e)}"
        results.append(ConsistencyCheckResult(test=f"Recuperando documento ipfs con cid {cid}", toCompare=cid, result="KO", details=details))
        logger.error(f"--- Prueba 2 (IPFS Retrieval) KO. {details}")
        return results, None
    
    if not ipfs_content:
        logger.warning("--- Pruebas 3-5 SKIPPED. Contenido IPFS vacío o no parseable.")
        results.append(ConsistencyCheckResult(test="Comparación de texto y aserciones", result="SKIP", details="Contenido IPFS vacío o no parseable."))
        return results, ipfs_content
        
    ipfs_text = (ipfs_content.get("post") or {}).get("original_text", "")
    ipfs_assertions = ipfs_content.get("assertions", [])
    
    # --- Prueba 3: Comparar texto de la noticia ---
    text_ok = order_text == ipfs_text
    results.append(ConsistencyCheckResult(
        test="Comparando texto de la notícia",
        toCompare="Order Text:"+order_text,
        compared="Ipfs Text:"+ipfs_text,
        result="OK" if text_ok else "KO",
        details=None if text_ok else f"Longitudes: Order={len(order_text)}, IPFS={len(ipfs_text)}. Verifique el contenido."
    ))
    logger.info(f"--- Prueba 3 (Texto): {'OK' if text_ok else 'KO'}")

    # --- Prueba 4: Comparar num de assertions entre order e ipfs ---
    len_assertions_order = len(order_assertions)
    len_assertions_ipfs = len(ipfs_assertions)
    len_assertions_ok = len_assertions_order == len_assertions_ipfs
    results.append(ConsistencyCheckResult(
        test="Comparando num de assertions entre orden e ipfs",
        toCompare="# Orden:"+str(len_assertions_order),
        compared="#Ipfs:"+str(len_assertions_ipfs),
        result="OK" if len_assertions_ok else "KO"
    ))
    logger.info(f"--- Prueba 4 (Num Assertions): {'OK' if len_assertions_ok else 'KO'}")
    
    # --- Prueba 5: Comparar assertions de la noticia (solo si el número es OK) ---
    if len_assertions_ok and len_assertions_order > 0:
        for idx, a_order in enumerate(order_assertions):
            a_ipfs = ipfs_assertions[idx]
            assertion_id = a_order.get("idAssertion", f"Idx {idx}")
            text_a_order = a_order.get("text")
            text_a_ipfs = a_ipfs.get("text")
            assertion_ok = text_a_order == text_a_ipfs
            
            results.append(ConsistencyCheckResult(
                test=f"Comparando assertion num {assertion_id} (Texto)",
                toCompare="Orden:"+text_a_order,
                compared="Ipfs:"+text_a_ipfs,
                result="OK" if assertion_ok else "KO"
            ))
            logger.info(f"--- Prueba 5 (Assertion {assertion_id} Texto): {'OK' if assertion_ok else 'KO'}")
    elif not len_assertions_ok and len_assertions_order > 0:
        logger.warning("--- Prueba 5 SKIPPED. Número de aserciones no coincide.")
        results.append(ConsistencyCheckResult(
            test="Comparando assertions numéricas (texto)", 
            result="SKIP", 
            details="Se saltó la prueba porque el número de aserciones no coincidía."
        ))

    logger.info(f"<- FIN: Chequeo de consistencia IPFS para CID: {cid}")
    return results, ipfs_content

# --------------------------------------------------------------------------------

async def _check_blockchain_consistency(client: httpx.AsyncClient, order_data: Dict[str, Any]) -> Tuple[List[ConsistencyCheckResult], Optional[Dict[str, Any]]]:
    """Pruebas 6, 7, 8: Comparar Order con el Post de la Blockchain."""
    postId = order_data.get("post_id") or order_data.get("postId")
    logger.info(f"-> INICIO: Chequeo de consistencia Blockchain para PostID: {postId}")
    results: List[ConsistencyCheckResult] = []
    post_data = None
    order_cid = order_data.get("cid")

    order_assertions = order_data.get("assertions", [])

    if not postId:
         logger.warning("-> FIN: Chequeo Blockchain SKIPPED. postId no disponible en Order.")
         results.append(ConsistencyCheckResult(test="Recuperar Post de Ethereum", result="SKIP", details="postId no disponible en Order."))
         return results, None
         
    # --- Prueba 6: Recuperar Post de Ethereum ---
    try:
        post_url = f"{NEWS_CHAIN_URL}/blockchain/post/{postId}"
        logger.info(f"--- Prueba 6: Llamando a Blockchain en {post_url}")
        response = await client.get(post_url)
        response.raise_for_status()
        post_response = response.json()
        
        is_success = post_response.get("result") is True and post_response.get("post")
        if is_success:
            post_data = post_response.get("post")
            results.append(ConsistencyCheckResult(
                test=f"Recuperando post de Ethereum a traves del smart contract con postId",
                toCompare="PostID buscado:"+str(postId),
                compared="PostID recuperado Ethereum:"+str(post_data.get("postId")),
                result="OK"
            ))
            logger.info(f"--- Prueba 6 (Blockchain Retrieval): OK")
        else:
            details = "Respuesta de Blockchain no exitosa o sin datos de 'post'."
            results.append(ConsistencyCheckResult(
                test=f"Recuperando post de Ethereum a traves del smart contract con postId: {postId}",
                toCompare=str(postId),
                result="KO",
                details=details
            ))
            logger.error(f"--- Prueba 6 (Blockchain Retrieval): KO. {details}")
            return results, None
            
    except httpx.HTTPStatusError as e:
        details = f"HTTP Error: {e.response.status_code}"
        results.append(ConsistencyCheckResult(test=f"Recuperando post de Ethereum... {postId}", result="KO", details=details))
        logger.error(f"--- Prueba 6 (Blockchain Retrieval): KO. {details}")
        return results, None
    except Exception as e:
        details = f"Error inesperado: {str(e)}"
        results.append(ConsistencyCheckResult(test=f"Recuperando post de Ethereum... {postId}", result="KO", details=details))
        logger.error(f"--- Prueba 6 (Blockchain Retrieval): KO. {details}")
        return results, None

    # --- Prueba 7: Comparar CID de Order con Post.document ---
    post_cid = post_data.get("cid")
    cid_post_ok = order_cid == post_cid
    results.append(ConsistencyCheckResult(
        test="Comparando cid de Order con cid de blockchain",
        toCompare="Orden:"+order_cid,
        compared="Ethereum:"+post_cid,
        result="OK" if cid_post_ok else "KO"
    ))
    logger.info(f"--- Prueba 7 (CID): {'OK' if cid_post_ok else 'KO'}")


    
    # --- Prueba 9: Comparar num de assertions entre order y post ---
    post_assertions = post_data.get("asertions", [])
    len_assertions_order = len(order_assertions)
    len_assertions_post = len(post_assertions)
    len_assertions_ok = len_assertions_order == len_assertions_post
    results.append(ConsistencyCheckResult(
        test="Comparando num de assertions entre orden y ethereum",
        toCompare="# Orden:"+str(len_assertions_order),
        compared="# Ethereum:"+str(len_assertions_post),
        result="OK" if len_assertions_ok else "KO"
    ))
    logger.info(f"--- Prueba 9 (Num Assertions): {'OK' if len_assertions_ok else 'KO'}")

    logger.info(f"<- FIN: Chequeo de consistencia Blockchain para PostID: {postId}")
    return results, post_data

# --------------------------------------------------------------------------------

def _check_assertion_details_consistency(order_data: Dict[str, Any], post_data: Dict[str, Any]) -> List[ConsistencyCheckResult]:
    """Pruebas 10 y 11: Comparar hashes de aserciones y cardinalidad de validaciones."""
    logger.info("-> INICIO: Chequeo de detalles de aserciones (Blockchain)")
    results: List[ConsistencyCheckResult] = []
    order_assertions = order_data.get("assertions", [])
    post_assertions = post_data.get("asertions", [])
    len_assertions_ok = len(order_assertions) == len(post_assertions)
    
    if not len_assertions_ok:
        logger.warning("-> FIN: Detalles de aserciones SKIPPED. Número de aserciones no coincide.")
        results.append(ConsistencyCheckResult(
            test="Comparación de detalles de aserciones", 
            result="SKIP", 
            details="Se saltó la prueba porque el número de aserciones no coincidía."
        ))
        return results
        
    for idx, a_order in enumerate(order_assertions):
        a_post = post_assertions[idx]
        
        assertion_id = a_order.get("idAssertion", f"Idx {idx}")


        # --- Prueba 11: Comparar num de validations entre order y post ---
        order_validations_map = order_data.get("validations", {}).get(assertion_id, {})
        post_validations_list = a_post.get("validations", [])
        
        len_validations_order = len(order_validations_map)
        len_validations_post = len(post_validations_list)
        len_validations_ok = len_validations_order == len_validations_post
        
        results.append(ConsistencyCheckResult(
            test=f"Comparando num de validaciones para la asercion para idAssertion {assertion_id}",
            toCompare="# Orden:"+str(len_validations_order),
            compared="# Ethereum:"+str(len_validations_post),
            result="OK" if len_validations_ok else "KO"
        ))
        logger.info(f"--- Prueba 11 (Num Validations {assertion_id}): {'OK' if len_validations_ok else 'KO'}")
        
    logger.info("<- FIN: Chequeo de detalles de aserciones (Blockchain)")
    return results

# --------------------------------------------------------------------------------

def _check_validation_details_consistency(order_data: Dict[str, Any], post_data: Dict[str, Any]) -> List[ConsistencyCheckResult]:
    """Pruebas 12, 13, 14: Comparar detalles de validación (address, approval/veredict, hash_text)."""
    logger.info("-> INICIO: Chequeo de detalles de validación (Blockchain)")
    results: List[ConsistencyCheckResult] = []
    order_assertions = order_data.get("assertions", [])
    post_assertions = post_data.get("asertions", [])
    
    if len(order_assertions) != len(post_assertions):
        logger.warning("-> FIN: Detalles de validación SKIPPED. Número de aserciones no coincide.")
        results.append(ConsistencyCheckResult(
            test="Comparación de detalles de validación", 
            result="SKIP", 
            details="Se saltó la prueba porque el número de aserciones no coincidía entre Order y Blockchain."
        ))
        return results

    for idx, a_order in enumerate(order_assertions):
        a_post = post_assertions[idx]
        assertion_id = a_order.get("idAssertion", f"Idx {idx}")

        order_validations_map = order_data.get("validations", {}).get(assertion_id, {})
        post_validations_list = a_post.get("validations", [])
        
        # Saltarse si el número de validaciones no coincide (se chequeó en Prueba 11)
        if len(order_validations_map) != len(post_validations_list):
             logger.warning(f"--- Detalles de validación para {assertion_id} SKIPPED. Cardinalidad de validaciones KO.")
             results.append(ConsistencyCheckResult(
                 test=f"Detalles de validación para idAssertion {assertion_id}", 
                 result="SKIP", 
                 details=f"Se saltó la prueba porque el número de validaciones no coincidía para {assertion_id}."
             ))
             continue
        
        post_validations_by_address = {v.get("validatorAddress", "").lower(): v for v in post_validations_list}
        
        for validator_address, v_order in order_validations_map.items():
            validator_address_lower = validator_address.lower()
            v_post = post_validations_by_address.get(validator_address_lower)
            
            if not v_post:
                results.append(ConsistencyCheckResult(
                    test=f"Comparando address de validators (Order vs Blockchain) para idAssertion {assertion_id}",
                    toCompare=validator_address,
                    compared="N/A",
                    result="KO",
                    details="Validador de la Order no encontrado en las validaciones de Blockchain."
                ))
                logger.error(f"--- Prueba 12 (Address {assertion_id} {validator_address}): KO (No encontrado)")
                continue

            # --- Prueba 12: Comparar address de validator ---
            address_ok = validator_address_lower == v_post.get("validatorAddress", "").lower()
            results.append(ConsistencyCheckResult(
                test=f"Comparando address de validators entre order y ethereum para idAssertion {assertion_id}",
                toCompare="Orden:"+validator_address,
                compared="Ethereum:"+v_post.get("validatorAddress"),
                result="OK" if address_ok else "KO"
            ))
            logger.info(f"--- Prueba 12 (Address {assertion_id} {validator_address}): {'OK' if address_ok else 'KO'}")

            # --- Prueba 13: Comparar resultado de validation (approval vs veredict) ---
            order_approval = v_order.get("approval")
            post_veredict = v_post.get("veredict")
            approval_ok = order_approval == post_veredict
            results.append(ConsistencyCheckResult(
                test=f"Comparando resultado de validaciones (approval/veredict) para idAssertion {assertion_id} y validador {validator_address}",
                toCompare="Orden:"+str(order_approval),
                compared="Ethereum:"+str(post_veredict),
                result="OK" if approval_ok else "KO",
                details=None if approval_ok else f"Order: {order_approval}, Blockchain: {post_veredict}"
            ))
            logger.info(f"--- Prueba 13 (Veredict {assertion_id} {validator_address}): {'OK' if approval_ok else 'KO'}")

            
    logger.info("<- FIN: Chequeo de detalles de validación (Blockchain)")
    return results

# =========================================================
# FastAPI endpoints
# =========================================================
def normalize_api_timestamp(value: Any) -> str:
    """Return the current API timestamp contract: ISO 8601 with a UTC offset."""
    if isinstance(value, bool):
        raise ValueError("boolean values are not valid timestamps")

    if isinstance(value, (int, float)):
        seconds = float(value) / 1000 if abs(float(value)) > 9_999_999_999 else float(value)
        parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
    elif isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise ValueError("empty timestamp")
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp must be ISO 8601 with an explicit timezone") from exc
    else:
        raise ValueError(f"unsupported timestamp type: {type(value).__name__}")

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include an explicit timezone")
    return parsed.astimezone(timezone.utc).isoformat()


@app.post("/publishNew", status_code=202)
async def publish_new(req: PublishRequest, client_id: str, request: Request):
    validation_mode = require_available_validation_mode(req.validation_mode)
    deadline_minutes = validation_deadline_minutes(request)
    capture_policy = authorize_evaluation(req.evaluation, request)
    if (S03_ENABLED and request.state.s03_call.actor_type == "integration"
            and validation_mode == ValidationMode.BLOCKCHAIN):
        raise HTTPException(status_code=503, detail="Integration blockchain validation unavailable")
    quota_payload, previous = await reserve_order_integration_quota(request, client_id, req.model_dump(mode="json"))
    if previous:
        return previous
    # 2. Continúa con tu lógica habitual de crear la orden...
    order_id = str(uuid.uuid4())
    capture_policy = authorize_evaluation(capture_policy, request, order_id=order_id)
    order_doc = {
        "order_id": order_id,
        "text": req.text,
        "client_id": client_id, # 🔑 Guardar el client_id para luego
        "created_by_username": created_by_username(request),
        **({"org_id": request.state.s03_org_id} if S03_ENABLED else {}),
        **({"integration_id": request.state.s03_integration_id}
           if S03_ENABLED and hasattr(request.state, "s03_integration_id") else {}),
        "evaluation": capture_policy.model_dump(mode="json"),
        "idempotency_key": quota_payload["operation_id"],
        "quota_operation_id": quota_payload["operation_id"],
        "status": "CREATED",
        "validation_mode": validation_mode.value,
        "validation_deadline_minutes": deadline_minutes,
        "source_url": req.source_url,
        "source_domain": req.source_domain,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    try:
        await save_order_doc(order_doc)
    except Exception:
        await finish_order_quota(request, client_id, quota_payload, "release")
        raise
    logger.info(f"[{order_id}] Order saved in MongoDB, status=PENDING")

    # LIGHT y BLOCKCHAIN comparten la solicitud/respuesta de aserciones por Kafka.
    sent = False
    try:
        validation_mode = normalize_validation_mode(req.validation_mode)
        msg = GenerateAssertionsRequest(
            evaluation=capture_policy,
            action="generate_assertions",
            order_id=order_id,
            payload={
                "text": req.text,
                "evaluation": capture_policy,
                "validation_mode": validation_mode,
                "source_url": req.source_url,
                "source_domain": req.source_domain,
            }
        )
        await producer.send_and_wait(TOPIC_REQUESTS_GENERATE, msg.model_dump_json().encode("utf-8"))
        sent = True
        logger.info(f"[{order_id}] Published generate_assertions to Kafka topic {TOPIC_REQUESTS_GENERATE}")
        await log_event(order_id, msg.action, TOPIC_REQUESTS_GENERATE, msg.payload.model_dump(mode="json"))
    except Exception as e:
        if not sent:
            closed = await orders_collection.update_one(
                {"order_id": order_id, "status": "CREATED"},
                {"$set": {"status": "ASSERTIONS_NOT_AVAILABLE", "closure_reason": "KAFKA_PUBLICATION_FAILED",
                          "closed_at": datetime.now(timezone.utc).isoformat()}},
            )
            # A response may have already advanced the order during an ambiguous ACK.
            sent = not closed.modified_count
        await finish_order_quota(request, client_id, quota_payload, "consume" if sent else "release")
        logger.exception(f"[{order_id}] Error validando generate_assertions request: {e}")
        raise HTTPException(status_code=500, detail="Internal validation error")

    await finish_order_quota(request, client_id, quota_payload, "consume")

    await orders_collection.update_one(
        {"order_id": order_id, "status": "CREATED"},
        {"$set": {"status": "ASSERTIONS_REQUESTED"}},
    )
    return {"order_id": order_id, "status": "ASSERTIONS_REQUESTED", "validation_mode": normalize_validation_mode(req.validation_mode).value,
            "validation_deadline_minutes": deadline_minutes, "evaluation": capture_policy.model_dump(mode="json")}

@app.post("/publishWithAssertions", status_code=202)
async def publish_with_assertions(req: PublishWithAssertionsRequest, client_id: str, request: Request):
    validation_mode = require_available_validation_mode(req.validation_mode)
    deadline_minutes = validation_deadline_minutes(request)
    capture_policy = authorize_evaluation(req.evaluation, request)
    if (S03_ENABLED and request.state.s03_call.actor_type == "integration"
            and validation_mode == ValidationMode.BLOCKCHAIN):
        raise HTTPException(status_code=503, detail="Integration blockchain validation unavailable")
    quota_payload, previous = await reserve_order_integration_quota(request, client_id, req.model_dump(mode="json"))
    if previous:
        return previous
    try:
        if validation_mode == ValidationMode.BLOCKCHAIN:
            quotas = await fetch_client_quotas(
                client_id, user_token=request.headers.get(USER_TOKEN_HEADER) if S03_ENABLED else None)
            consumed_val = quotas.get("consumed", {}).get("blockchain_validation", 0)
            limits_val = quotas.get("limits", {}).get("blockchain_validation", 0)
            if consumed_val + len(req.assertions) > limits_val:
                raise HTTPException(status_code=429, detail="Quota validations exceeded")
    except Exception:
        await finish_order_quota(request, client_id, quota_payload, "release")
        raise
    
    order_id = str(uuid.uuid4())
    capture_policy = authorize_evaluation(capture_policy, request, order_id=order_id)

    order_doc = {
        "order_id": order_id,
        "text": req.text,
        "assertions": [a.dict() for a in req.assertions],
        "client_id": client_id, # 🔑
        "created_by_username": created_by_username(request),
        **({"org_id": request.state.s03_org_id} if S03_ENABLED else {}),
        **({"integration_id": request.state.s03_integration_id}
           if S03_ENABLED and hasattr(request.state, "s03_integration_id") else {}),
        "evaluation": capture_policy.model_dump(mode="json"),
        "idempotency_key": quota_payload["operation_id"],
        "quota_operation_id": quota_payload["operation_id"],
        "status": "ASSERTIONS_REQUESTED",
        "validation_mode": validation_mode.value,
        "validation_deadline_minutes": deadline_minutes,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    try:
        await save_order_doc(order_doc)
    except Exception:
        await finish_order_quota(request, client_id, quota_payload, "release")
        raise
    logger.info(f"[{order_id}] Order saved in MongoDB with pre-generated assertions")

    # Publicar respuesta equivalente a la del generador; el consumidor bifurca por validation_mode.
    try:
        validation_mode = normalize_validation_mode(req.validation_mode)
        assertions_document = build_assertions_document_v2(
            text=req.text,
            assertions=[a.to_enriched() if hasattr(a, "to_enriched") else a for a in req.assertions],
            mode=validation_mode,
            provider="news-handler",
            source_url=req.source_url,
            source_domain=req.source_domain,
        )
        msg = AssertionsGeneratedResponse(
            evaluation=capture_policy,
            action="assertions_generated",
            order_id=order_id,
            payload={
                "assertions_document": assertions_document,
            }
        )

        await producer.send_and_wait(TOPIC_RESPONSES, msg.model_dump_json().encode("utf-8"))
        logger.info(f"[{order_id}] Published 'assertions_generated' to Kafka topic {TOPIC_RESPONSES}")
    except Exception as e:
        closed = await orders_collection.update_one(
            {"order_id": order_id, "status": "ASSERTIONS_REQUESTED"},
            {"$set": {"status": "ASSERTIONS_NOT_AVAILABLE", "closure_reason": "KAFKA_PUBLICATION_FAILED",
                      "closed_at": datetime.now(timezone.utc).isoformat()}},
        )
        await finish_order_quota(request, client_id, quota_payload, "release" if closed.modified_count else "consume")
        logger.exception(f"[{order_id}] Error validando assertions_generated message: {e}")
        raise HTTPException(status_code=500, detail="Internal validation error")

    await finish_order_quota(request, client_id, quota_payload, "consume")

    current = await get_order_doc(order_id)
    return {"order_id": order_id, "status": (current or {}).get("status", "ASSERTIONS_REQUESTED"), "validation_mode": normalize_validation_mode(req.validation_mode).value,
            "validation_deadline_minutes": deadline_minutes, "evaluation": capture_policy.model_dump(mode="json")}

@app.get("/internal/orders/{order_id}/execution")
async def order_execution(order_id: str, request: Request, assertion_id: str | None = None,
                          validator_id: str | None = None):
    """Return only whether a functional Kafka operation still needs execution."""
    validation = assertion_id is not None and validator_id is not None
    if S03_ENABLED:
        caller = request.state.s03_call.service
        required_caller = "assermetry-validator" if validation else "assermetry-generate"
        if caller != required_caller:
            raise HTTPException(status_code=403, detail="Invalid execution caller")
    if (assertion_id is None) != (validator_id is None):
        raise HTTPException(status_code=422, detail="Incomplete validation identity")
    order = await orders_collection.find_one(
        {"order_id": order_id}, {"status": 1, "validation_deadline_at": 1, "validators": 1, "validations": 1})
    if not order:
        return {"allowed": False}
    if not validation:
        return {"allowed": order.get("status") in {"CREATED", "ASSERTIONS_REQUESTED"}}
    deadline = order.get("validation_deadline_at")
    allowed = (order.get("status") == PENDING_STATUS
               and (not isinstance(deadline, datetime) or mongo_utc_datetime(deadline) > datetime.now(timezone.utc))
               and (assertion_id, validator_id) in missing_pairs(order))
    return {"allowed": allowed}


@app.get("/orders/{order_id}")
async def get_order(
    order_id: str,
    request: Request = None,
    include_evaluation: bool = False,
    client_id: str = Query(..., description="ID del cliente"), 
    admin: bool = Query(False, description="Indica si es administrador")
):
    order = await orders_collection.find_one({"order_id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.setdefault("created_by_username", None)

    # Validación: Si no es admin, el client_id de la orden debe coincidir con el consultado
    if not admin and order.get("client_id") != client_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this order")

    order_object_id = order.get("_id")
    created_at = order.get("created_at")
    if created_at is None and order_object_id is not None:
        created_at = order_object_id.generation_time
    try:
        order["created_at"] = normalize_api_timestamp(created_at)
        if order.get("updated_at") is not None:
            order["updated_at"] = normalize_api_timestamp(order["updated_at"])
        if isinstance(order.get("validation_deadline_at"), datetime):
            order["validation_deadline_at"] = mongo_utc_datetime(order["validation_deadline_at"]).isoformat()
    except ValueError as exc:
        logger.error("Order %s contains an invalid timestamp: %s", order_id, exc)
        raise HTTPException(status_code=500, detail="Order contains an invalid timestamp") from exc

    order["_id"] = str(order_object_id) if order_object_id is not None else None
    attach_validator_config_snapshots(order)
    await load_validator_type_weights()
    if not order.get("assertion_results") or (not order.get("consensus_snapshot") and order.get("status") == PENDING_STATUS):
        order["assertion_results"] = calculate_order_assertion_results(order)
    elif order.get("consensus_snapshot"):
        attach_consensus_detail_evidence(order)
    attach_assertion_assessments(order)
    if include_evaluation:
        if not may_read_evaluation(request):
            raise HTTPException(403, "Evaluation export is not authorized")
        if order.get("generation_evaluation_capture"):
            generation = hydrate_evaluation({"evaluation_capture": order["generation_evaluation_capture"]},
                                            order_id=order_id)
            order["generation_evaluation_capture"] = generation["evaluation_capture"]
            if "evaluation_trace" in generation:
                order["generation_evaluation_trace"] = generation["evaluation_trace"]
        for validations in (order.get("validations") or {}).values():
            for validator_id, validation in validations.items():
                validations[validator_id] = hydrate_evaluation(validation, order_id=order_id)
        return order
    return public_evaluation(order)

@app.get("/news/{order_id}/events", response_model=List[EventModel])
async def get_news_events(
    order_id: str, 
    client_id: str = Query(..., description="ID del cliente"), 
    admin: bool = Query(False, description="Indica si es administrador")
):
    # Validar primero la propiedad de la orden si no es administrador
    if not admin:
        order = await orders_collection.find_one({"order_id": order_id})
        if not order or order.get("client_id") != client_id:
            raise HTTPException(status_code=403, detail="Not authorized to access events for this order")

    cursor = events_collection.find({"order_id": order_id}, {"_id": 0})
    events = await cursor.to_list(length=100)

    if not events:
        raise HTTPException(status_code=404, detail="No hay eventos para esta noticia")

    try:
        for event in events:
            event["timestamp"] = normalize_api_timestamp(event.get("timestamp"))
    except ValueError as exc:
        logger.error("Order %s contains an event with an invalid timestamp: %s", order_id, exc)
        raise HTTPException(status_code=500, detail="Event contains an invalid timestamp") from exc

    return public_evaluation(events)

@app.get("/news")
async def list_news(
    client_id: str = Query(..., description="ID del cliente"), 
    admin: bool = Query(False, description="Indica si es administrador")
):
    # Si es admin no filtramos por client_id, si no lo es, añadimos el filtro a la query
    query = {} if admin else {"client_id": client_id}
    

    cursor = orders_collection.find(query, {
        "_id": 1, "order_id": 1, "status": 1, "hash_text": 1,
        "client_id": 1, "created_by_username": 1, "text": 1,
    })
    news_list = await cursor.to_list(length=1000)

    if not news_list:
        return []

    for news in news_list:
        oid = ObjectId(news["_id"])
        news["created_at"] = oid.generation_time.isoformat()
        news.setdefault("created_by_username", None)
        text = news.pop("text", "")
        news["text_preview"] = str(text or "")[:100]
        del news["_id"]

    return news_list


@app.get("/validators/cache")
async def list_validators_cache(
    recover_ipfs: bool = Query(True, description="Refresh from blockchain/news-chain before returning cache")
):
    """New list validators cache endpoint that gets blockchain validators and recovers IPFS data."""
    if recover_ipfs and BLOCKCHAIN_ENABLED:
        await load_validators_cache_from_chain()
    validators = [validator_summary_for_ui(v) for v in validators_cache.values()]
    return {"validators": validators}


@app.get("/validators/cache/{validator_hash}")
async def get_validator_cache(validator_hash: str):
    validator = get_cached_validator_config(validator_hash)
    if not validator and BLOCKCHAIN_ENABLED:
        await load_validators_cache_from_chain()
        validator = get_cached_validator_config(validator_hash)
    if not validator:
        raise HTTPException(status_code=404, detail="Validator not found in cache")
    return await enrich_validator_for_ui(validator)


@app.get("/validators/cache/{validator_hash}/validations")
async def get_validator_with_validations_cache(
    validator_hash: str,
    provider: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
    include_validations: bool = Query(False, description="Optional parameter, default no, to recover validations made"),
    include_order_link: bool = Query(False, description="Optional parameter, default no, to include order_id link information"),
    client_id: str = Query(..., min_length=1, description="Identidad efectiva transmitida por Gateway"),
):
    # Internal endpoint: Gateway supplies the verified identity. Missing scope
    # must never turn into a global query, even when details are not requested.
    if not client_id.strip():
        raise HTTPException(status_code=400, detail="Identidad del cliente vacía")
    validator = get_cached_validator_config(validator_hash)
    if not validator and BLOCKCHAIN_ENABLED:
        await load_validators_cache_from_chain()
        validator = get_cached_validator_config(validator_hash)
    if not validator:
        raise HTTPException(status_code=404, detail="Validator not found in cache")
    allowed_orders = await orders_collection.distinct("order_id", {"client_id": client_id})
    validator = await enrich_validator_for_ui(validator, allowed_orders)

    config = validator.get("config") or {}
    if provider and str(config.get("provider", "")).lower() != provider.lower():
        raise HTTPException(status_code=404, detail="Validator provider does not match filter")
    if model and str(config.get("model", "")).lower() != model.lower():
        raise HTTPException(status_code=404, detail="Validator model does not match filter")

    validations = []
    if include_validations:
        query = {"idValidator": validator_hash, "order_id": {"$in": allowed_orders}}
        cursor = validations_collection.find(query, {"_id": 0}).sort("timestamp", -1)
        validations = await cursor.to_list(length=1000)
        if include_order_link:
            for item in validations:
                item["order_link"] = f"/orders/{item.get('order_id')}" if item.get("order_id") else None
        order_ids = list({item.get("order_id") for item in validations if item.get("order_id")})
        orders_by_id = {}
        if order_ids:
            orders_cursor = orders_collection.find(
                {"order_id": {"$in": order_ids}, "client_id": client_id},
                {"_id": 0, "order_id": 1, "text": 1, "assertions": 1, "validators": 1}
            )
            async for order in orders_cursor:
                orders_by_id[order.get("order_id")] = order
        for item in validations:
            order = orders_by_id.get(item.get("order_id"), {})
            assertion_id = str(item.get("idAssertion", ""))
            assertion = next(
                (
                    a for a in order.get("assertions", [])
                    if str(a.get("idAssertion")) == assertion_id
                ),
                None
            )
            validator_assertion = next(
                (
                    a for a in order.get("validators", [])
                    if str(a.get("idAssertion")) == assertion_id
                ),
                None
            )
            item["assertion_text"] = (
                (assertion or {}).get("text")
                or (validator_assertion or {}).get("text")
                or (item.get("payload") or {}).get("assertion_text")
                or (item.get("payload") or {}).get("text")
                or ""
            )
            item["categoryId"] = (
                (assertion or {}).get("categoryId")
                or (validator_assertion or {}).get("categoryId")
            )
            order_text = order.get("text", "")
            if isinstance(order_text, dict):
                order_text = order_text.get("text", "")
            item["order_text"] = order_text or ""

    return {
        "validator": validator_hash,
        "ipfs_hash": validator.get("ipfs_hash"),
        "config": config,
        "categories": validator.get("categories", []),
        "stats": validator.get("stats", {}),
        "validations": validations,
    }


@app.post("/find-order-by-text")
async def find_order_by_text(request: PublishRequest, http_request: Request):
    global orders_collection
    try:
        if not request.text:
            raise HTTPException(status_code=400, detail="El campo 'text' no puede estar vacío.")

        mh = hash_text_to_multihash(request.text)
        digest_hex = mh.digest

        logger.info(f"🧮 Buscando órdenes con hash_text={digest_hex}")

        owner_filter = {}
        if S03_ENABLED:
            if hasattr(http_request.state, "s03_integration_id"):
                owner_filter = {"org_id": {"$in": list(http_request.state.s03_org_ids)},
                                "integration_id": http_request.state.s03_integration_id}
            else:
                owner_filter = {"$or": [
                    {"org_id": {"$in": list(http_request.state.s03_org_ids)}},
                    {"org_id": {"$exists": False}, "client_id": {"$in": list(http_request.state.s03_client_ids)}},
                ]}
        cursor = orders_collection.find(
            {"hash_text": digest_hex, **owner_filter},
            {"_id": 1, "order_id": 1, "status": 1, "hash_text": 1}
        )
        docs = await cursor.to_list(length=1000)

        if not docs:
            logger.warning("❌ No se encontró ninguna orden con ese hash_text.digest")
            raise HTTPException(status_code=404, detail="No se encontró ninguna orden con ese hash.")

        for doc in docs:
            oid = ObjectId(doc["_id"])
            doc["created_at"] = oid.generation_time.isoformat()
            del doc["_id"]

        logger.info(f"✅ {len(docs)} coincidencia(s) encontrada(s).")
        return docs

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error en find_order_by_text: {e}")
        raise HTTPException(status_code=500, detail=str(e))




def _is_supported_import_content_type(content_type: str) -> bool:
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    return media_type in {
        "",
        "text/html",
        "text/plain",
        "application/xhtml+xml",
        "application/xml",
        "text/xml",
    }


def fetch_public_url_text(raw_url: str) -> Tuple[str, str]:
    headers = {"User-Agent": IMPORT_URL_USER_AGENT, "Accept": "text/html,text/plain,application/xhtml+xml;q=0.9,*/*;q=0.1"}
    try:
        response = public_fetch_sync(raw_url, FetchPolicy(
            ports=(80, 443), max_redirects=IMPORT_URL_MAX_REDIRECTS,
            max_attempts=IMPORT_URL_RETRIES + 1,
            timeout_seconds=IMPORT_URL_TIMEOUT_SECONDS,
            connect_timeout_seconds=min(10.0, IMPORT_URL_TIMEOUT_SECONDS),
            max_bytes=IMPORT_URL_MAX_BYTES,
            retry_delay_seconds=0.5,
        ), headers)
    except PublicFetchError as exc:
        if exc.code == "TOO_LARGE":
            raise HTTPException(status_code=413, detail="La página supera el tamaño máximo permitido.") from None
        if exc.code == "TIME_BUDGET":
            raise HTTPException(status_code=504, detail="Tiempo de espera agotado al acceder a la URL.") from None
        if exc.code in {"INVALID_URL", "UNSAFE_TARGET", "UNSAFE_PORT", "REDIRECT_LOOP",
                        "REDIRECT_LIMIT_EXCEEDED", "REDIRECT_HTTPS_DOWNGRADE"}:
            raise HTTPException(status_code=400, detail="La URL apunta a un destino no permitido.") from None
        raise HTTPException(status_code=502, detail="No se pudo acceder a la URL.") from None
    if response.status != 200:
        raise HTTPException(status_code=response.status if 400 <= response.status < 600 else 502,
                            detail="No se pudo acceder a la URL.")
    content_type = response.headers.get("Content-Type", "")
    if not _is_supported_import_content_type(content_type):
        raise HTTPException(status_code=415, detail="La URL no devuelve contenido HTML/texto soportado.")
    charset = response.headers.get("Content-Type", "").partition("charset=")[2].split(";")[0].strip() or "utf-8"
    try:
        html = response.body.decode(charset, errors="replace")
    except LookupError:
        html = response.body.decode("utf-8", errors="replace")
    return response.url, html


@app.post(
    "/extract_text_from_url",
    response_model=ExtractedTextResponse,
    summary="Extrae el texto principal de una URL de noticia"
)
def extract_text_from_url(request: ExtractTextRequest):
    """
    Recupera una página web, elimina contenido no esencial (anuncios, menús) 
    y retorna el título y el texto del artículo principal usando Readability.
    """
    from readability import Document
    
    url = str(request.url)
    
    try:
        fetched_url, html = fetch_public_url_text(url)
        
        doc = Document(html)
        title = (doc.title() or "").strip()
        main_content_html = doc.summary() or ""
        clean_text = ""

        if main_content_html:
            root = lxml.html.fromstring(main_content_html)
            clean_text = root.text_content().strip()

        if not clean_text:
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
                tag.decompose()

            title = title or (soup.title.get_text(" ", strip=True) if soup.title else "")
            candidates = soup.find_all(["article", "main"]) or [soup.body or soup]
            paragraphs = []
            for candidate in candidates:
                paragraphs.extend(
                    p.get_text(" ", strip=True)
                    for p in candidate.find_all(["p", "h1", "h2", "li"])
                )
            clean_text = "\n".join(line for line in paragraphs if len(line) > 40)

        lines = [re.sub(r"\s+", " ", line).strip() for line in clean_text.splitlines() if line.strip()]
        final_clean_text = "\n".join(dict.fromkeys(lines))

        if len(final_clean_text) < 80:
            raise ValueError("No se pudo extraer suficiente texto útil de la URL.")

        return ExtractedTextResponse(url=fetched_url, title=title or fetched_url, text=final_clean_text)

    except HTTPException:
        raise

    except ValueError as e:
        logger.warning(f"Error de extracción para {url}: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    
    except Exception as e:
        logger.error(f"Error inesperado al procesar {url}: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")

@app.get("/checkOrderConsistency/{order_id}")
async def check_order_consistency(
    order_id: str,
    client_id: str = Query(..., description="ID del cliente"), 
    admin: bool = Query(False, description="Indica si es administrador")
):
    """Orquesta las pruebas de consistencia Order -> IPFS -> Blockchain."""
    # 1. Recuperar la orden para validación
    order = await orders_collection.find_one({"order_id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # 2. Validar propiedad de la orden si no es admin
    if not admin and order.get("client_id") != client_id:
        raise HTTPException(status_code=403, detail="Not authorized to access this order")
    if normalize_validation_mode(order.get("validation_mode")) == ValidationMode.LIGHT:
        raise HTTPException(status_code=409, detail="Integrity check is available only for BLOCKCHAIN orders")
    logger.info(f"Iniciando checkOrderConsistency para OrderID: {order_id}")
    all_results: List[ConsistencyCheckResult] = []
    order_data = None
    ipfs_content = None
    post_data = None
    
    async with httpx.AsyncClient(timeout=15.0) as client:
        # 1. Chequeo de Order (Base)
        order_results, order_data = await _check_order_retrieval( order_id)
        all_results.extend(order_results)
        
        if not order_data:
            logger.error(f"Fallo crítico: No se pudo recuperar la Order {order_id}. Deteniendo.")
            return all_results

        # 2. Chequeo de IPFS vs Order
        ipfs_results, ipfs_content = await _check_ipfs_consistency(client, order_data)
        all_results.extend(ipfs_results)
        
        # 3. Chequeo de Blockchain vs Order (General)
        blockchain_results, post_data = await _check_blockchain_consistency(client, order_data)
        all_results.extend(blockchain_results)
        
        if not post_data:
            logger.error(f"Fallo crítico: No se pudo recuperar el Post de Blockchain. Deteniendo chequeos detallados.")
            return all_results
            
        # 4. Chequeo de Assertions (Detalles de las Aserciones)
        assertion_detail_results = _check_assertion_details_consistency(order_data, post_data)
        all_results.extend(assertion_detail_results)

        # 5. Chequeo de Validations (Detalles de las Validaciones)
        validation_detail_results = _check_validation_details_consistency(order_data, post_data)
        all_results.extend(validation_detail_results)

    logger.info(f"checkOrderConsistency para OrderID: {order_id} finalizado. {len(all_results)} tests ejecutados.")
    return all_results





# =========================================================
# Startup / Shutdown
# =========================================================
@app.on_event("startup")
async def startup_event():
    global producer, consumer, mongo_client, db, orders_collection, events_collection, validations_collection, config_collection, validator_registry_collection, validators_cache, deadline_task

    # MongoDB
    mongo_client = AsyncIOMotorClient(MONGO_URI)
    db = mongo_client[MONGO_DBNAME]
    orders_collection = db[MONGO_COLLECTION]
    events_collection = db[MONGO_EVENTS_COLLECTION]
    validations_collection = db[MONGO_VALIDATIONS_COLLECTION]
    config_collection = db[MONGO_CONFIG_COLLECTION]
    validator_registry_collection = db[MONGO_VALIDATOR_REGISTRY_COLLECTION]
    logger.info(f"MongoDB connected at {MONGO_COLLECTION}")

    # Crear índices útiles
    try:
        await events_collection.create_index([("order_id", 1)])
        await events_collection.create_index([("action", 1)])
        await events_collection.create_index([("event_key", 1)], unique=True, sparse=True)
        await orders_collection.create_index([("status", 1), ("validation_deadline_at", 1)])
        await orders_collection.create_index([("status", 1), ("closure_event_recorded", 1)])
        await validations_collection.create_index([("order_id", 1)])
        await validations_collection.create_index([("idValidator", 1)])
        await validations_collection.create_index([("idValidator", 1), ("order_id", 1)])
        await validations_collection.create_index([("order_id", 1), ("idAssertion", 1), ("idValidator", 1)], unique=True)
        if S03_ENABLED:
            await db["s03_memberships"].create_index([("issuer", 1), ("subject", 1), ("org_id", 1)], unique=True)
            await orders_collection.create_index(
                [("integration_id", 1), ("idempotency_key", 1)], unique=True,
                partialFilterExpression={"integration_id": {"$exists": True},
                                         "idempotency_key": {"$exists": True}})
        logger.info("MongoDB indexes for events and validations ensured")
    except Exception as e:
        logger.warning(f"Could not create indexes: {e}")

    await load_validator_type_weights()
    await load_validators_cache_from_registry()
    if BLOCKCHAIN_ENABLED:
        await load_validators_cache_from_chain()

    # Kafka producer
    producer = AIOKafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        max_request_size=KAFKA_MAX_MESSAGE_BYTES,
        **kafka_security_kwargs()
    )
    await producer.start()
    logger.info("Kafka producer started")

    # Consumer lanzado en background
    app.state.kafka_consumer_task = asyncio.create_task(supervise_consumer(consume_responses_loop))
    logger.info("Background consumer task started")
    deadline_task = asyncio.create_task(reconcile_validation_deadlines())
    logger.info("Validation deadline reconciler started")

@app.on_event("shutdown")
async def shutdown_event():
    global producer, consumer, mongo_client, deadline_task
    task = getattr(app.state, "kafka_consumer_task", None)
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    if deadline_task:
        deadline_task.cancel()
        try:
            await deadline_task
        except asyncio.CancelledError:
            pass
    if producer:
        await producer.stop()
    if consumer:
        await consumer.stop()
    if mongo_client:
        mongo_client.close()
    logger.info("Shutdown complete")


if S03_ENABLED:
    _s03 = settings_from_env()
    InternalSecurity(
        app, audience=_s03["S03_AUDIENCE"], issuer=_s03["KEYCLOAK_ISSUER_URL"],
        jwks_url=_s03["KEYCLOAK_JWKS_URL"], policy_file=_s03["S03_POLICY_FILE"],
        user_clients=frozenset(_s03["S03_USER_CLIENTS"].split(",")),
        ca_file=_s03["S03_CA_FILE"] or None, owner_check=s03_owner_check,
    ).install()
