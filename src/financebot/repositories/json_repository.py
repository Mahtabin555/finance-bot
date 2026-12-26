"""Read and validate FinanceBot JSON datasets."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any, overload
from uuid import UUID

from pydantic import ValidationError

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction
from financebot.repositories.errors import (
    DuplicateTransactionError,
    StaleTransactionError,
    TransactionNotFoundError,
)

_MISSING = object()


class RepositoryDataError(Exception):
    """Raised when a mock JSON dataset cannot be read or validated."""


class JsonRepository:
    """Read mock JSON and keep repository writes in memory only."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        if data_dir is None:
            project_root = Path(__file__).resolve().parents[3]
            data_dir = project_root / "data" / "mock_data"
        self.data_dir = Path(data_dir)
        self._transaction_cache: dict[str, list[Transaction]] = {}
        self._budget_overrides: dict[str, Budget] = {}
        self._savings_goal_overrides: dict[str, SavingsGoal] = {}

    @overload
    def load_transactions(self) -> dict[str, list[Transaction]]: ...

    @overload
    def load_transactions(self, user_id: str) -> list[Transaction]: ...

    def load_transactions(
        self,
        user_id: str | None = None,
    ) -> dict[str, list[Transaction]] | list[Transaction]:
        """Load all transactions or only the requested user's validated records."""
        raw_users = self._load_users("user_transactions.json")
        if user_id is not None:
            return self._validate_transactions(
                user_id,
                raw_users.get(user_id, []),
            )

        transactions: dict[str, list[Transaction]] = {}

        for user_id, records in raw_users.items():
            transactions[user_id] = self._validate_transactions(user_id, records)

        transactions.update(
            {
                user_id: [item.model_copy(deep=True) for item in records]
                for user_id, records in self._transaction_cache.items()
            }
        )
        return transactions

    @staticmethod
    def _validate_transactions(
        user_id: str,
        records: Any,
    ) -> list[Transaction]:
        if not isinstance(records, list):
            raise RepositoryDataError(
                f"Invalid transaction data for {user_id}: expected a list."
            )
        try:
            return [Transaction.model_validate(record) for record in records]
        except ValidationError as exc:
            raise RepositoryDataError(
                f"Invalid transaction record for {user_id}: {exc}"
            ) from exc

    def load_budgets(self) -> dict[str, Budget]:
        raw_users = self._load_users("user_budget.json")
        budgets: dict[str, Budget] = {}

        for user_id, record in raw_users.items():
            try:
                budgets[user_id] = Budget.model_validate(record)
            except ValidationError as exc:
                raise RepositoryDataError(
                    f"Invalid budget record for {user_id}: {exc}"
                ) from exc

        budgets.update(
            {
                user_id: budget.model_copy(deep=True)
                for user_id, budget in self._budget_overrides.items()
            }
        )
        return budgets

    def load_budget(self, user_id: str) -> Budget | None:
        """Load one user's budget without validating unrelated user records."""
        raw_users = self._load_users("user_budget.json")
        if user_id not in raw_users:
            return None

        try:
            return Budget.model_validate(raw_users[user_id])
        except ValidationError as exc:
            raise RepositoryDataError(
                f"Invalid budget record for {user_id}: {exc}"
            ) from exc

    def load_savings_goals(self) -> dict[str, SavingsGoal]:
        raw_users = self._load_users("savings_goals.json")
        goals: dict[str, SavingsGoal] = {}

        for user_id, record in raw_users.items():
            try:
                goals[user_id] = SavingsGoal.model_validate(record)
            except ValidationError as exc:
                raise RepositoryDataError(
                    f"Invalid savings-goal record for {user_id}: {exc}"
                ) from exc

        goals.update(
            {
                user_id: goal.model_copy(deep=True)
                for user_id, goal in self._savings_goal_overrides.items()
            }
        )
        return goals

    def get_transactions(self, user_id: str) -> list[Transaction]:
        self._validate_user_id(user_id)
        if user_id not in self._transaction_cache:
            records = self._load_user_records("user_transactions.json", user_id)
            if records is _MISSING:
                self._transaction_cache[user_id] = []
            elif not isinstance(records, list):
                raise RepositoryDataError(
                    f"Invalid transaction data for {user_id}: expected a list."
                )
            else:
                try:
                    self._transaction_cache[user_id] = [
                        Transaction.model_validate(record) for record in records
                    ]
                except ValidationError as exc:
                    raise RepositoryDataError(
                        f"Invalid transaction record for {user_id}: {exc}"
                    ) from exc
        return [
            item.model_copy(deep=True)
            for item in self._transaction_cache[user_id]
        ]

    def get_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
    ) -> Transaction | None:
        return next(
            (item for item in self.get_transactions(user_id) if item.id == transaction_id),
            None,
        )

    def create_transaction(
        self,
        user_id: str,
        transaction: Transaction,
    ) -> Transaction:
        self._validate_user_id(user_id)
        validated = Transaction.model_validate(transaction.model_dump())
        if validated.version != 1:
            raise ValueError("new transactions must start at version 1")
        records = self.get_transactions(user_id)
        if any(item.id == validated.id for item in records):
            raise DuplicateTransactionError(
                f"Transaction {validated.id} already exists for {user_id}."
            )
        self._transaction_cache[user_id].append(validated)
        return validated.model_copy(deep=True)

    def update_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        transaction: Transaction,
        expected_version: int,
    ) -> Transaction:
        self._validate_user_id(user_id)
        records = self.get_transactions(user_id)
        index = next(
            (i for i, item in enumerate(records) if item.id == transaction_id),
            None,
        )
        if index is None:
            raise TransactionNotFoundError(
                f"Transaction {transaction_id} was not found for {user_id}."
            )
        current = records[index]
        if transaction.id != transaction_id:
            raise ValueError("transaction ID does not match the requested ID")
        if transaction.version != expected_version:
            raise ValueError("transaction version does not match expected_version")
        if current.version != expected_version:
            raise StaleTransactionError(
                f"Transaction {transaction_id} has version {current.version}, "
                f"not {expected_version}."
            )

        payload = transaction.model_dump()
        payload["version"] = expected_version + 1
        updated = Transaction.model_validate(payload)
        self._transaction_cache[user_id][index] = updated
        return updated.model_copy(deep=True)

    def delete_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        expected_version: int,
    ) -> None:
        self._validate_user_id(user_id)
        records = self.get_transactions(user_id)
        index = next(
            (i for i, item in enumerate(records) if item.id == transaction_id),
            None,
        )
        if index is None:
            raise TransactionNotFoundError(
                f"Transaction {transaction_id} was not found for {user_id}."
            )
        if records[index].version != expected_version:
            raise StaleTransactionError(
                f"Transaction {transaction_id} has version "
                f"{records[index].version}, not {expected_version}."
            )
        del self._transaction_cache[user_id][index]

    def get_budget(self, user_id: str) -> Budget | None:
        self._validate_user_id(user_id)
        if user_id in self._budget_overrides:
            return self._budget_overrides[user_id].model_copy(deep=True)
        record = self._load_user_records("user_budget.json", user_id)
        if record is _MISSING:
            return None
        try:
            return Budget.model_validate(record)
        except ValidationError as exc:
            raise RepositoryDataError(
                f"Invalid budget record for {user_id}: {exc}"
            ) from exc

    def save_budget(self, user_id: str, budget: Budget) -> None:
        self._validate_user_id(user_id)
        self._budget_overrides[user_id] = Budget.model_validate(budget.model_dump())

    def get_savings_goal(self, user_id: str) -> SavingsGoal | None:
        self._validate_user_id(user_id)
        if user_id in self._savings_goal_overrides:
            return self._savings_goal_overrides[user_id].model_copy(deep=True)
        record = self._load_user_records("savings_goals.json", user_id)
        if record is _MISSING:
            return None
        try:
            return SavingsGoal.model_validate(record)
        except ValidationError as exc:
            raise RepositoryDataError(
                f"Invalid savings-goal record for {user_id}: {exc}"
            ) from exc

    def save_savings_goal(self, user_id: str, goal: SavingsGoal) -> None:
        self._validate_user_id(user_id)
        self._savings_goal_overrides[user_id] = SavingsGoal.model_validate(
            goal.model_dump()
        )

    def _load_users(self, filename: str) -> dict[str, Any]:
        path = self.data_dir / filename
        if path.is_dir():
            raise RepositoryDataError(
                f"JSON dataset path is a directory: {path}"
            )
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(
                    file,
                    parse_float=Decimal,
                    parse_int=Decimal,
                )
        except FileNotFoundError as exc:
            raise RepositoryDataError(f"Missing JSON dataset: {path}") from exc
        except UnicodeDecodeError as exc:
            raise RepositoryDataError(
                f"JSON dataset is not valid UTF-8: {path}"
            ) from exc
        except IsADirectoryError as exc:
            raise RepositoryDataError(
                f"JSON dataset path is a directory: {path}"
            ) from exc
        except OSError as exc:
            raise RepositoryDataError(
                f"Could not read JSON dataset {path}: {exc.strerror or exc}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise RepositoryDataError(
                f"Malformed JSON dataset {path}: line {exc.lineno}, "
                f"column {exc.colno}"
            ) from exc

        if not isinstance(data, dict) or not isinstance(data.get("users"), dict):
            raise RepositoryDataError(
                f"Invalid JSON dataset {path}: expected a 'users' object."
            )

        return data["users"]

    def _load_user_records(self, filename: str, user_id: str) -> Any:
        users = self._load_users(filename)
        if user_id not in users:
            return _MISSING
        return users[user_id]

    @staticmethod
    def _validate_user_id(user_id: str) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id must be a non-empty string")
