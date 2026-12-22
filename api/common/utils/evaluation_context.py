"""Small opt-in evaluation controls for internal HTTP services."""

import os
from uuid import UUID
from common.models.evaluation import EvaluationContext, EvaluationLevel, evaluation_policy


def evaluation_context(request):
    policy = request_evaluation_policy(request)
    return policy.cache_mode == "COLD", str(policy.run_id) if policy.level != EvaluationLevel.OFF and policy.run_id else None


def request_evaluation_policy(request):
    if request is None:
        return require_evaluation_profile(EvaluationContext())
    from fastapi import HTTPException
    cold = request.headers.get("X-Evaluation-Cache", "WARM").upper() == "COLD"
    if cold and os.getenv("EVALUATION_ALLOW_COLD", "false").lower() != "true":
        raise HTTPException(403, "COLD evaluation requires EVALUATION_ALLOW_COLD=true in this service")
    value = request.headers.get("X-Evaluation-Run-ID")
    try:
        run_id = str(UUID(value)) if value else None
    except (ValueError, AttributeError):
        raise HTTPException(400, "X-Evaluation-Run-ID must be a UUID")
    # A run identity scopes an explicitly enabled capture; it never enables
    # capture by itself. Keep every omitted level on the safe default.
    level = request.headers.get("X-Evaluation-Level", "OFF")
    try:
        policy = EvaluationContext(schema_version=request.headers.get("X-Evaluation-Version", "evaluation-context-v1"),
                                   level=level, cache_mode="COLD" if cold else "WARM", run_id=run_id)
    except ValueError as exc:
        raise HTTPException(400, "Invalid evaluation policy") from exc
    return require_evaluation_profile(policy)


def require_evaluation_profile(policy):
    """Apply the same deployment policy at order ingress and internal services."""
    from fastapi import HTTPException
    if os.getenv("EVALUATION_POLICY_PROFILE", "desa").lower() == "prod" and (
            policy.level != EvaluationLevel.OFF or policy.cache_mode != "WARM"):
        raise HTTPException(403, "Production evaluation requires OFF/WARM")
    return policy


def evaluation_headers(context):
    policy = require_evaluation_profile(evaluation_policy(context))
    headers = {"X-Evaluation-Level": policy.level.value, "X-Evaluation-Version": policy.schema_version,
               "X-Evaluation-Cache": policy.cache_mode}
    if policy.run_id:
        headers["X-Evaluation-Run-ID"] = str(policy.run_id)
    return headers


def evaluation_order_scope(request, policy):
    value = request.headers.get("X-Evaluation-Order-ID") if request is not None else None
    if value:
        from fastapi import HTTPException
        try:
            return str(UUID(value))
        except ValueError as exc:
            raise HTTPException(400, "Invalid evaluation order identity") from exc
    return str(policy.run_id) if policy.run_id else None


def authorize_evaluation(context, request, *, order_id=None):
    """Use existing server identity; capture is never authorized by a header."""
    from fastapi import HTTPException
    from common.utils.evaluation_artifacts import artifact_root
    policy = require_evaluation_profile(evaluation_policy(context))
    if policy.level != EvaluationLevel.OFF or policy.cache_mode == "COLD":
        if not may_read_evaluation(request):
            raise HTTPException(403, "Evaluation capture is not authorized")
    if policy.cache_mode == "COLD" and os.getenv("EVALUATION_ALLOW_COLD", "false").lower() != "true":
        raise HTTPException(403, "COLD evaluation is unavailable")
    if policy.level == EvaluationLevel.FULL:
        try:
            artifact_root()
        except ValueError as exc:
            raise HTTPException(503, "FULL evaluation storage is unavailable") from exc
    if policy.level != EvaluationLevel.OFF and not policy.run_id and order_id:
        policy = policy.model_copy(update={"run_id": UUID(order_id)})
    return policy


def may_read_evaluation(request):
    call = getattr(getattr(request, "state", None), "s03_call", None)
    actor = getattr(call, "actor_type", None)
    allowed = set(filter(None, os.getenv("EVALUATION_ALLOWED_INTEGRATIONS", "").split(",")))
    return (actor == "human" and "trust-admin" in getattr(call, "user_roles", ())) or (
        actor == "integration" and getattr(call, "integration_id", None) in allowed)
