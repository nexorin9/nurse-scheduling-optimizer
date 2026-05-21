from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class ConstraintType(str, Enum):
    MIN_COVERAGE = "min_coverage"
    REST_BETWEEN_SHIFTS = "rest_between_shifts"
    MAX_SHIFTS_PER_NURSE = "max_shifts_per_nurse"
    CONSECUTIVE_NIGHT_LIMIT = "consecutive_night_limit"
    EXEMPTION = "exemption"
    SKILL_MATCH = "skill_match"
    PREFERENCE = "preference"
    FAIR_NIGHT_DISTRIBUTION = "fair_night_distribution"
    CROSS_DEPT = "cross_dept"
    RESERVED = "reserved"
    LEAVE = "leave"


class Constraint(BaseModel):
    type: ConstraintType = Field(..., description="约束类型")
    parameters: dict[str, Any] = Field(default_factory=dict, description="约束参数")
    hard: bool = Field(default=True, description="是否为硬约束，硬约束必须满足")

    model_config = {"use_enum_values": True}