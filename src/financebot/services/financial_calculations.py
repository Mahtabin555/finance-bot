"""Shared deterministic financial calculation rules."""

from collections.abc import Iterable
from decimal import Decimal

from financebot.models.transaction import Transaction


def transaction_spending_amount(transaction: Transaction) -> Decimal:
    """Return a transaction's contribution to net spending."""
    if transaction.transaction_type == "expense":
        return transaction.amount
    if transaction.transaction_type == "refund":
        return -transaction.amount
    return Decimal("0")


def calculate_spending_total(transactions: Iterable[Transaction]) -> Decimal:
    """Sum net spending, never reporting a negative spending total."""
    total = sum(
        (transaction_spending_amount(transaction) for transaction in transactions),
        Decimal("0"),
    )
    return max(total, Decimal("0"))
