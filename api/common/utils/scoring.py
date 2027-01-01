import math
from decimal import Decimal
from fractions import Fraction
from typing import Any, Callable, Dict, Optional

from common.utils.order_lifecycle import assigned_validators
from common.models.async_models import ValidatorType, get_validator_type_weight, normalize_validation_result


CONSENSUS_POLICY = {
    "version": "consensus-v2",
    "min_decisive_coverage": 0.5,
    "tie_epsilon": 1e-9,
}
WEIGHTS_POLICY_VERSION = "validator-weights-v1"


PHASE1_POLICY = {"version": "consensus-v3"}
PHASE1_CONFIG_ID = "validator_consensus_weights_v3"
LOCAL_WEIGHT_KEY = "RAG_EVIDENCE_VALIDATION_LOCAL"


def phase1_default_weights() -> dict:
    return {**{kind.name: 1.0 for kind in ValidatorType}, LOCAL_WEIGHT_KEY: 2.0}


def phase1_weights(configured=None) -> dict:
    weights = phase1_default_weights()
    for name, value in (configured or {}).items():
        if name not in weights or isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Invalid validator weight key: {name}")
        numeric = float(value)
        if not math.isfinite(numeric) or numeric <= 0:
            raise ValueError(f"Weight must be positive and finite: {name}")
        weights[name] = numeric
    return weights


def phase1_weight_snapshot(validator_config, weights):
    cfg = validator_config or {}
    config = cfg.get("config") or {}
    raw_kind = cfg.get("validator_type") or config.get("type")
    try:
        kind = ValidatorType(int(raw_kind)).name
    except (ValueError, TypeError):
        kind = str(raw_kind or "UNKNOWN")
    strategy = cfg.get("evidence_search_strategy") or config.get("evidence_search_strategy")
    strategy = getattr(strategy, "value", strategy)
    local = kind == ValidatorType.RAG_EVIDENCE_VALIDATION.name and strategy == "LOCAL"
    key = LOCAL_WEIGHT_KEY if local else kind
    weight = weights.get(key, 1.0)
    return {
        "validator_type": kind, "evidence_search_strategy": strategy,
        "validator_type_weight": weight, "effective_weight": weight,
        "reputation_at_validation": _safe_non_negative_number(cfg.get("reputation", 1.0)),
        "weights_policy_version": PHASE1_POLICY["version"], "legacy_dynamic_weight": False,
        "preselected_domains": local,
        "fallback_behaviour": cfg.get("fallback_behaviour") or config.get("fallback_behaviour") or "EXT_ONLY_OFFICIAL",
    }


def _safe_non_negative_number(value: Any, default: float = 0.0) -> float:
    """Return a finite, non-negative float without allowing corrupt weights to vote."""
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return numeric if math.isfinite(numeric) and numeric >= 0 else default


def validator_type_name(value: Any) -> str:
    try:
        return ValidatorType(int(value)).name
    except Exception:
        try:
            return ValidatorType[str(value)].name
        except Exception:
            return ValidatorType.LLM_MEMORY_VALIDATION.name


def _resolved_type_weight(validator_type: Any, validator_type_weights: Optional[dict]) -> float:
    name = validator_type_name(validator_type)
    if validator_type_weights:
        configured = validator_type_weights.get(name)
        if configured is None:
            configured = validator_type_weights.get(str(int(ValidatorType[name])))
        if configured is not None:
            return _safe_non_negative_number(configured)
    return _safe_non_negative_number(get_validator_type_weight(validator_type))


def validation_weight_snapshot(
    validator_config: Optional[dict],
    validator_type_weights: Optional[dict] = None,
) -> dict:
    """Freeze every input needed to reproduce a new validation's weight."""
    cfg = validator_config or {}
    config = cfg.get("config") or {}
    validator_type = cfg.get("validator_type") or config.get("type") or int(ValidatorType.LLM_MEMORY_VALIDATION)
    reputation = _safe_non_negative_number(cfg.get("reputation", 1.0))
    type_weight = _resolved_type_weight(validator_type, validator_type_weights)
    return {
        "validator_type": validator_type_name(validator_type),
        "validator_type_weight": type_weight,
        "reputation_at_validation": reputation,
        "effective_weight": _safe_non_negative_number(type_weight * reputation),
        "weights_policy_version": WEIGHTS_POLICY_VERSION,
        "legacy_dynamic_weight": False,
    }


