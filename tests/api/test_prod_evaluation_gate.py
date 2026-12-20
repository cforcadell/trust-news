"""Small policy contract run by the prod preflight job without service dependencies."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from common.models.evaluation import EvaluationContext
from common.utils.evaluation_context import authorize_evaluation, evaluation_headers, request_evaluation_policy


@pytest.mark.parametrize("level,cache_mode", [
    ("SUMMARY", "WARM"), ("FULL", "WARM"), ("OFF", "COLD"), ("SUMMARY", "COLD"),
])
@pytest.mark.parametrize("actor_type", ["human", "integration"])
def test_prod_rejects_non_off_warm_for_privileged_actors_and_internal_requests(
        monkeypatch, level, cache_mode, actor_type):
    monkeypatch.setenv("EVALUATION_POLICY_PROFILE", "prod")
    monkeypatch.setenv("EVALUATION_ALLOW_COLD", "true")
    monkeypatch.setenv("EVALUATION_ALLOWED_INTEGRATIONS", "allowed")
    actor = SimpleNamespace(state=SimpleNamespace(s03_call=SimpleNamespace(
        actor_type=actor_type, integration_id="allowed", user_roles=("trust-admin",))))
    policy = EvaluationContext(level=level, cache_mode=cache_mode)
    for action in (
        lambda: authorize_evaluation(policy, actor),
        lambda: request_evaluation_policy(SimpleNamespace(headers={
            "X-Evaluation-Level": level, "X-Evaluation-Cache": cache_mode})),
        lambda: evaluation_headers(policy),
    ):
        with pytest.raises(HTTPException) as error:
            action()
        assert error.value.status_code == 403


def test_prod_allows_default_off_warm_and_desa_retains_authorized_capture(monkeypatch):
    monkeypatch.setenv("EVALUATION_POLICY_PROFILE", "prod")
    monkeypatch.setenv("EVALUATION_ALLOW_COLD", "true")
    request = SimpleNamespace(headers={}, state=SimpleNamespace())
    assert authorize_evaluation({}, request) == EvaluationContext()
    assert request_evaluation_policy(request) == EvaluationContext()
    monkeypatch.setenv("EVALUATION_POLICY_PROFILE", "desa")
    monkeypatch.setenv("EVALUATION_ALLOWED_INTEGRATIONS", "allowed")
    actor = SimpleNamespace(state=SimpleNamespace(s03_call=SimpleNamespace(
        actor_type="integration", integration_id="allowed")))
    assert authorize_evaluation({"level": "SUMMARY", "cache_mode": "COLD"}, actor).level == "SUMMARY"
