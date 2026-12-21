from decimal import Decimal

import pytest
from pydantic import ValidationError

from financebot.models.transaction import Transaction
from financebot.services.transaction_service import (
    analyze_category_spending,
    summarize_transactions,
)


def test_valid_transaction_records_are_summed() -> None:
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50.00"),
        Transaction(date="2023-06-02", category="entertainment", amount="30.00"),
    ]

    count, total = summarize_transactions(transactions)

    assert count == 2
    assert total == Decimal("80.00")


def test_empty_transaction_dataset() -> None:
    assert summarize_transactions([]) == (0, Decimal("0"))


def test_category_filter_is_case_insensitive() -> None:
    transactions = [
        Transaction(date="2023-06-01", category="Groceries", amount="50.00"),
        Transaction(date="2023-06-04", category="groceries", amount="82.40"),
    ]

    assert analyze_category_spending(transactions, "GROCERIES") == Decimal(
        "132.40"
    )


def test_missing_category_returns_zero() -> None:
    transactions = [
        Transaction(date="2023-06-01", category="groceries", amount="50.00")
    ]

    assert analyze_category_spending(transactions, "rent") == Decimal("0")


def test_invalid_transaction_data_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Transaction(date="not-a-date", category="groceries", amount="-1")
