"""Agents SDK adapter for savings-timeline analysis."""

from decimal import Decimal

from agents import function_tool

from financebot.services.savings_service import calculate_savings_timeline


def build_savings_tools() -> list:
    """Create the original savings-timeline tool."""

    @function_tool(name_override="calculate_savings_timeline")
    def calculate_savings_timeline_tool(
        current_savings: float,
        savings_goal: float,
        monthly_contribution: float,
    ) -> str:
        """Estimate how many months are needed to reach a savings goal."""
        return calculate_savings_timeline(
            current_savings=Decimal(str(current_savings)),
            savings_goal=Decimal(str(savings_goal)),
            monthly_contribution=Decimal(str(monthly_contribution)),
        )

    return [calculate_savings_timeline_tool]
