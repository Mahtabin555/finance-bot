"""Transaction analysis business logic."""

from decimal import Decimal

from financebot.models.transaction import Transaction


def _spending_amount(transaction: Transaction) -> Decimal:
    """Apply legacy and future transaction types to spending calculations."""
    if transaction.transaction_type == "refund":
        return -transaction.amount
    if transaction.transaction_type in {"expense"}:
        return transaction.amount
    return Decimal("0")


def summarize_transactions(
    transactions: list[Transaction],
) -> tuple[int, Decimal]:
    """Count transactions and sum their amounts."""
    total = sum((transaction.amount for transaction in transactions), Decimal("0"))
    return len(transactions), total


def analyze_category_spending(
    transactions: list[Transaction],
    category: str,
) -> Decimal:
    """Sum transactions whose category matches case-insensitively."""
    normalized_category = category.strip().lower()
    return sum(
        (
            _spending_amount(transaction)
            for transaction in transactions
            if transaction.category.lower() == normalized_category
        ),
        Decimal("0"),
    )
