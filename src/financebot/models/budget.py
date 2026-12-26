"""Validated budget data model."""

from datetime import date
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# Allow one cent of rounding difference in the stored remaining amount.
_REMAINING_BUDGET_TOLERANCE = Decimal("0.01")
# Allow rounding to one-hundredth of a percentage point.
_SPENDING_PERCENTAGE_TOLERANCE = Decimal("0.01")


class Budget(BaseModel):
    """A user's current mock monthly budget."""

    model_config = ConfigDict(extra="forbid")

    monthly_budget: Decimal = Field(gt=0)
    current_month_spending: Decimal = Field(ge=0)
    remaining_budget: Decimal
    spending_percentage: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def validate_budget_totals(self) -> "Budget":
        expected_remaining = self.monthly_budget - self.current_month_spending
        if (
            abs(self.remaining_budget - expected_remaining)
            > _REMAINING_BUDGET_TOLERANCE
        ):
            raise ValueError(
                "remaining_budget must equal monthly_budget minus "
                "current_month_spending"
            )

        expected_percentage = (
            self.current_month_spending / self.monthly_budget * Decimal("100")
        )
        if (
            abs(self.spending_percentage - expected_percentage)
            > _SPENDING_PERCENTAGE_TOLERANCE
        ):
            raise ValueError(
                "spending_percentage must match current_month_spending "
                "divided by monthly_budget"
            )

        return self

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
