"""Budget analysis and transaction reconciliation business logic."""

from datetime import date
from decimal import Decimal

from financebot.models.budget import Budget, BudgetReconciliation
from financebot.models.transaction import Transaction
from financebot.services.transaction_service import _spending_amount


def calculate_actual_spending(
    transactions: list[Transaction],
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[Decimal, int, date | None, date | None]:
    """Sum transaction amounts in an inclusive date range."""
    if start_date is not None and end_date is not None:
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

    selected = [
        transaction
        for transaction in transactions
        if (start_date is None or transaction.date >= start_date)
        and (end_date is None or transaction.date <= end_date)
    ]
    total = sum(
        (_spending_amount(transaction) for transaction in selected),
        Decimal("0"),
    )
    total = max(total, Decimal("0"))

    if not selected:
        return total, 0, None, None

    return (
        total,
        len(selected),
        min(transaction.date for transaction in selected),
        max(transaction.date for transaction in selected),
    )


def reconcile_budget(
    budget: Budget,
    transactions: list[Transaction],
    start_date: date | None = None,
    end_date: date | None = None,
) -> BudgetReconciliation:
    """Compare transaction-derived spending with the stored budget summary."""
    actual_spending, count, coverage_start, coverage_end = (
        calculate_actual_spending(transactions, start_date, end_date)
    )
    difference = budget.current_month_spending - actual_spending

    if not transactions:
        status = "missing_transactions"
    elif not count:
        status = "no_transactions_in_range"
    elif difference == 0:
        status = "match"
    else:
        status = "mismatch"

    return BudgetReconciliation(
        calculated_spending=actual_spending,
        stored_spending=budget.current_month_spending,
        difference=difference,
        status=status,
        transaction_count=count,
        coverage_start=coverage_start,
        coverage_end=coverage_end,
    )


def evaluate_budget(
    budget: Budget,
    actual_spending: Decimal | None = None,
) -> str:
    """Evaluate the budget using transaction-derived spending when supplied."""
    if budget.monthly_budget <= 0:
        return "invalid"

    spending = (
        actual_spending
        if actual_spending is not None
        else budget.current_month_spending
    )
    if spending <= budget.monthly_budget:
        return "on budget"
    return "over budget"
