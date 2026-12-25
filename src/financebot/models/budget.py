"""Validated budget data model."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Budget(BaseModel):
    """A user's current mock monthly budget."""

    model_config = ConfigDict(extra="forbid")

    monthly_budget: Decimal = Field(ge=0)
    current_month_spending: Decimal = Field(ge=0)
    remaining_budget: Decimal
    spending_percentage: Decimal

    @field_validator(
        "monthly_budget",
        "current_month_spending",
        "remaining_budget",
        "spending_percentage",
    )
    @classmethod
    def values_must_be_finite(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("budget values must be finite")
        return value


class BudgetReconciliation(BaseModel):
    """Reconcile calculated transaction spending with a stored budget summary."""

    model_config = ConfigDict(extra="forbid")

    calculated_spending: Decimal = Field(ge=0)
    stored_spending: Decimal = Field(ge=0)
    difference: Decimal
    status: str
    transaction_count: int = Field(ge=0)
    coverage_start: date | None = None
    coverage_end: date | None = None
