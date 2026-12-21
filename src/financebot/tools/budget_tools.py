"""Agents SDK adapter for budget analysis."""

from agents import function_tool

from financebot.repositories.json_repository import JsonRepository
from financebot.services.budget_service import evaluate_budget, reconcile_budget


def build_budget_tools(repository: JsonRepository) -> list:
    """Create the original monthly-budget tool."""

    @function_tool(name_override="evaluate_monthly_budget")
    def evaluate_monthly_budget(user_id: str) -> str:
        """Determine whether a user is within the monthly budget."""
        budget = repository.load_budgets().get(user_id)
        if not budget:
            return (
                f"No budget is configured for {user_id}. Please configure a "
                "monthly budget before budget evaluation."
            )

        transactions = repository.load_transactions().get(user_id, [])
        reconciliation = reconcile_budget(budget, transactions)
        status = evaluate_budget(
            budget,
            actual_spending=reconciliation.calculated_spending,
        )
        if status == "invalid":
            return f"Invalid or missing monthly budget for {user_id}."

        result = f"Your budget status for {user_id}: You are currently {status}."

        if reconciliation.status == "mismatch":
            result += (
                f" Reconciliation: calculated actual spending is "
                f"${reconciliation.calculated_spending:.2f}; stored summary is "
                f"${reconciliation.stored_spending:.2f}; difference is "
                f"${reconciliation.difference:.2f}. "
                "This is an unresolved data-quality discrepancy: the mock "
                "transaction data has no scope or currency metadata to explain "
                "the difference. This report assumes the supplied mock records "
                "are USD for the intended reporting period."
            )
        elif reconciliation.status == "missing_transactions":
            result += (
                " Reconciliation: no transaction records are available for this "
                "user, so actual spending cannot be calculated."
            )
        elif reconciliation.status == "no_transactions_in_range":
            result += (
                " Reconciliation: no transaction records fall within the requested "
                "date range."
            )
        else:
            result += (
                f" Reconciliation: calculated actual spending matches the stored "
                f"${reconciliation.stored_spending:.2f} summary."
            )

        return result

    return [evaluate_monthly_budget]
