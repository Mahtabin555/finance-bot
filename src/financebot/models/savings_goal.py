"""Validated savings-goal data model."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SavingsGoal(BaseModel):
    """A user's saved mock savings goal."""

    model_config = ConfigDict(extra="forbid")

    goal_name: str = Field(min_length=1)
    target_amount: Decimal = Field(ge=0)
    current_savings: Decimal = Field(ge=0)
    deadline: date
    progress_percentage: Decimal = Field(ge=0, le=100)

    @field_validator(
        "target_amount",
        "current_savings",
        "progress_percentage",
    )
    @classmethod
    def values_must_be_finite(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("savings-goal values must be finite")
        return value
