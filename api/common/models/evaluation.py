"""Operational capture policy. Never part of the published assertions document."""
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EvaluationLevel(str, Enum):
    OFF = "OFF"
    SUMMARY = "SUMMARY"
    FULL = "FULL"


class EvaluationContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["evaluation-context-v1"] = "evaluation-context-v1"
    level: EvaluationLevel = EvaluationLevel.OFF
    cache_mode: Literal["WARM", "COLD"] = "WARM"
    run_id: UUID | None = None
    limits_profile: Literal["evaluation-limits-v1"] = "evaluation-limits-v1"


def evaluation_policy(value=None) -> EvaluationContext:
    if isinstance(value, EvaluationContext):
        return value
    return EvaluationContext.model_validate(value or {})
