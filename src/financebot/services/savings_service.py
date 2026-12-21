"""Savings timeline business logic."""

from decimal import Decimal, ROUND_HALF_UP


TENTH = Decimal("0.1")


def calculate_savings_timeline(
    current_savings: Decimal,
    savings_goal: Decimal,
    monthly_contribution: Decimal,
) -> str:
    """Calculate the original savings-timeline response."""
    if current_savings < 0:
        return "Current savings cannot be negative."
    if savings_goal < 0:
        return "Savings goal cannot be negative."
    if monthly_contribution <= 0:
        return "Monthly contribution must be greater than zero."

    remaining = savings_goal - current_savings
    if remaining <= 0:
        return "You have already reached your savings goal."

    months_needed = (remaining / monthly_contribution).quantize(
        TENTH,
        rounding=ROUND_HALF_UP,
    )
    return f"Months needed to reach savings goal: {months_needed:.1f} months."
