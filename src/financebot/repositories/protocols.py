"""Storage contracts shared by repository implementations."""

from typing import Protocol
from uuid import UUID

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction


class FinanceRepository(Protocol):
    """Persistence operations required by FinanceBot services."""

    def get_transactions(self, user_id: str) -> list[Transaction]: ...

    def get_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
    ) -> Transaction | None: ...

    def create_transaction(
        self,
        user_id: str,
        transaction: Transaction,
    ) -> Transaction: ...

    def update_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        transaction: Transaction,
        expected_version: int,
    ) -> Transaction: ...

    def delete_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        expected_version: int,
    ) -> None: ...

    def get_budget(self, user_id: str) -> Budget | None: ...

    def save_budget(self, user_id: str, budget: Budget) -> None: ...

    def get_savings_goal(self, user_id: str) -> SavingsGoal | None: ...

    def save_savings_goal(self, user_id: str, goal: SavingsGoal) -> None: ...
