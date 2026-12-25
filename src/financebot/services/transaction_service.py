"""Transaction analysis business logic."""

from decimal import Decimal

from financebot.models.transaction import Transaction
from financebot.services.financial_calculations import calculate_spending_total


def summarize_transactions(
    transactions: list[Transaction],
) -> tuple[int, Decimal]:
    """Count transaction records and return net spending."""
    return len(transactions), calculate_spending_total(transactions)


def analyze_category_spending(
    transactions: list[Transaction],
    category: str,
) -> Decimal:
    """Sum transactions whose category matches case-insensitively."""
    normalized_category = category.strip().lower()
    return calculate_spending_total(
        transaction
        for transaction in transactions
        if transaction.category.lower() == normalized_category
    )
