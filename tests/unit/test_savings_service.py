from decimal import Decimal

import pytest
from pydantic import ValidationError

from financebot.models.savings_goal import SavingsGoal
from financebot.services.savings_service import calculate_savings_timeline


def test_valid_savings_projection() -> None:
    result = calculate_savings_timeline(
        Decimal("1200"),
        Decimal("5000"),
        Decimal("200"),
    )

    assert result == "Months needed to reach savings goal: 19.0 months."


def test_zero_contribution() -> None:
    result = calculate_savings_timeline(
        Decimal("1200"),
        Decimal("5000"),
        Decimal("0"),
    )

    assert result == "Monthly contribution must be greater than zero."


def test_missing_contribution_is_treated_as_zero() -> None:
    assert calculate_savings_timeline(
        Decimal("1200"),
        Decimal("5000"),
        Decimal("0"),
    ).startswith("Monthly contribution")


def test_invalid_goal_values() -> None:
    assert calculate_savings_timeline(
        Decimal("100"),
        Decimal("-500"),
        Decimal("100"),
    ) == "Savings goal cannot be negative."

    assert calculate_savings_timeline(
        Decimal("-100"),
        Decimal("500"),
        Decimal("100"),
    ) == "Current savings cannot be negative."


def test_already_reached_goal() -> None:
    result = calculate_savings_timeline(
        Decimal("5000"),
        Decimal("5000"),
        Decimal("200"),
    )

    assert result == "You have already reached your savings goal."


def test_fractional_month_is_preserved_to_one_decimal() -> None:
    result = calculate_savings_timeline(
        Decimal("0"),
        Decimal("250"),
        Decimal("75"),
    )
    assert result == "Months needed to reach savings goal: 3.3 months."


def test_savings_progress_percentage_is_bounded() -> None:
    with pytest.raises(ValidationError):
        SavingsGoal(
            goal_name="Emergency Fund",
            target_amount="5000",
            current_savings="1200",
            deadline="2024-12-31",
            progress_percentage="101",
        )
