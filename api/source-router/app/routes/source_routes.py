from typing import Annotated
import asyncio
import logging
import os
from common.utils.evaluation_context import evaluation_context, request_evaluation_policy, evaluation_order_scope
from common.utils.evaluation_projection import project_evaluation

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from common.security.engine import require_internal_route
from common.search.errors import SearchConfigurationError, SearchProviderError

from ..models import ResolveRouteRequest, ResolveRouteResponse, StoredRouteResponse
from ..repository import utc_now
from ..query_builder import build_discovery_queries
from ..signatures import build_route_signature, route_key

router = APIRouter(prefix="/routes", tags=["source-routes"])


def service(request: Request):
    return request.app.state.source_router_service


@router.post("/resolve", response_model=ResolveRouteResponse, response_model_exclude_none=True,
             dependencies=[Depends(require_internal_route)])
async def resolve_route(payload: ResolveRouteRequest, source_router=Depends(service), request: Request = None):
    cold, run_id = evaluation_context(request)
    trace = {} if run_id else None
    budget = max(1.0, float(os.getenv("SOURCE_ROUTER_REQUEST_BUDGET_SECONDS", "120")))
    deadline = None
    try:
        async with asyncio.timeout(budget) as deadline:
            if run_id:
                response = await source_router.resolve(payload, force_refresh=cold, evaluation_trace=trace)
            else:
                response = await source_router.resolve(payload, force_refresh=cold)
    except TimeoutError as exc:
        if deadline is None or not deadline.expired():
            raise
        logging.getLogger(__name__).warning("Source Router request budget exhausted route_key=%s", route_key(build_route_signature(payload)))
        raise HTTPException(status_code=504, detail={"code": "SOURCE_ROUTER_TIMEOUT", "message": "Source Router request budget exhausted"}) from exc
    except SearchProviderError as exc:
        status_code = 503 if exc.status_code in {408, 429, 500, 502, 503, 504} or exc.error_code in {
            "RATE_LIMIT_WAIT_TIMEOUT", "PROVIDER_TIMEOUT", "PROVIDER_NETWORK_ERROR",
            "PROVIDER_TRANSPORT_ERROR", "PROVIDER_UNAVAILABLE",
        } else 502
        raise HTTPException(
            status_code=status_code,
            detail={
                "code": exc.error_code or "SEARCH_PROVIDER_FAILED",
                "message": "Source discovery provider failed",
                "provider": exc.provider,
            },
        ) from exc
    except SearchConfigurationError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "SEARCH_PROVIDER_CONFIGURATION_ERROR",
                "message": "Source discovery provider is not configured",
            },
        ) from exc
    if run_id:
        planned = build_discovery_queries(build_route_signature(payload), payload)
        executed = {item["query"]: item for item in trace.get("query_execution", [])}
        response.evaluation_trace = {
            **trace,
            "run_id": run_id,
            "decision_source": "cached_route" if response.route_state == "FRESH" else
                               "stale_route" if response.stale_route_used else "recomputed_or_missing",
            "cache_hit": response.route_state == "FRESH" or response.stale_route_used,
            "planned_queries": [{"query": query, "executed": query in executed,
                                 "status": executed[query]["status"] if query in executed else "NOT_EXECUTED"}
                                for query in planned],
            "execution_detail": "CAPTURED" if trace.get("query_execution") else "NOT_EXECUTED_CACHE"
                                if response.route_state == "FRESH" else "NOT_EXECUTED",
            "diagnostics_origin": trace.get("diagnostics_origin") or
                                  ("stored_route" if response.route_state == "FRESH" else "current_resolution"),
            "discovered_domains": response.diagnostics.discovered_domains,
            "classified_domains": response.diagnostics.classified_domains,
            "rejected_domains": trace.get("rejected_domains") or [
                item.model_dump(mode="json") for item in response.diagnostics.rejected_domain_details
            ],
            "failed_domains": trace.get("failed_domains", response.diagnostics.failed_domains),
            "fallback_domains": trace.get("fallback_domains", response.diagnostics.fallback_domains),
            "selection": [{"domain": source.domain, "rank": source.rank,
                           "route_score": source.route_score, "reason": source.reason}
                          for source in response.sources],
        }
        logging.getLogger(__name__).info({"event": "evaluation.route", "run_id": run_id,
                                         "route_key": response.route_key, "route_state": response.route_state, "cold": cold})
    return ResolveRouteResponse(**project_evaluation(response.model_dump(mode="json", exclude_none=True),
        request_evaluation_policy(request), stage="router", order_id=evaluation_order_scope(request, request_evaluation_policy(request)), validation_id=response.route_key))


def stored_response(route) -> StoredRouteResponse:
    state = "FRESH" if route.refresh_after > utc_now() else "STALE"
    return StoredRouteResponse(**route.model_dump(), route_state=state)


@router.get("", response_model=list[StoredRouteResponse], dependencies=[Depends(require_internal_route)])
async def list_routes(
    source_router=Depends(service), route_key: str | None = None, topic_code: str | None = None,
    evidence_kind: str | None = None, jurisdiction_key: str | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
):
    filters = {
        "route_key": route_key,
        "route_signature.topic_code": topic_code.upper() if topic_code else None,
        "route_signature.evidence_kind": evidence_kind.upper() if evidence_kind else None,
        "route_signature.jurisdiction_key": jurisdiction_key.upper() if jurisdiction_key else None,
    }
    routes = await source_router.repository.list(filters, limit)
    return [stored_response(route) for route in routes]


@router.get("/{route_key}", response_model=StoredRouteResponse, dependencies=[Depends(require_internal_route)])
async def get_route(route_key: str, source_router=Depends(service)):
    route = await source_router.repository.get(route_key)
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    return stored_response(route)
