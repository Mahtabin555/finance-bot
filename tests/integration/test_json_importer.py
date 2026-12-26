import json
from datetime import date
from decimal import Decimal

import pytest

from financebot.models.budget import Budget
from financebot.models.savings_goal import SavingsGoal
from financebot.models.transaction import Transaction
from financebot.repositories.errors import NonEmptyDatabaseError
from financebot.repositories.json_importer import import_json_data
from financebot.repositories.json_repository import (
    JsonRepository,
    RepositoryDataError,
)
from financebot.repositories.sqlite_repository import SQLiteRepository


def test_importer_migrates_mock_records_without_changing_fixtures(tmp_path) -> None:
    source = JsonRepository()
    before = {
        name: (source.data_dir / name).read_text(encoding="utf-8")
        for name in (
            "user_transactions.json",
            "user_budget.json",
            "savings_goals.json",
        )
    }
    target = SQLiteRepository(tmp_path / "finance.sqlite3")

    summary = import_json_data(source, target)

    assert (summary.transactions, summary.budgets, summary.savings_goals) == (
        10,
        5,
        5,
    )
    assert len(target.get_transactions("userId123")) == 3
    assert target.get_transactions("userId123")[0].amount.as_tuple() == (
        source.get_transactions("userId123")[0].amount.as_tuple()
    )
    assert target.get_budget("userId123") == source.get_budget("userId123")
    assert target.get_savings_goal("userId123") == source.get_savings_goal(
        "userId123"
    )
    assert {
        name: (source.data_dir / name).read_text(encoding="utf-8")
        for name in before
    } == before


def test_importer_refuses_non_empty_database_without_overwriting_records(
    tmp_path,
) -> None:
    target = SQLiteRepository(tmp_path / "finance.sqlite3")
    target.create_transaction(
        "existing",
        JsonRepository().get_transactions("userId123")[0],
    )

    with pytest.raises(NonEmptyDatabaseError):
        import_json_data(JsonRepository(), target)

    assert len(target.get_transactions("existing")) == 1


def test_json_repository_scoped_read_ignores_invalid_other_user_record(
    tmp_path,
) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "alice": [
                        {
                            "date": "2023-06-01",
                            "category": "groceries",
                            "amount": 12.34,
                        }
                    ],
                    "bob": [{"date": "not-a-date", "category": "", "amount": -1}],
                }
            }
        ),
        encoding="utf-8",
    )

    assert len(JsonRepository(tmp_path).get_transactions("alice")) == 1


def test_json_repository_supports_in_memory_transaction_crud() -> None:
    repository = JsonRepository()
    original = repository.get_transactions("userId123")[0]
    updated_input = Transaction(
        id=original.id,
        version=original.version,
        date=original.date,
        category="dining",
        amount=original.amount,
    )

    updated = repository.update_transaction(
        "userId123",
        original.id,
        updated_input,
        expected_version=original.version,
    )

    assert repository.get_transaction("userId123", original.id) == updated
    assert updated.version == original.version + 1
    repository.delete_transaction(
        "userId123",
        original.id,
        expected_version=updated.version,
    )
    assert repository.get_transaction("userId123", original.id) is None


def test_json_repository_returns_detached_transaction_models(tmp_path) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "alice": [
                        {
                            "date": "2023-06-01",
                            "category": "groceries",
                            "amount": "12.34",
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    repository = JsonRepository(tmp_path)
    original = repository.get_transactions("alice")[0]

    original.amount = Decimal("999")
    bulk_loaded = repository.load_transactions()["alice"][0]
    bulk_loaded.amount = Decimal("888")
    assert repository.get_transaction("alice", original.id).amount == Decimal(
        "12.34"
    )

    created = repository.create_transaction(
        "alice",
        Transaction(
            date=date(2023, 6, 2),
            category="coffee",
            amount=Decimal("5.00"),
        ),
    )
    created.amount = Decimal("777")
    stored = repository.get_transaction("alice", created.id)
    assert stored is not None
    assert stored.amount == Decimal("5.00")

    updated = repository.update_transaction(
        "alice",
        created.id,
        stored.model_copy(update={"amount": Decimal("8.00")}),
        expected_version=stored.version,
    )
    updated.amount = Decimal("666")
    persisted_update = repository.get_transaction("alice", created.id)

    assert persisted_update is not None
    assert persisted_update.amount == Decimal("8.00")
    assert persisted_update.version == 2


def test_json_repository_returns_detached_budget_and_goal_models(tmp_path) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps({"users": {}}),
        encoding="utf-8",
    )
    (tmp_path / "savings_goals.json").write_text(
        json.dumps({"users": {}}),
        encoding="utf-8",
    )
    repository = JsonRepository(tmp_path)
    budget = Budget(
        monthly_budget=Decimal("1000"),
        current_month_spending=Decimal("100"),
        remaining_budget=Decimal("900"),
        spending_percentage=Decimal("10"),
    )
    goal = SavingsGoal(
        goal_name="Emergency Fund",
        target_amount=Decimal("1000"),
        current_savings=Decimal("100"),
        deadline=date(2027, 12, 31),
        progress_percentage=Decimal("10"),
    )
    repository.save_budget("alice", budget)
    repository.save_savings_goal("alice", goal)

    returned_budget = repository.get_budget("alice")
    returned_goal = repository.get_savings_goal("alice")
    assert returned_budget is not None
    assert returned_goal is not None
    returned_budget.monthly_budget = Decimal("2000")
    returned_goal.current_savings = Decimal("900")

    bulk_budget = repository.load_budgets()["alice"]
    bulk_goal = repository.load_savings_goals()["alice"]
    bulk_budget.monthly_budget = Decimal("3000")
    bulk_goal.current_savings = Decimal("800")

    assert repository.get_budget("alice") == budget
    assert repository.get_savings_goal("alice") == goal


@pytest.mark.parametrize(
    ("filename", "getter_name"),
    [
        ("user_transactions.json", "get_transactions"),
        ("user_budget.json", "get_budget"),
        ("savings_goals.json", "get_savings_goal"),
    ],
)
def test_json_repository_rejects_explicit_null_records(
    tmp_path,
    filename,
    getter_name,
) -> None:
    (tmp_path / filename).write_text(
        json.dumps({"users": {"alice": None}}),
        encoding="utf-8",
    )
    repository = JsonRepository(tmp_path)

    with pytest.raises(RepositoryDataError):
        getattr(repository, getter_name)("alice")
