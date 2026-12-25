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


def test_whitespace_category_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Transaction(date="2023-06-01", category="   ", amount="50")


def test_category_is_normalized() -> None:
    transaction = Transaction(
        date="2023-06-01",
        category=" Groceries ",
        amount="50",
    )

    assert transaction.category == "Groceries"


def test_future_transaction_types_are_supported() -> None:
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
            amount="10",
            transaction_type="refund",
        ),
        Transaction(
            date="2023-06-03",
            category="salary",
            amount="100",
            transaction_type="income",
        ),
        Transaction(
            date="2023-06-04",
            category="savings",
            amount="25",
            transaction_type="transfer",
        ),
        Transaction(
            date="2023-06-05",
            category="groceries",
            amount="5",
            transaction_type="adjustment",
        ),
    ]

    count, total = summarize_transactions(transactions)

    assert (count, total) == (5, Decimal("40"))
    assert analyze_category_spending(transactions, "groceries") == Decimal("40")


def test_refunds_cannot_make_spending_negative() -> None:
    transactions = [
        Transaction(
            date="2023-06-01",
            category="groceries",
            amount="10",
            transaction_type="expense",
        ),
        Transaction(
            date="2023-06-02",
            category="groceries",
            amount="25",
            transaction_type="refund",
        ),
    ]

    assert summarize_transactions(transactions) == (2, Decimal("0"))
    assert analyze_category_spending(transactions, "groceries") == Decimal("0")


def test_invalid_transaction_type_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Transaction(
            date="2023-06-01",
            category="groceries",
            amount="50",
            transaction_type="unknown",
        )


def test_unexpected_transaction_fields_are_rejected() -> None:
    with pytest.raises(ValidationError, match="ammount"):
        Transaction(
            date="2023-06-01",
            category="groceries",
            amount="50",
            ammount="500",
        )
