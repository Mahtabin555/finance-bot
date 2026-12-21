"""Validated budget data model."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Budget(BaseModel):
    """A user's current mock monthly budget."""

    model_config = ConfigDict(extra="forbid")

    monthly_budget: Decimal = Field(ge=0)
    current_month_spending: Decimal = Field(ge=0)
    remaining_budget: Decimal
    spending_percentage: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def validate_budget_totals(self) -> "Budget":
        expected_remaining = self.monthly_budget - self.current_month_spending
        if abs(self.remaining_budget - expected_remaining) > Decimal("0.01"):
            raise ValueError(
                "remaining_budget must equal monthly_budget minus "
                "current_month_spending"
            )

        if self.monthly_budget > 0:
            expected_percentage = (
                self.current_month_spending / self.monthly_budget * Decimal("100")
            )
            if abs(self.spending_percentage - expected_percentage) > Decimal("0.01"):
                raise ValueError(
                    "spending_percentage must match current_month_spending "
                    "divided by monthly_budget"
                )

        return self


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
