"""Synchronous demo execution for FinanceBot."""

from typing import TypedDict

from agents import Runner

from financebot.agent.finance_agent import build_finance_agent
from financebot.repositories.json_repository import JsonRepository


class DemoQuery(TypedDict):
    title: str
    query: str


DEMO_QUERIES: list[DemoQuery] = [
    {
        "title": "Demo 1 - Transactions",
        "query": "Show transactions for userId123",
    },
    {
        "title": "Demo 2 - Grocery Spending",
        "query": "How much does userId123 spend on groceries?",
    },
    {
        "title": "Demo 3 - Full Financial Analysis",
        "query": (
            "Analyze the financial situation for userId123 including transactions, "
            "grocery spending, budget status, and how long it will take to save $5000 "
            "with $200 monthly contribution and current savings of $1200."
        ),
    },
]


def run_demo_queries(repository: JsonRepository | None = None) -> None:
    """Run the same fixed demo prompts as the original script."""
    agent = build_finance_agent(repository or JsonRepository())
    print("Running Demo Queries...\n")
    for demo in DEMO_QUERIES:
        print(f"{demo['title']}: {demo['query']}")
        result = Runner.run_sync(agent, demo["query"])
        print(result.final_output)
        print("--------------------------------------------------")