def validation_weight_detail(
    validator: str,
    validation: dict,
    get_cached_validator_config: Optional[Callable[[str], Optional[dict]]] = None,
    validator_type_weights: Optional[dict] = None,
) -> dict:
    validation = validation or {}
    payload = validation.get("payload") or {}
    cfg = validation.get("validator_config") or payload.get("validator_config")
    if not cfg:
        cfg = (get_cached_validator_config(validator) if get_cached_validator_config else {}) or {}
    config = cfg.get("config") or {}

    snapshot_effective_present = "effective_weight" in validation or "effective_weight" in payload
    snapshot_type_weight_present = "validator_type_weight" in validation or "validator_type_weight" in payload
    snapshot_reputation_present = "reputation_at_validation" in validation or "reputation_at_validation" in payload
    validator_type = (
        validation.get("validator_type")
        or payload.get("validator_type")
        or cfg.get("validator_type")
        or config.get("type")
        or int(ValidatorType.LLM_MEMORY_VALIDATION)
    )

    if snapshot_effective_present:
        type_weight = _safe_non_negative_number(validation.get("validator_type_weight", payload.get("validator_type_weight")))
        reputation = _safe_non_negative_number(validation.get("reputation_at_validation", payload.get("reputation_at_validation")))
        effective_weight = _safe_non_negative_number(validation.get("effective_weight", payload.get("effective_weight")))
        legacy_dynamic_weight = False
    elif snapshot_type_weight_present and snapshot_reputation_present:
        type_weight = _safe_non_negative_number(validation.get("validator_type_weight", payload.get("validator_type_weight")))
        reputation = _safe_non_negative_number(validation.get("reputation_at_validation", payload.get("reputation_at_validation")))
        effective_weight = _safe_non_negative_number(type_weight * reputation)
        legacy_dynamic_weight = False
    else:
        # Historical records did not freeze the configured type weight. Keep the
        # former lookup as an explicit compatibility path.
        reputation = _safe_non_negative_number(cfg.get("reputation", 1.0))
        type_weight = _resolved_type_weight(validator_type, validator_type_weights)
        effective_weight = _safe_non_negative_number(type_weight * reputation)
        legacy_dynamic_weight = True

    result = normalize_validation_result(validation.get("approval", payload.get("approval")))
    return {
        "validator": validator,
        "validator_type": str(validator_type) if validation.get("weights_policy_version") == PHASE1_POLICY["version"] else validator_type_name(validator_type),
        "validator_type_weight": type_weight,
        "reputation": reputation,
        "reputation_at_validation": reputation,
        "effective_weight": effective_weight,
        "weights_policy_version": validation.get("weights_policy_version") or payload.get("weights_policy_version") or WEIGHTS_POLICY_VERSION,
        "legacy_dynamic_weight": legacy_dynamic_weight,
        "result": result,
        "evidence_search_strategy": validation.get("evidence_search_strategy", payload.get("evidence_search_strategy")),
        "preselected_domains": validation.get("preselected_domains", payload.get("preselected_domains", False)),
        "description": validation.get("text", ""),
        "sources": validation.get("sources") or payload.get("sources") or [],
        "sources_declared": validation.get("sources_declared") or payload.get("sources_declared") or [],
        "evidence_used": validation.get("evidence_used") or payload.get("evidence_used") or [],
        "evidence_validation": validation.get("evidence_validation") or payload.get("evidence_validation"),
    }


def _rounded_distribution(raw_weight: dict) -> dict:
    true_weight = raw_weight["TRUE"]
    false_weight = raw_weight["FALSE"]
    unknown_weight = raw_weight["UNKNOWN"]
    decisive_weight = true_weight + false_weight
    completed_weight = decisive_weight + unknown_weight
    return {
        "raw_weight": {key: round(value, 12) for key, value in raw_weight.items()},
        "decisive_share": {
            "TRUE": round(true_weight / decisive_weight, 12) if decisive_weight > 0 else 0.0,
            "FALSE": round(false_weight / decisive_weight, 12) if decisive_weight > 0 else 0.0,
        },
        "decisive_coverage": round(decisive_weight / completed_weight, 12) if completed_weight > 0 else 0.0,
        "abstention_share": round(unknown_weight / completed_weight, 12) if completed_weight > 0 else 0.0,
        "decision_margin": round(abs(true_weight - false_weight) / decisive_weight, 12) if decisive_weight > 0 else 0.0,
    }


