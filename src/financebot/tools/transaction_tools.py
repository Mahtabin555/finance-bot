"""Agents SDK adapters for transaction tools."""

from agents import function_tool

from financebot.repositories.json_repository import JsonRepository
from financebot.services.transaction_service import (
    analyze_category_spending,
    summarize_transactions,
)


def build_transaction_tools(repository: JsonRepository) -> list:
    """Create the two original transaction tools."""

    @function_tool(name_override="load_user_transactions")
    def load_user_transactions(user_id: str) -> str:
        """Retrieve and summarize all transactions for a given user."""
        transactions = repository.load_transactions().get(user_id, [])
        if not transactions:
            return f"No transactions found for {user_id}."

        count, total = summarize_transactions(transactions)
        return (
            f"Total transactions for {user_id}: {count} items, "
            f"Total spending: ${total:.2f}"
        )

    @function_tool(name_override="analyze_category_spending")
    def analyze_category_spending_tool(
        user_id: str,
        category: str,
    ) -> str:
        """Calculate total spending in a specific category."""
        transactions = repository.load_transactions().get(user_id, [])
        if not transactions:
            return f"No transaction data found for {user_id}."

        total = analyze_category_spending(transactions, category)
        return f"Total spending on {category} for {user_id}: ${total:.2f}"

    return [load_user_transactions, analyze_category_spending_tool]
