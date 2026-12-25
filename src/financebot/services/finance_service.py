"""Repository-backed FinanceBot use cases."""

from uuid import UUID

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction
from financebot.repositories.protocols import FinanceRepository


class FinanceService:
    """Coordinate financial repository operations without storage details."""

    def __init__(self, repository: FinanceRepository) -> None:
        self.repository = repository

    def get_transactions(self, user_id: str) -> list[Transaction]:
        return self.repository.get_transactions(user_id)

    def get_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
    ) -> Transaction | None:
        return self.repository.get_transaction(user_id, transaction_id)

    def create_transaction(
        self,
        user_id: str,
        transaction: Transaction,
    ) -> Transaction:
        return self.repository.create_transaction(user_id, transaction)

    def update_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        transaction: Transaction,
        expected_version: int,
    ) -> Transaction:
        return self.repository.update_transaction(
            user_id,
            transaction_id,
            transaction,
            expected_version,
        )

    def delete_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        expected_version: int,
    ) -> None:
        self.repository.delete_transaction(
            user_id,
            transaction_id,
            expected_version,
        )

    def get_budget(self, user_id: str) -> Budget | None:
        return self.repository.get_budget(user_id)

    def save_budget(self, user_id: str, budget: Budget) -> None:
        self.repository.save_budget(user_id, budget)

    def get_savings_goal(self, user_id: str) -> SavingsGoal | None:
        return self.repository.get_savings_goal(user_id)

    def save_savings_goal(self, user_id: str, goal: SavingsGoal) -> None:
        self.repository.save_savings_goal(user_id, goal)