def calculate_assertion_result(
    assertion_id: str,
    validators_obj: dict,
    get_cached_validator_config: Optional[Callable[[str], Optional[dict]]] = None,
    validator_type_weights: Optional[dict] = None,
    *, phase1: bool = False, expected_validators=None, provisional: bool = False,
) -> dict:
    responses = sorted((validators_obj or {}).items(), key=lambda item: str(item[0]))
    completed = [
        (validator, validation or {})
        for validator, validation in responses
        if (validation or {}).get("execution_status") == "COMPLETED"
    ]
    failed = [
        validator
        for validator, validation in responses
        if (validation or {}).get("execution_status") == "ERROR"
    ]
    details = [
        validation_weight_detail(validator, validation, get_cached_validator_config, validator_type_weights)
        for validator, validation in completed
    ]
    raw_weight = {"TRUE": 0.0, "FALSE": 0.0, "UNKNOWN": 0.0}
    for detail in details:
        result_name = detail["result"]
        raw_weight[result_name] = _safe_non_negative_number(
            raw_weight[result_name] + detail["effective_weight"],
            raw_weight[result_name],
        )

    if phase1:
        raw_weight = {
            result: float(sum((Decimal(str(detail["effective_weight"])) for detail in details
                               if detail["result"] == result), Decimal(0)))
            for result in raw_weight
        }
    distribution = _rounded_distribution(raw_weight)
    if phase1:
        distribution["raw_weight"] = raw_weight
    true_weight = raw_weight["TRUE"]
    false_weight = raw_weight["FALSE"]
    decisive_weight = true_weight + false_weight
    completed_weight = decisive_weight + raw_weight["UNKNOWN"]
    decisive_coverage = decisive_weight / completed_weight if completed_weight > 0 else 0.0

    if not details:
        reason_code = "ALL_VALIDATIONS_FAILED" if responses and len(failed) == len(responses) else "NO_COMPLETED_VALIDATIONS"
        verdict, decision_status = "UNKNOWN", "NO_VALID_RESPONSES"
    elif decisive_weight == 0:
        verdict, decision_status, reason_code = "UNKNOWN", "INSUFFICIENT_EVIDENCE", "NO_DECISIVE_VALIDATIONS"
    elif not phase1 and decisive_coverage <= CONSENSUS_POLICY["min_decisive_coverage"]:
        verdict, decision_status, reason_code = "UNKNOWN", "INSUFFICIENT_EVIDENCE", "DECISIVE_COVERAGE_TOO_LOW"
    elif (true_weight == false_weight if phase1 else abs(true_weight - false_weight) <= CONSENSUS_POLICY["tie_epsilon"]):
        verdict, decision_status, reason_code = "UNKNOWN", "NO_CONSENSUS", "TRUE_FALSE_WEIGHT_TIE"
    elif false_weight == 0 and true_weight > 0:
        verdict, decision_status, reason_code = "TRUE", "CONSENSUS", "ALL_DECISIVE_AGREE_TRUE"
    elif true_weight == 0 and false_weight > 0:
        verdict, decision_status, reason_code = "FALSE", "CONSENSUS", "ALL_DECISIVE_AGREE_FALSE"
    elif true_weight > false_weight:
        verdict, decision_status, reason_code = "TRUE", "WEIGHTED_MAJORITY", "TRUE_WEIGHT_EXCEEDS_FALSE_WEIGHT"
    else:
        verdict, decision_status, reason_code = "FALSE", "WEIGHTED_MAJORITY", "FALSE_WEIGHT_EXCEEDS_TRUE_WEIGHT"

    decisive_count = sum(detail["result"] in {"TRUE", "FALSE"} for detail in details)
    abstention_count = sum(detail["result"] == "UNKNOWN" for detail in details)
    winner = verdict if verdict in {"TRUE", "FALSE"} else None
    indicators = {}
    if phase1:
        decisive = [detail for detail in details if detail["result"] != "UNKNOWN"]
        selected = [detail for detail in details if detail["preselected_domains"]]
        expected = set(expected_validators or [])
        outstanding_count = len(expected - {str(validator) for validator, _ in responses})
        pending_count = outstanding_count if provisional else 0
        indicators = {
            "disagreement": true_weight > 0 and false_weight > 0,
            "preselected_disagreement": any(
                other["result"] != preferred["result"]
                for preferred in selected if preferred["result"] != "UNKNOWN"
                for other in decisive if other["validator"] != preferred["validator"]
            ),
            "preselected_unconfirmed": not any(detail["result"] != "UNKNOWN" for detail in selected),
            "unanimous": bool(details) and len(decisive) == len(details) and
                len({detail["result"] for detail in details}) == 1 and not failed and not outstanding_count,
            "pending_count": pending_count,
            "unanswered_count": outstanding_count if not provisional else 0,
            "provisional": provisional,
        }
    if phase1 and decision_status == "CONSENSUS" and not indicators["unanimous"]:
        decision_status = "WEIGHTED_MAJORITY"
        reason_code = "TRUE_WEIGHT_EXCEEDS_FALSE_WEIGHT" if verdict == "TRUE" else "FALSE_WEIGHT_EXCEEDS_TRUE_WEIGHT"
    policy = PHASE1_POLICY if phase1 else CONSENSUS_POLICY
    return {
        "assertion_id": assertion_id,
        "verdict": verdict,
        "decision_status": decision_status,
        "reason_code": reason_code,
        "distribution": distribution,
        "counts": {
            "responses": len(responses),
            "completed": len(details),
            "decisive": decisive_count,
            "abstentions": abstention_count,
            "errors": len(failed),
            **({"pending": indicators["pending_count"]} if phase1 else {}),
        },
        "consensus_policy": dict(policy),
        "consensus_policy_version": policy["version"],
        **({"indicators": indicators} if phase1 else {}),
        # Compatibility aliases. `scores` now contains raw weights, not the old
        # per-response normalized values. `winner` is null for every non-decision.
        "scores": distribution["raw_weight"],
        "winner": winner,
        "validations_count": len(details),
        "responses_count": len(responses),
        "errors_count": len(failed),
        "excluded_validators": failed,
        "legacy_dynamic_weight": any(detail["legacy_dynamic_weight"] for detail in details),
        "details": details,
    }


