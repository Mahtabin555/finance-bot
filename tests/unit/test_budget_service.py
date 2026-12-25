from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from financebot.models.budget import Budget
from financebot.models.transaction import Transaction
from financebot.services.budget_service import (
    calculate_actual_spending,
    evaluate_budget,
    reconcile_budget,
)


def test_spending_within_budget() -> None:
    budget = Budget(
        monthly_budget="1000.00",
        current_month_spending="700.00",
        remaining_budget="300.00",
        spending_percentage="70",
    )

    assert evaluate_budget(budget) == "on budget"


def test_budget_exceeded() -> None:
    budget = Budget(
        monthly_budget="1000.00",
        current_month_spending="1200.00",
        remaining_budget="-200.00",
        spending_percentage="120",
    )

    assert evaluate_budget(budget) == "over budget"
    assert budget.spending_percentage == Decimal("120")


def test_empty_spending_records_are_on_budget() -> None:
    budget = Budget(
        monthly_budget="1000.00",
        current_month_spending="0",
        remaining_budget="1000.00",
        spending_percentage="0",
    )

    assert evaluate_budget(budget) == "on budget"


def test_zero_monthly_budget_is_rejected() -> None:
    with pytest.raises(ValidationError, match="monthly_budget"):
        Budget(
            monthly_budget="0",
            current_month_spending="0",
            remaining_budget="0",
            spending_percentage="0",
        )


def test_positive_monthly_budget_is_accepted() -> None:
    budget = Budget(
        monthly_budget="1000",
        current_month_spending="250",
        remaining_budget="750",
        spending_percentage="25",
    )

    assert budget.monthly_budget == Decimal("1000")


def test_matching_transaction_and_budget_totals() -> None:
    budget = Budget(
        monthly_budget="1000",
        current_month_spending="180",
        remaining_budget="820",
        spending_percentage="18",
    )
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50"),
        Transaction(date="2023-06-02", category="entertainment", amount="30"),
        Transaction(date="2023-06-05", category="utilities", amount="100"),
    ]

    reconciliation = reconcile_budget(budget, transactions)

    assert reconciliation.status == "match"
    assert reconciliation.calculated_spending == Decimal("180")
    assert reconciliation.difference == Decimal("0")


def test_mismatched_transaction_and_budget_totals() -> None:
    budget = Budget(
        monthly_budget="1000",
        current_month_spending="700",
        remaining_budget="300",
        spending_percentage="70",
    )
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50"),
        Transaction(date="2023-06-02", category="entertainment", amount="30"),
        Transaction(date="2023-06-05", category="utilities", amount="100"),
    ]

    reconciliation = reconcile_budget(budget, transactions)

    assert reconciliation.status == "mismatch"
    assert reconciliation.calculated_spending == Decimal("180")
    assert reconciliation.stored_spending == Decimal("700")
    assert reconciliation.difference == Decimal("520")


def test_missing_transactions_are_reported_not_invented() -> None:
    budget = Budget(
        monthly_budget="1000",
        current_month_spending="700",
        remaining_budget="300",
        spending_percentage="70",
    )

    reconciliation = reconcile_budget(budget, [])

    assert reconciliation.status == "missing_transactions"
    assert reconciliation.calculated_spending == Decimal("0")
    assert reconciliation.difference == Decimal("700")


def test_different_user_transaction_scope_is_isolated() -> None:
    user_123_budget = Budget(
        monthly_budget="1000",
        current_month_spending="700",
        remaining_budget="300",
        spending_percentage="70",
    )
    user_456_budget = Budget(
        monthly_budget="1500",
        current_month_spending="820",
        remaining_budget="680",
        spending_percentage="54.67",
    )
    user_123 = [
        Transaction(date="2023-06-01", category="groceries", amount="50"),
        Transaction(date="2023-06-05", category="utilities", amount="100"),
    ]
    user_456 = [
        Transaction(date="2023-06-03", category="transportation", amount="15.75"),
        Transaction(date="2023-06-04", category="groceries", amount="82.40"),
    ]

    result_123 = reconcile_budget(user_123_budget, user_123)
    result_456 = reconcile_budget(user_456_budget, user_456)

    assert result_123.calculated_spending == Decimal("150")
    assert result_456.calculated_spending == Decimal("98.15")


def test_inclusive_date_range_differences() -> None:
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50"),
        Transaction(date="2023-06-02", category="entertainment", amount="30"),
        Transaction(date="2023-06-05", category="utilities", amount="100"),
    ]

    june_two = calculate_actual_spending(
        transactions,
        start_date=date(2023, 6, 2),
        end_date=date(2023, 6, 5),
    )

    assert june_two == (
        Decimal("130"),
        2,
        date(2023, 6, 2),
        date(2023, 6, 5),
    )


def test_invalid_date_range_is_rejected() -> None:
    with pytest.raises(ValueError, match="start_date"):
        calculate_actual_spending(
            [],
            start_date=date(2023, 6, 5),
            end_date=date(2023, 6, 1),
        )


def test_populated_transactions_outside_range_report_no_range_matches() -> None:
    budget = Budget(
        monthly_budget="1000",
        current_month_spending="700",
        remaining_budget="300",
        spending_percentage="70",
    )
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50"),
        Transaction(date="2023-06-02", category="entertainment", amount="30"),
    ]

    reconciliation = reconcile_budget(
        budget,
        transactions,
        start_date=date(2023, 7, 1),
        end_date=date(2023, 7, 31),
    )

    assert reconciliation.status == "no_transactions_in_range"
    assert reconciliation.calculated_spending == Decimal("0")
    assert reconciliation.transaction_count == 0
    assert reconciliation.coverage_start is None
    assert reconciliation.coverage_end is None


def test_refunds_reduce_calculated_spending_not_below_zero() -> None:
    transactions = [
        Transaction(
            date="2023-06-01",
            category="groceries",
            amount="50",
            transaction_type="expense",
        ),
        Transaction(
            date="2023-06-02",
            category="groceries",
            amount="70",
            transaction_type="refund",
        ),
    ]

    spending, count, _, _ = calculate_actual_spending(transactions)

    assert spending == Decimal("0")
    assert count == 2


def test_income_and_transfers_do_not_add_to_spending() -> None:
    transactions = [
        Transaction(
            date="2023-06-01",
            category="salary",
            amount="100",
            transaction_type="income",
        ),
        Transaction(
            date="2023-06-02",
            category="savings",
            amount="40",
            transaction_type="transfer",
        ),
        Transaction(
            date="2023-06-03",
            category="fee",
            amount="5",
            transaction_type="expense",
        ),
    ]

    spending, count, _, _ = calculate_actual_spending(transactions)

    assert spending == Decimal("5")
    assert count == 3


def test_budget_model_rejects_inconsistent_remaining_budget() -> None:
    with pytest.raises(ValueError, match="remaining_budget"):
        Budget(
            monthly_budget="1000",
            current_month_spending="700",
            remaining_budget="200",
            spending_percentage="70",
        )


def test_budget_model_rejects_inconsistent_spending_percentage() -> None:
    with pytest.raises(ValueError, match="spending_percentage"):
        Budget(
            monthly_budget="1000",
            current_month_spending="700",
            remaining_budget="300",
            spending_percentage="40",
        )
