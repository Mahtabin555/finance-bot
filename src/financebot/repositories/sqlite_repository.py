"""SQLite-backed FinanceBot persistence."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Iterator
from uuid import UUID

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction
from financebot.repositories.errors import (
    DuplicateTransactionError,
    NonEmptyDatabaseError,
    StaleTransactionError,
    TransactionNotFoundError,
)


SCHEMA_VERSION = 2

_MIGRATION_1 = (
    """
    CREATE TABLE users (
        user_id TEXT PRIMARY KEY CHECK(length(trim(user_id)) > 0)
    )
    """,
    """
    CREATE TABLE transactions (
        user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        id TEXT NOT NULL,
        transaction_date TEXT NOT NULL,
        category TEXT NOT NULL CHECK(length(trim(category)) > 0),
        amount TEXT NOT NULL,
        version INTEGER NOT NULL CHECK(version > 0),
        PRIMARY KEY (user_id, id)
    )
    """,
    """
    CREATE INDEX idx_transactions_user_date
    ON transactions(user_id, transaction_date)
    """,
    """
    CREATE TABLE budgets (
        user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
        monthly_budget TEXT NOT NULL,
        current_month_spending TEXT NOT NULL,
        remaining_budget TEXT NOT NULL,
        spending_percentage TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE savings_goals (
        user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
        goal_name TEXT NOT NULL,
        target_amount TEXT NOT NULL,
        current_savings TEXT NOT NULL,
        deadline TEXT NOT NULL,
        progress_percentage TEXT NOT NULL
    )
    """,
)

_MIGRATION_2 = (
    """
    ALTER TABLE transactions
    ADD COLUMN transaction_type TEXT NOT NULL DEFAULT 'expense'
        CHECK(transaction_type IN (
            'expense', 'income', 'refund', 'transfer', 'adjustment'
        ))
    """,
)

_MIGRATIONS = {
    1: _MIGRATION_1,
    2: _MIGRATION_2,
}


class SQLiteRepository:
    """Persist validated records in a configurable SQLite database."""

    def __init__(self, database_path: Path | str | None = None) -> None:
        if database_path is None:
            configured_path = os.getenv("FINANCEBOT_DB_PATH")
            if configured_path:
                database_path = configured_path
            else:
                project_root = Path(__file__).resolve().parents[3]
                database_path = project_root / "data" / "financebot.sqlite3"

        self.database_path = Path(database_path)
        if str(database_path) == ":memory:":
            raise ValueError(
                "SQLiteRepository requires a file path so connections can be "
                "safely opened per operation."
            )
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def _write_transaction(self) -> Iterator[sqlite3.Connection]:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except BaseException:
                connection.rollback()
                raise
            else:
                connection.commit()

    def _initialize_schema(self) -> None:
        with self._connection() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {version} is newer than the "
                    f"supported version {SCHEMA_VERSION}."
                )
            while version < SCHEMA_VERSION:
                target_version = version + 1
                migration = _MIGRATIONS.get(target_version)
                if migration is None:
                    raise RuntimeError(
                        f"No migration is available from schema {version}."
                    )

                connection.execute("BEGIN IMMEDIATE")
                try:
                    for statement in migration:
                        connection.execute(statement)
                    connection.execute(f"PRAGMA user_version = {target_version}")
                    connection.commit()
                except BaseException:
                    connection.rollback()
                    raise
                version = target_version

    @staticmethod
    def _validate_user_id(user_id: str) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id must be a non-empty string")

    @staticmethod
    def _validate_transaction(transaction: Transaction) -> Transaction:
        return Transaction.model_validate(transaction.model_dump())

    @staticmethod
    def _ensure_user(connection: sqlite3.Connection, user_id: str) -> None:
        connection.execute(
            "INSERT OR IGNORE INTO users(user_id) VALUES (?)",
            (user_id,),
        )

    @staticmethod
    def _transaction_from_row(row: sqlite3.Row) -> Transaction:
        return Transaction(
            id=UUID(row["id"]),
            version=row["version"],
            date=date.fromisoformat(row["transaction_date"]),
            category=row["category"],
            amount=Decimal(row["amount"]),
            transaction_type=row["transaction_type"],
        )

    def get_transactions(self, user_id: str) -> list[Transaction]:
        self._validate_user_id(user_id)
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT id, version, transaction_date, category, amount,
                    transaction_type
                FROM transactions
                WHERE user_id = ?
                ORDER BY transaction_date, id
                """,
                (user_id,),
            ).fetchall()
        return [self._transaction_from_row(row) for row in rows]

    def get_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
    ) -> Transaction | None:
        self._validate_user_id(user_id)
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT id, version, transaction_date, category, amount,
                    transaction_type
                FROM transactions
                WHERE user_id = ? AND id = ?
                """,
                (user_id, str(transaction_id)),
            ).fetchone()
        return self._transaction_from_row(row) if row is not None else None

    def create_transaction(
        self,
        user_id: str,
        transaction: Transaction,
    ) -> Transaction:
        self._validate_user_id(user_id)
        validated = self._validate_transaction(transaction)
        if validated.version != 1:
            raise ValueError("new transactions must start at version 1")
        try:
            with self._write_transaction() as connection:
                self._ensure_user(connection, user_id)
                connection.execute(
                    """
                    INSERT INTO transactions
                        (user_id, id, transaction_date, category, amount, version,
                         transaction_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        str(validated.id),
                        validated.date.isoformat(),
                        validated.category,
                        str(validated.amount),
                        validated.version,
                        validated.transaction_type,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if self.get_transaction(user_id, validated.id) is not None:
                raise DuplicateTransactionError(
                    f"Transaction {validated.id} already exists for {user_id}."
                ) from exc
            raise
        return validated

    def update_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        transaction: Transaction,
        expected_version: int,
    ) -> Transaction:
        self._validate_user_id(user_id)
        validated = self._validate_transaction(transaction)
        with self._write_transaction() as connection:
            row = connection.execute(
                "SELECT version FROM transactions WHERE user_id = ? AND id = ?",
                (user_id, str(transaction_id)),
            ).fetchone()
            if row is None:
                raise TransactionNotFoundError(
                    f"Transaction {transaction_id} was not found for {user_id}."
                )
            if validated.id != transaction_id:
                raise ValueError("transaction ID does not match the requested ID")
            if validated.version != expected_version:
                raise ValueError("transaction version does not match expected_version")
            if row["version"] != expected_version:
                raise StaleTransactionError(
                    f"Transaction {transaction_id} has version {row['version']}, "
                    f"not {expected_version}."
                )

            next_version = expected_version + 1
            cursor = connection.execute(
                """
                UPDATE transactions
                SET transaction_date = ?, category = ?, amount = ?, version = ?,
                    transaction_type = ?
                WHERE user_id = ? AND id = ? AND version = ?
                """,
                (
                    validated.date.isoformat(),
                    validated.category,
                    str(validated.amount),
                    next_version,
                    validated.transaction_type,
                    user_id,
                    str(transaction_id),
                    expected_version,
                ),
            )
            if cursor.rowcount != 1:
                raise StaleTransactionError(
                    f"Transaction {transaction_id} changed during update."
                )

        return Transaction.model_validate(
            {**validated.model_dump(), "version": next_version}
        )

    def delete_transaction(
        self,
        user_id: str,
        transaction_id: UUID,
        expected_version: int,
    ) -> None:
        self._validate_user_id(user_id)
        with self._write_transaction() as connection:
            row = connection.execute(
                "SELECT version FROM transactions WHERE user_id = ? AND id = ?",
                (user_id, str(transaction_id)),
            ).fetchone()
            if row is None:
                raise TransactionNotFoundError(
                    f"Transaction {transaction_id} was not found for {user_id}."
                )
            if row["version"] != expected_version:
                raise StaleTransactionError(
                    f"Transaction {transaction_id} has version {row['version']}, "
                    f"not {expected_version}."
                )
            connection.execute(
                "DELETE FROM transactions WHERE user_id = ? AND id = ? AND version = ?",
                (user_id, str(transaction_id), expected_version),
            )

    def get_budget(self, user_id: str) -> Budget | None:
        self._validate_user_id(user_id)
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT monthly_budget, current_month_spending, remaining_budget,
                    spending_percentage
                FROM budgets
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return Budget(
            monthly_budget=Decimal(row["monthly_budget"]),
            current_month_spending=Decimal(row["current_month_spending"]),
            remaining_budget=Decimal(row["remaining_budget"]),
            spending_percentage=Decimal(row["spending_percentage"]),
        )

    def save_budget(self, user_id: str, budget: Budget) -> None:
        self._validate_user_id(user_id)
        validated = Budget.model_validate(budget.model_dump())
        with self._write_transaction() as connection:
            self._ensure_user(connection, user_id)
            connection.execute(
                """
                INSERT INTO budgets
                    (user_id, monthly_budget, current_month_spending,
                     remaining_budget, spending_percentage)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    monthly_budget = excluded.monthly_budget,
                    current_month_spending = excluded.current_month_spending,
                    remaining_budget = excluded.remaining_budget,
                    spending_percentage = excluded.spending_percentage
                """,
                (
                    user_id,
                    str(validated.monthly_budget),
                    str(validated.current_month_spending),
                    str(validated.remaining_budget),
                    str(validated.spending_percentage),
                ),
            )

    def get_savings_goal(self, user_id: str) -> SavingsGoal | None:
        self._validate_user_id(user_id)
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT goal_name, target_amount, current_savings, deadline,
                    progress_percentage
                FROM savings_goals
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return SavingsGoal(
            goal_name=row["goal_name"],
            target_amount=Decimal(row["target_amount"]),
            current_savings=Decimal(row["current_savings"]),
            deadline=date.fromisoformat(row["deadline"]),
            progress_percentage=Decimal(row["progress_percentage"]),
        )

    def save_savings_goal(self, user_id: str, goal: SavingsGoal) -> None:
        self._validate_user_id(user_id)
        validated = SavingsGoal.model_validate(goal.model_dump())
        with self._write_transaction() as connection:
            self._ensure_user(connection, user_id)
            connection.execute(
                """
                INSERT INTO savings_goals
                    (user_id, goal_name, target_amount, current_savings, deadline,
                     progress_percentage)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    goal_name = excluded.goal_name,
                    target_amount = excluded.target_amount,
                    current_savings = excluded.current_savings,
                    deadline = excluded.deadline,
                    progress_percentage = excluded.progress_percentage
                """,
                (
                    user_id,
                    validated.goal_name,
                    str(validated.target_amount),
                    str(validated.current_savings),
                    validated.deadline.isoformat(),
                    str(validated.progress_percentage),
                ),
            )

    def import_snapshot(
        self,
        transactions: dict[str, list[Transaction]],
        budgets: dict[str, Budget],
        savings_goals: dict[str, SavingsGoal],
    ) -> tuple[int, int, int]:
        """Atomically import an initial JSON snapshot into an empty database."""
        checked_transactions = {
            user_id: [self._validate_transaction(item) for item in records]
            for user_id, records in transactions.items()
        }
        checked_budgets = {
            user_id: Budget.model_validate(item.model_dump())
            for user_id, item in budgets.items()
        }
        checked_goals = {
            user_id: SavingsGoal.model_validate(item.model_dump())
            for user_id, item in savings_goals.items()
        }

        for user_id in (
            set(checked_transactions) | set(checked_budgets) | set(checked_goals)
        ):
            self._validate_user_id(user_id)

        with self._write_transaction() as connection:
            existing = connection.execute(
                """
                SELECT EXISTS(SELECT 1 FROM users)
                    OR EXISTS(SELECT 1 FROM transactions)
                    OR EXISTS(SELECT 1 FROM budgets)
                    OR EXISTS(SELECT 1 FROM savings_goals)
                """
            ).fetchone()[0]
            if existing:
                raise NonEmptyDatabaseError(
                    "JSON import requires an empty FinanceBot database."
                )

            user_ids = (
                set(checked_transactions) | set(checked_budgets) | set(checked_goals)
            )
            for user_id in user_ids:
                self._ensure_user(connection, user_id)
            for user_id, records in checked_transactions.items():
                for item in records:
                    connection.execute(
                        """
                        INSERT INTO transactions
                            (user_id, id, transaction_date, category, amount, version,
                             transaction_type)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            user_id,
                            str(item.id),
                            item.date.isoformat(),
                            item.category,
                            str(item.amount),
                            item.version,
                            item.transaction_type,
                        ),
                    )
            for user_id, item in checked_budgets.items():
                connection.execute(
                    """
                    INSERT INTO budgets
                        (user_id, monthly_budget, current_month_spending,
                         remaining_budget, spending_percentage)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        str(item.monthly_budget),
                        str(item.current_month_spending),
                        str(item.remaining_budget),
                        str(item.spending_percentage),
                    ),
                )
            for user_id, item in checked_goals.items():
                connection.execute(
                    """
                    INSERT INTO savings_goals
                        (user_id, goal_name, target_amount, current_savings, deadline,
                         progress_percentage)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        item.goal_name,
                        str(item.target_amount),
                        str(item.current_savings),
                        item.deadline.isoformat(),
                        str(item.progress_percentage),
                    ),
                )

        return (
            sum(map(len, checked_transactions.values())),
            len(checked_budgets),
            len(checked_goals),
        )
