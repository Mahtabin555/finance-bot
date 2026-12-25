"""Read and validate FinanceBot JSON datasets."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any, overload

from pydantic import ValidationError

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction


class RepositoryDataError(Exception):
    """Raised when a mock JSON dataset cannot be read or validated."""


class JsonRepository:
    """Load the supplied JSON data through validated Pydantic models."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        if data_dir is None:
            project_root = Path(__file__).resolve().parents[3]
            data_dir = project_root / "data" / "mock_data"
        self.data_dir = Path(data_dir)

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

        return goals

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
