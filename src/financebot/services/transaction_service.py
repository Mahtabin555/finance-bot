"""Transaction analysis business logic."""

from decimal import Decimal

from financebot.models.transaction import Transaction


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
            transaction.amount
            for transaction in transactions
            if transaction.category.lower() == normalized_category
        ),
        Decimal("0"),
    )
