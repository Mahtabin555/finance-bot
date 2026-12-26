"""Explicit one-time import from sample JSON into SQLite."""

from dataclasses import dataclass

from financebot.repositories.json_repository import JsonRepository
from financebot.repositories.sqlite_repository import SQLiteRepository


@dataclass(frozen=True)
class ImportSummary:
    transactions: int
    budgets: int
    savings_goals: int


def import_json_data(
    source: JsonRepository,
    target: SQLiteRepository,
) -> ImportSummary:
    """Import all validated JSON records atomically into an empty database."""
    counts = target.import_snapshot(
        source.load_transactions(),
        source.load_budgets(),
        source.load_savings_goals(),
    )
    return ImportSummary(
        transactions=counts[0],
        budgets=counts[1],
        savings_goals=counts[2],
    )


def main() -> None:
    summary = import_json_data(JsonRepository(), SQLiteRepository())
    print(
        f"Imported {summary.transactions} transactions, {summary.budgets} budgets, "
        f"and {summary.savings_goals} savings goals."
    )


if __name__ == "__main__":
    main()
