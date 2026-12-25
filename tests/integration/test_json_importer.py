import json

import pytest

from financebot.models.transaction import Transaction
from financebot.repositories.errors import NonEmptyDatabaseError
from financebot.repositories.json_importer import import_json_data
from financebot.repositories.json_repository import JsonRepository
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
