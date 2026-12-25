import asyncio
import json

from financebot.agent.finance_agent import build_finance_agent
from financebot.repositories.json_importer import import_json_data
from financebot.repositories.json_repository import JsonRepository
from financebot.repositories.sqlite_repository import SQLiteRepository
from financebot.tools.budget_tools import build_budget_tools
from financebot.tools.savings_tools import build_savings_tools
from financebot.tools.transaction_tools import build_transaction_tools
from agents.tool_context import ToolContext


def invoke_tool(tool, arguments: dict) -> str:
    input_json = json.dumps(arguments)
    context = ToolContext(
        context=None,
        tool_name=tool.name,
        tool_call_id="integration-test",
        tool_arguments=input_json,
    )
    return asyncio.run(tool.on_invoke_tool(context, input_json))


def test_all_four_original_tool_names_are_registered() -> None:
    agent = build_finance_agent(JsonRepository())

    assert agent.name == "FinanceBot"
    assert agent.model == "gpt-4o"
    assert {tool.name for tool in agent.tools} == {
        "load_user_transactions",
        "analyze_category_spending",
        "evaluate_monthly_budget",
        "calculate_savings_timeline",
    }


def test_transaction_tool_output_is_understandable() -> None:
    repository = JsonRepository()
    tool = build_transaction_tools(repository)[0]

    result = invoke_tool(tool, {"user_id": "userId123"})

    assert result == (
        "Total transactions for userId123: 3 items, "
        "Total spending: $180.00"
    )


def test_category_tool_output_is_understandable() -> None:
    tool = build_transaction_tools(JsonRepository())[1]

    result = invoke_tool(
        tool,
        {"user_id": "userId123", "category": "Groceries"},
    )

    assert result == (
        "Total spending on Groceries for userId123: $50.00"
    )


def test_budget_tool_output_is_understandable() -> None:
    tool = build_budget_tools(JsonRepository())[0]

    result = invoke_tool(tool, {"user_id": "userId123"})

    assert result == (
        "Your budget status for userId123: You are currently on budget. "
        "Reconciliation: calculated actual spending is $180.00; stored summary "
        "is $700.00; difference is $520.00. This is an unresolved data-quality "
        "discrepancy: the mock transaction data has no scope or currency metadata "
        "to explain the difference."
    )


def test_savings_tool_output_is_understandable() -> None:
    tool = build_savings_tools()[0]

    result = invoke_tool(
        tool,
        {
            "current_savings": 1200,
            "savings_goal": 5000,
            "monthly_contribution": 200,
        },
    )

    assert result == "Months needed to reach savings goal: 19.0 months."


def test_existing_financial_tools_work_with_imported_sqlite_data(tmp_path) -> None:
    repository = SQLiteRepository(tmp_path / "finance.sqlite3")
    import_json_data(JsonRepository(), repository)
    agent = build_finance_agent(repository)
    tools = {tool.name: tool for tool in agent.tools}

    assert invoke_tool(
        tools["load_user_transactions"],
        {"user_id": "userId123"},
    ) == "Total transactions for userId123: 3 items, Total spending: $180.00"
    assert invoke_tool(
        tools["analyze_category_spending"],
        {"user_id": "userId123", "category": "Groceries"},
    ) == "Total spending on Groceries for userId123: $50.00"
    assert invoke_tool(
        tools["evaluate_monthly_budget"],
        {"user_id": "userId123"},
    ).startswith("Your budget status for userId123: You are currently on budget.")
    assert invoke_tool(
        tools["calculate_savings_timeline"],
        {
            "current_savings": 1200,
            "savings_goal": 5000,
            "monthly_contribution": 200,
        },
    ) == "Months needed to reach savings goal: 19.0 months."


def test_budget_tool_does_not_claim_on_budget_without_transactions(
    tmp_path,
) -> None:
    (tmp_path / "user_transactions.json").write_text(
        json.dumps({"users": {"alice": []}}),
        encoding="utf-8",
    )
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "alice": {
                        "monthly_budget": 1000,
                        "current_month_spending": 500,
                        "remaining_budget": 500,
                        "spending_percentage": 50,
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    result = invoke_tool(
        build_budget_tools(JsonRepository(tmp_path))[0],
        {"user_id": "alice"},
    )

    assert result == (
        "Your budget status for alice cannot be determined because no "
        "transaction records are available."
    )
    assert "on budget" not in result


def test_agent_uses_sqlite_by_default(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / "default.sqlite3"
    monkeypatch.setenv("FINANCEBOT_DB_PATH", str(database_path))

    agent = build_finance_agent()

    assert database_path.exists()
    assert {tool.name for tool in agent.tools} == {
        "load_user_transactions",
        "analyze_category_spending",
        "evaluate_monthly_budget",
        "calculate_savings_timeline",
    }
