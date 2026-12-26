import sqlite3
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction
from financebot.repositories.errors import (
    DuplicateTransactionError,
    NonEmptyDatabaseError,
    StaleTransactionError,
    TransactionNotFoundError,
)
from financebot.repositories.sqlite_repository import (
    SCHEMA_VERSION,
    SQLiteRepository,
)
from financebot.services.finance_service import FinanceService


def transaction(**changes) -> Transaction:
    values = {
        "date": date(2023, 6, 1),
        "category": "groceries",
        "amount": Decimal("12.3400"),
    }
    values.update(changes)
    return Transaction(**values)


def test_transaction_persists_exactly_after_reopening_database(tmp_path) -> None:
    database_path = tmp_path / "finance.sqlite3"
    original = transaction(transaction_type="refund")
    SQLiteRepository(database_path).create_transaction("alice", original)

    reopened = SQLiteRepository(database_path)

    assert reopened.get_transactions("alice") == [original]
    assert reopened.get_transaction("bob", original.id) is None


def test_create_rejects_duplicate_transaction_id(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    item = transaction()
    repository.create_transaction("alice", item)

    with pytest.raises(DuplicateTransactionError):
        repository.create_transaction("alice", item)


def test_update_increments_version_and_rejects_stale_write(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    original = repository.create_transaction("alice", transaction())
    replacement = transaction(
        id=original.id,
        date=date(2023, 6, 2),
        amount=Decimal("15.75"),
    )

    updated = repository.update_transaction(
        "alice",
        original.id,
        replacement,
        expected_version=original.version,
    )

    assert updated.version == 2
    assert updated.amount == Decimal("15.75")
    with pytest.raises(StaleTransactionError):
        repository.update_transaction(
            "alice",
            original.id,
            replacement,
            expected_version=original.version,
        )


def test_read_update_and_delete_are_scoped_to_user(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    original = repository.create_transaction("alice", transaction())
    repository.create_transaction(
        "bob",
        transaction(category="transport", amount=Decimal("8")),
    )

    assert repository.get_transaction("bob", original.id) is None
    assert [item.id for item in repository.get_transactions("alice")] == [
        original.id
    ]
    with pytest.raises(TransactionNotFoundError):
        repository.update_transaction(
            "bob",
            original.id,
            original,
            expected_version=original.version,
        )
    with pytest.raises(TransactionNotFoundError):
        repository.delete_transaction(
            "bob",
            original.id,
            expected_version=original.version,
        )
    assert repository.get_transaction("alice", original.id) == original


def test_delete_removes_transaction_and_missing_id_is_reported(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    item = repository.create_transaction("alice", transaction())

    repository.delete_transaction("alice", item.id, expected_version=1)

    assert repository.get_transactions("alice") == []
    with pytest.raises(TransactionNotFoundError):
        repository.delete_transaction("alice", item.id, expected_version=1)


def test_repository_revalidates_records_before_persisting(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    invalid = Transaction.model_construct(
        id=uuid4(),
        version=0,
        date=date(2023, 6, 1),
        category="",
        amount=Decimal("-1"),
    )

    with pytest.raises(ValidationError):
        repository.create_transaction("alice", invalid)
    assert repository.get_transactions("alice") == []


def test_budget_and_goal_round_trip_decimal_and_date_values(tmp_path) -> None:
    database_path = tmp_path / "finance.sqlite3"
    repository = SQLiteRepository(database_path)
    budget = Budget(
        monthly_budget=Decimal("1000.001"),
        current_month_spending=Decimal("12.3400"),
        remaining_budget=Decimal("987.661"),
        spending_percentage=Decimal("1.2339"),
    )
    goal = SavingsGoal(
        goal_name="Emergency Fund",
        target_amount=Decimal("5000.0001"),
        current_savings=Decimal("1200.10"),
        deadline=date(2024, 12, 31),
        progress_percentage=Decimal("24.002"),
    )
    repository.save_budget("alice", budget)
    repository.save_savings_goal("alice", goal)

    reopened = SQLiteRepository(database_path)

    assert reopened.get_budget("alice") == budget
    assert reopened.get_savings_goal("alice") == goal
    assert reopened.get_budget("bob") is None


def test_schema_is_versioned_and_foreign_keys_are_enabled(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")

    with repository._connection() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]

    assert version == SCHEMA_VERSION
    assert foreign_keys == 1


def test_schema_v1_migrates_existing_transactions_as_expenses(tmp_path) -> None:
    database_path = tmp_path / "legacy.sqlite3"
    transaction_id = uuid4()
    with sqlite3.connect(database_path) as connection:
        connection.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE users (
                user_id TEXT PRIMARY KEY CHECK(length(trim(user_id)) > 0)
            );
            CREATE TABLE transactions (
                user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                transaction_date TEXT NOT NULL,
                category TEXT NOT NULL CHECK(length(trim(category)) > 0),
                amount TEXT NOT NULL,
                version INTEGER NOT NULL CHECK(version > 0),
                PRIMARY KEY (user_id, id)
            );
            CREATE INDEX idx_transactions_user_date
                ON transactions(user_id, transaction_date);
            CREATE TABLE budgets (
                user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                monthly_budget TEXT NOT NULL,
                current_month_spending TEXT NOT NULL,
                remaining_budget TEXT NOT NULL,
                spending_percentage TEXT NOT NULL
            );
            CREATE TABLE savings_goals (
                user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                goal_name TEXT NOT NULL,
                target_amount TEXT NOT NULL,
                current_savings TEXT NOT NULL,
                deadline TEXT NOT NULL,
                progress_percentage TEXT NOT NULL
            );
            INSERT INTO users(user_id) VALUES ('alice');
            """
        )
        connection.execute(
            """
            INSERT INTO transactions
                (user_id, id, transaction_date, category, amount, version)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("alice", str(transaction_id), "2023-06-01", "groceries", "5.50", 1),
        )
        connection.execute("PRAGMA user_version = 1")

    repository = SQLiteRepository(database_path)

    migrated = repository.get_transaction("alice", transaction_id)
    assert migrated is not None
    assert migrated.amount == Decimal("5.50")
    assert migrated.transaction_type == "expense"


def test_import_snapshot_rolls_back_partial_duplicate_import(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    duplicate = transaction()

    with pytest.raises(sqlite3.IntegrityError):
        repository.import_snapshot(
            {"alice": [duplicate, duplicate]},
            {},
            {},
        )

    assert repository.get_transactions("alice") == []
    repository.create_transaction("alice", transaction())
    with pytest.raises(NonEmptyDatabaseError):
        repository.import_snapshot({}, {}, {})


def test_finance_service_uses_repository_contract_for_crud(tmp_path) -> None:
    service = FinanceService(SQLiteRepository(tmp_path / "finance.sqlite3"))
    created = service.create_transaction("alice", transaction())

    updated = service.update_transaction(
        "alice",
        created.id,
        transaction(id=created.id, category="dining"),
        expected_version=created.version,
    )

    assert service.get_transaction("alice", created.id) == updated
    service.delete_transaction(
        "alice",
        created.id,
        expected_version=updated.version,
    )
    assert service.get_transactions("alice") == []
