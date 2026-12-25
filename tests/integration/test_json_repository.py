import json
from decimal import Decimal

import pytest

from financebot.repositories.json_repository import (
    JsonRepository,
    RepositoryDataError,
)


def test_repository_loads_supplied_datasets() -> None:
    repository = JsonRepository()

    transactions = repository.load_transactions()
    budgets = repository.load_budgets()
    goals = repository.load_savings_goals()

    assert transactions["userId123"][0].amount == Decimal("50.00")
    assert budgets["userId123"].monthly_budget == Decimal("1000.00")
    assert repository.load_budget("userId123") == budgets["userId123"]
    assert goals["userId123"].goal_name == "Emergency Fund"


def test_repository_loads_valid_budget_when_another_users_record_is_invalid(
    tmp_path,
) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": {
                        "monthly_budget": 1000,
                        "current_month_spending": 250,
                        "remaining_budget": 750,
                        "spending_percentage": 25,
                    },
                    "userId456": {
                        "monthly_budget": 0,
                        "current_month_spending": 0,
                        "remaining_budget": 0,
                        "spending_percentage": 0,
                    },
                }
            }
        ),
        encoding="utf-8",
    )

    budget = JsonRepository(tmp_path).load_budget("userId123")

    assert budget is not None
    assert budget.monthly_budget == Decimal("1000")


def test_repository_returns_none_for_missing_budget_user(tmp_path) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps({"users": {}}),
        encoding="utf-8",
    )

    assert JsonRepository(tmp_path).load_budget("userId123") is None


def test_repository_rejects_invalid_requested_budget(tmp_path) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": {
                        "monthly_budget": 0,
                        "current_month_spending": 0,
                        "remaining_budget": 0,
                        "spending_percentage": 0,
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        RepositoryDataError,
        match="Invalid budget record for userId123",
    ):
        JsonRepository(tmp_path).load_budget("userId123")


def test_repository_bulk_load_still_rejects_invalid_budget_records(
    tmp_path,
) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": {
                        "monthly_budget": 0,
                        "current_month_spending": 0,
                        "remaining_budget": 0,
                        "spending_percentage": 0,
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        RepositoryDataError,
        match="Invalid budget record for userId123",
    ):
        JsonRepository(tmp_path).load_budgets()


def test_repository_returns_missing_user_collections_as_empty(
    tmp_path,
) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps({"users": {}}),
        encoding="utf-8",
    )

    repository = JsonRepository(tmp_path)

    assert repository.load_transactions() == {}


def test_repository_reports_malformed_json(tmp_path) -> None:
    (tmp_path / "user_budget.json").write_text("{", encoding="utf-8")
    repository = JsonRepository(tmp_path)

    with pytest.raises(RepositoryDataError, match="Malformed JSON dataset"):
        repository.load_budgets()

    with pytest.raises(RepositoryDataError, match="Malformed JSON dataset"):
        repository.load_budget("userId123")


def test_repository_reports_invalid_transaction_record(tmp_path) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": [
                        {"date": "2023-06-01", "category": "", "amount": -1}
                    ]
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(RepositoryDataError, match="Invalid transaction record"):
        JsonRepository(tmp_path).load_transactions()


def test_repository_scopes_transaction_validation_to_requested_user(
    tmp_path,
) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": [
                        {
                            "date": "2023-06-01",
                            "category": "groceries",
                            "amount": 50,
                        }
                    ],
                    "userId456": [
                        {"date": "not-a-date", "category": "rent", "amount": 10}
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    repository = JsonRepository(tmp_path)

    transactions = repository.load_transactions("userId123")

    assert len(transactions) == 1
    assert transactions[0].category == "groceries"
    with pytest.raises(RepositoryDataError, match="Invalid transaction record"):
        repository.load_transactions()


def test_repository_reports_invalid_requested_transaction_user(
    tmp_path,
) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": [
                        {"date": "not-a-date", "category": "rent", "amount": 10}
                    ]
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(
        RepositoryDataError,
        match="Invalid transaction record for userId123",
    ):
        JsonRepository(tmp_path).load_transactions("userId123")


def test_repository_reports_missing_dataset(tmp_path) -> None:
    with pytest.raises(RepositoryDataError, match="Missing JSON dataset"):
        JsonRepository(tmp_path).load_savings_goals()


def test_repository_reports_invalid_utf8(tmp_path) -> None:
    (tmp_path / "user_transactions.json").write_bytes(b"\xff\xfe")

    with pytest.raises(RepositoryDataError, match="not valid UTF-8"):
        JsonRepository(tmp_path).load_transactions()


def test_repository_reports_directory_as_dataset(tmp_path) -> None:
    (tmp_path / "user_transactions.json").mkdir()

    with pytest.raises(RepositoryDataError, match="path is a directory"):
        JsonRepository(tmp_path).load_transactions()