def order_consensus_provisional(order: dict) -> bool:
    return order.get("status") in {"CREATED", "ASSERTIONS_REQUESTED", "DOCUMENT_CREATED",
                                   "IPFS_PENDING", "IPFS_UPLOADED", "BLOCKCHAIN_REQUESTED", "VALIDATION_PENDING"}


def assigned_percentages(weights: dict) -> dict:
    """Allocate hundredths of a percent by largest remainder, in stable bucket order."""
    total = sum(weights.values())
    shares = {key: weight * 10000 / total for key, weight in weights.items()}
    units = {key: int(value) for key, value in shares.items()}
    ranked = sorted(shares, key=lambda key: shares[key] - units[key], reverse=True)
    for key in ranked[:10000 - sum(units.values())]:
        units[key] += 1
    return {key: value / 100 for key, value in units.items()}


def frozen_effective_weight(snapshot: dict, record: dict, detail: dict):
    payload = record.get("payload") or {}
    weight = snapshot.get("effective_weight", record.get("effective_weight", payload.get("effective_weight")))
    if record.get("fallback_weight_applied") is True:
        weight = record.get("effective_weight")
    if weight is None and detail.get("legacy_dynamic_weight") is False:
        weight = detail.get("effective_weight")
    if type(weight) in (int, float) and math.isfinite(weight) and weight >= 0:
        return weight
    return None


