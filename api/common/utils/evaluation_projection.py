"""One projection engine for HTTP handoffs, Kafka and ordinary persistence.

Functional evidence and grounding are never recursively filtered. Only explicit
observation slots are extracted; projecting an already projected value is safe.
"""
from copy import deepcopy

from common.models.evaluation import EvaluationLevel, evaluation_policy
from common.utils.evaluation_artifacts import canonical_bytes, save_artifact

SUMMARY_BYTES = 32 * 1024
FULL_INLINE_BYTES = 64 * 1024
OBSERVATIONS = ("evaluation_trace", "evaluation_citation_trace", "provider_trace",
                "retrieval_summary", "request_recovery")
SOURCE_OBSERVATIONS = ("evaluation_chunks", "chunks_metadata", "fetch_retry_trace")


def _summary(value):
    """No unbounded strings or arrays; absent measurements remain absent."""
    if isinstance(value, dict):
        result = {}
        for key in sorted(value)[:64]:
            item = value[key]
            if isinstance(item, list):
                result[key + "_count"] = len(item)
            elif isinstance(item, (bool, int, float)) or item is None:
                result[key] = item
            elif isinstance(item, str) and len(item) <= 128 and (
                key.endswith(("hash", "status", "reason", "code", "version"))
                or key in {"provider", "model", "stop_reason", "chunk_detail", "capture_status"}
            ):
                result[key] = item
            elif isinstance(item, dict):
                result[key] = _summary(item)
        return result
    return {"items_count": len(value)} if isinstance(value, list) else {}


def project_evaluation(value, context=None, *, stage="validation", order_id=None, validation_id=None):
    policy = evaluation_policy(context)
    result = deepcopy(value)
    observations = {}
    previous = result.pop("evaluation_capture", None)
    for key in OBSERVATIONS:
        item = result.pop(key, None)
        if item is not None:
            observations[key] = item
    # validator_input is a redundant evaluation copy, not the functional input.
    item = result.pop("validator_input", None)
    if item is not None:
        observations["validator_input"] = item
    for index, source in enumerate(result.get("evidences") or []):
        detail = {key: source.pop(key) for key in SOURCE_OBSERVATIONS if key in source}
        if detail:
            observations.setdefault("sources", []).append({"source_id": source.get("source_id"),
                                                           "source_index": index, **detail})
    route = result.get("route")
    if isinstance(route, dict):
        result["route"] = project_evaluation(route, policy, stage="router", order_id=order_id,
                                              validation_id=validation_id)
    retrieval = result.get("evidence_search_response")
    if isinstance(retrieval, dict):
        result["evidence_search_response"] = project_evaluation(
            retrieval, policy, stage="retrieval", order_id=order_id, validation_id=validation_id)
    manifest = {"schema_version": "evaluation-capture-v1", "requested_level": policy.level.value,
                "capture_status": "NOT_CAPTURED", "reason": "DISABLED", "stage": stage,
                "limits_profile": policy.limits_profile}
    if policy.level != EvaluationLevel.OFF:
        if not observations and previous and previous.get("requested_level") == policy.level.value:
            result["evaluation_capture"] = previous
            return result
        manifest.update(capture_status="COMPLETE" if observations else "NOT_CAPTURED",
                        reason=None if observations else "NOT_RECORDED")
        if observations:
            summary = _summary(observations)
            if previous and previous.get("requested_level") == policy.level.value:
                summary = {**(previous.get("summary") or {}), **summary}
                if previous.get("capture_status") == "TRUNCATED":
                    manifest.update(capture_status="TRUNCATED", reason=previous.get("reason"))
                if previous.get("artifact_refs"):
                    manifest["artifact_refs"] = list(previous["artifact_refs"])
            if len(canonical_bytes(summary)) > SUMMARY_BYTES:
                summary = {"observation_groups_count": len(observations)}
                manifest.update(capture_status="TRUNCATED", reason="SUMMARY_BYTE_BUDGET")
            manifest["summary"] = summary
            if policy.level == EvaluationLevel.FULL:
                try:
                    reference = save_artifact(observations, order_id=order_id or policy.run_id,
                                              validation_id=validation_id or stage, stage=stage)
                    references = manifest.setdefault("artifact_refs", [])
                    if not any(item["artifact_id"] == reference["artifact_id"] for item in references):
                        references.append(reference)
                    detail = (observations.get("evaluation_trace") or {}).get("chunk_detail")
                    if detail and detail.startswith("NOT_RECORDED"):
                        manifest.update(capture_status="TRUNCATED", reason=detail)
                except (OSError, ValueError):
                    # Capture failure is not a validation failure. Never leak a path.
                    manifest.update(capture_status="TRUNCATED", reason="ARTIFACT_UNAVAILABLE_OR_LIMIT",
                                    truncation={"policy": "whole-observation-v1",
                                                "original_bytes": len(canonical_bytes(observations)),
                                                "retained_detail_bytes": 0})
    result["evaluation_capture"] = manifest
    return result


def public_evaluation(value):
    """Remove evaluation detail from public nested records, preserve provenance.

    Only named evaluation slots are removed. A public capture marker deliberately
    carries no artifact identifiers, summaries, paths or private observations.
    """
    if isinstance(value, list):
        return [public_evaluation(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    hidden = set(OBSERVATIONS + SOURCE_OBSERVATIONS + ("validator_input", "generation_evaluation_trace"))
    for key, item in value.items():
        if key in {"evidence_validation", "evidence_used", "sources", "sources_declared"}:
            result[key] = deepcopy(item)
            continue
        if key in hidden:
            continue
        if key in {"evaluation_capture", "generation_evaluation_capture"} and isinstance(item, dict):
            result[key] = {field: item[field] for field in ("schema_version", "requested_level", "capture_status", "reason") if field in item}
        else:
            result[key] = public_evaluation(item)
    return result


def hydrate_evaluation(value, *, order_id):
    """Server/operator-only export; never synthesize an observation from evidence."""
    from common.utils.evaluation_artifacts import load_artifact
    result = deepcopy(value)
    capture = result.get("evaluation_capture") or {}
    unavailable = False
    for reference in capture.get("artifact_refs", []):
        try:
            detail = load_artifact(reference, order_id=order_id)
        except (OSError, ValueError, KeyError):
            unavailable = True
            continue
        sources = detail.pop("sources", [])
        for source in sources:
            index = source.pop("source_index")
            sid = source.pop("source_id")
            evidences = result.get("evidences") or []
            if index < len(evidences) and evidences[index].get("source_id") == sid:
                evidences[index].update(source)
        result.update(detail)
    if capture.get("artifact_refs"):
        capture["artifact_availability"] = "UNAVAILABLE" if unavailable else "AVAILABLE"
    for key in ("route", "evidence_search_response"):
        if isinstance(result.get(key), dict):
            result[key] = hydrate_evaluation(result[key], order_id=order_id)
    return result


def project_message(message, context=None):
    result = deepcopy(message)
    payload = result.get("payload")
    if not isinstance(payload, dict):
        return result
    policy = evaluation_policy(context if context is not None else result.get("evaluation"))
    result["evaluation"] = policy.model_dump(mode="json")
    if result.get("action") not in {"light_validation_completed", "validation_completed",
                                    "assertions_generated", "assertions_not_generated"}:
        return result
    identity = ":".join(str(payload.get(key) or "") for key in
                        ("idAssertion", "validator_id", "idValidator"))
    result["payload"] = project_evaluation(payload, policy, order_id=result.get("order_id"),
                                           validation_id=identity, stage=result.get("action", "message"))
    return result
