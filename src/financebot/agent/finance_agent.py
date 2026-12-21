"""FinanceBot Agents SDK configuration."""

from agents import Agent

from financebot.prompts.finance_system_prompt import FINANCE_SYSTEM_PROMPT
from financebot.repositories.json_repository import JsonRepository
from financebot.tools.budget_tools import build_budget_tools
from financebot.tools.savings_tools import build_savings_tools
from financebot.tools.transaction_tools import build_transaction_tools


def build_finance_agent(repository: JsonRepository | None = None) -> Agent:
    """Create the single original FinanceBot agent."""
    repository = repository or JsonRepository()
    tools = [
        *build_transaction_tools(repository),
        *build_budget_tools(repository),
        *build_savings_tools(),
    ]
    return Agent(
        name="FinanceBot",
        model="gpt-4o",
        instructions=FINANCE_SYSTEM_PROMPT,
        tools=tools,
    )