def assertion_assessment(result, assigned, validations, snapshots, provisional):
    verdict = result.get("verdict") or result.get("winner") or "UNKNOWN"
    details = {row["validator"]: row for row in result.get("details", [])}
    weights = dict.fromkeys(("TRUE", "FALSE", "UNKNOWN", "PENDING", "FAILED"), Fraction(0))
    roster_known = assigned is not None and (validations.keys() | details.keys()) <= assigned
    weights_known = roster_known
    failed = set(result.get("excluded_validators") or [])
    rows = []
    for validator in sorted(assigned or ()):
        record = validations.get(validator, {})
        detail = details.get(validator, {})
        frozen = snapshots.get(validator, {})
        payload = record.get("payload") or {}
        weight = frozen_effective_weight(frozen, record, detail)
        status = record.get("execution_status")
        if status == "ERROR" or validator in failed:
            vote = "ERROR"
        elif status == "COMPLETED" or detail:
            vote = detail.get("result") or normalize_validation_result(record.get("approval", payload.get("approval")))
        elif validator in validations and status != "PENDING":
            vote = "UNAVAILABLE"
        else:
            vote = "PENDING" if provisional else "UNANSWERED"
        bucket = "FAILED" if vote in {"ERROR", "UNANSWERED"} else vote
        if weight is not None and bucket in weights:
            weights[bucket] += Fraction(str(weight))
        else:
            weights_known = False
        rows.append({"validator": validator, "result": vote, "effective_weight": weight,
                     "validator_type": frozen.get("validator_type", detail.get("validator_type")),
                     "preselected_domains": frozen.get("preselected_domains", detail.get("preselected_domains", False))})

    completed = sum(row["result"] in {"TRUE", "FALSE", "UNKNOWN"} for row in rows)
    reported_completed = (result.get("counts") or {}).get("completed", result.get("validations_count"))
    if reported_completed is not None and reported_completed != completed:
        roster_known = weights_known = False
    unanimous = (verdict in {"TRUE", "FALSE"} and len(rows) > 1 and
                 all(row["result"] == verdict for row in rows) and
                 roster_known)
    grades = {"TRUE": "supported" if unanimous else "favourable",
              "FALSE": "refuted" if unanimous else "unfavourable"}
    total = sum(weights.values())
    coverage = (weights["TRUE"] + weights["FALSE"]) / total if weights_known and total else None
    return {
        "category": grades.get(verdict, "inconclusive"), "provisional": provisional,
        "assigned": len(rows) if assigned is not None else None, "completed": completed,
        "validators": rows, "unanimous": unanimous, "individual": roster_known and len(rows) == 1,
        "incomplete": completed < len(rows), "limited_coverage": coverage is not None and coverage <= Fraction(1, 2),
        "decisive_coverage": float(coverage) if coverage is not None else None,
        "percentages": assigned_percentages(weights) if coverage is not None else None,
    }


def attach_assertion_assessments(order: dict) -> None:
    """Project the stored assignment and result at read time, without consulting configuration."""
    assignments = assigned_validators(order)
    provisional = order.get("status") == "PENDING" or order_consensus_provisional(order)
    for aid, result in (order.get("assertion_results") or {}).items():
        result["assessment"] = assertion_assessment(
            result, assignments.get(aid), (order.get("validations") or {}).get(aid, {}),
            order.get("consensus_validator_weights") or {}, provisional)


def calculate_order_assertion_results(
    order: dict,
    get_cached_validator_config: Optional[Callable[[str], Optional[dict]]] = None,
    validator_type_weights: Optional[dict] = None,
) -> Dict[str, dict]:
    validations = order.get("validations") or {}
    phase1 = (order.get("consensus_snapshot") or {}).get("version") == PHASE1_POLICY["version"]
    expected = assigned_validators(order)
    provisional = order_consensus_provisional(order)
    assertion_ids = set(str(k) for k in validations.keys())
    if phase1:
        assertion_ids.update(expected)
    for index, assertion in enumerate(order.get("assertions") or []):
        assertion_ids.add(str(assertion.get("idAssertion", index)))
    return {
        aid: calculate_assertion_result(
            aid,
            validations.get(aid, {}),
            get_cached_validator_config,
            validator_type_weights,
            phase1=phase1, expected_validators=expected.get(aid), provisional=provisional,
        )
        for aid in sorted(assertion_ids)
    }
