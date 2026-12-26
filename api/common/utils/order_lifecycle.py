"""Shared, side-effect-free rules for validation order completion."""

from datetime import datetime, timedelta, timezone


AUTOMATIC_STATUS = "VALIDATED_AUTOMATICALLY"
PENDING_STATUS = "VALIDATION_PENDING"


def assigned_validators(order: dict) -> dict[str, set[str]]:
    assignments = {}
    for assertion in order.get("validators") or []:
        addresses = assertion.get("validatorAddresses")
        if not isinstance(addresses, list) or assertion.get("idAssertion") is None:
            continue
        assigned = assignments.setdefault(str(assertion["idAssertion"]), set())
        for validator in addresses:
            address = validator.get("address") if isinstance(validator, dict) else validator
            if address:
                assigned.add(str(address))
    return assignments


def expected_pairs(order: dict) -> set[tuple[str, str]]:
    return {(aid, validator) for aid, validators in assigned_validators(order).items()
            for validator in validators}


def missing_pairs(order: dict, validations: dict | None = None) -> set[tuple[str, str]]:
    actual = validations if validations is not None else (order.get("validations") or {})
    received = {
        (str(assertion_id), str(validator_id))
        for assertion_id, validator_results in actual.items()
        for validator_id in validator_results
    }
    return expected_pairs(order) - received


def completed_status(validations: dict, generation_metrics: dict | None = None) -> str:
    has_errors = (generation_metrics or {}).get("generation_outcome") == "PARTIAL" or any(
        result.get("execution_status") == "ERROR"
        for validator_results in validations.values()
        for result in validator_results.values()
    )
    return "VALIDATED_WITH_ERRORS" if has_errors else "VALIDATED"


def deadline_fields(minutes: int, now: datetime | None = None) -> dict:
    if minutes <= 0:
        return {}
    started = now or datetime.now(timezone.utc)
    return {
        "validation_started_at": started.isoformat(),
        "validation_deadline_at": started + timedelta(minutes=minutes),
        "validation_deadline_minutes": minutes,
        "validation_revision": 0,
    }


def mongo_utc_datetime(value: datetime) -> datetime:
    """Motor returns UTC datetimes without tzinfo unless tz_aware is enabled."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


async def order_execution_allowed(order_id: str, *, assertion_id: str | None = None,
                                  validator_id: str | None = None) -> bool:
    """Ask the orchestrator whether a Kafka request still needs costly work."""
    import os
    from urllib.parse import quote

    import httpx
    from common.security.engine import internal_headers

    enabled = os.getenv("S03_ENABLED", "false").lower() == "true"
    url = os.getenv("NEWS_HANDLER_URL", "https://news-handler.apis.svc.cluster.local:9443" if enabled
                    else "http://news-handler.apis.svc.cluster.local:8072")
    if enabled and not url.startswith("https://"):
        raise RuntimeError("Protected News Handler URL requires HTTPS")
    params = {} if assertion_id is None else {"assertion_id": assertion_id, "validator_id": validator_id}
    scope = "assermetry-news-handler"
    endpoint = f"{url.rstrip('/')}/internal/orders/{quote(order_id, safe='')}/execution"
    headers = await internal_headers(scope)
    async with httpx.AsyncClient(timeout=10.0, verify=os.getenv("S03_CA_FILE") or True) as client:
        response = await client.get(endpoint, params=params, headers=headers)
        if response.status_code == 401 and enabled:
            # An audience can change while the old service token is still cached.
            refreshed = await internal_headers(scope, rejected_authorization=headers.get("Authorization"))
            response = await client.get(endpoint, params=params, headers=refreshed)
        response.raise_for_status()
        return response.json()["allowed"] is True
