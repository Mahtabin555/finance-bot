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
        "to explain the difference. This report assumes the supplied mock records "
        "are USD for the intended reporting period."
    )


def test_budget_tool_requests_configuration_when_budget_is_missing(
    tmp_path,
) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId456": {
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
    tool = build_budget_tools(JsonRepository(tmp_path))[0]

    result = invoke_tool(tool, {"user_id": "userId123"})

    assert result == (
        "No budget is configured for userId123. Please configure a monthly "
        "budget before budget evaluation."
    )


def test_budget_tool_reports_transaction_derived_overspending(
    tmp_path,
) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": {
                        "monthly_budget": 1000,
                        "current_month_spending": 700,
                        "remaining_budget": 300,
                        "spending_percentage": 70,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "user_transactions.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": [
                        {
                            "date": "2026-12-01",
                            "category": "groceries",
                            "amount": 1200,
                            "transaction_type": "expense",
                        }
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    tool = build_budget_tools(JsonRepository(tmp_path))[0]

    result = invoke_tool(tool, {"user_id": "userId123"})

    assert "You are currently over budget." in result
    assert "calculated actual spending is $1200.00" in result


def test_budget_tool_does_not_evaluate_without_transactions(
    tmp_path,
) -> None:
    (tmp_path / "user_budget.json").write_text(
        json.dumps(
            {
                "users": {
                    "userId123": {
                        "monthly_budget": 1000,
                        "current_month_spending": 700,
                        "remaining_budget": 300,
                        "spending_percentage": 70,
                    },
                    "userId456": {
                        "monthly_budget": 1000,
                        "current_month_spending": 700,
                        "remaining_budget": 300,
                        "spending_percentage": 70,
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "user_transactions.json").write_text(
        json.dumps({"users": {"userId123": []}}),
        encoding="utf-8",
    )
    tool = build_budget_tools(JsonRepository(tmp_path))[0]

    empty_list_result = invoke_tool(tool, {"user_id": "userId123"})
    missing_user_result = invoke_tool(tool, {"user_id": "userId456"})

    assert "actual spending is unknown" in empty_list_result
    assert "actual spending is unknown" in missing_user_result
    assert "on budget" not in empty_list_result
    assert "on budget" not in missing_user_result


def test_transaction_tool_uses_typed_net_spending(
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
                            "transaction_type": "expense",
                        },
                        {
                            "date": "2023-06-02",
                            "category": "groceries",
                            "amount": 10,
                            "transaction_type": "refund",
                        },
                        {
                            "date": "2023-06-03",
                            "category": "salary",
                            "amount": 100,
                            "transaction_type": "income",
                        },
                        {
                            "date": "2023-06-04",
                            "category": "savings",
                            "amount": 25,
                            "transaction_type": "transfer",
                        },
                    ]
                }
            }
        ),
        encoding="utf-8",
    )
    tool = build_transaction_tools(JsonRepository(tmp_path))[0]

    result = invoke_tool(tool, {"user_id": "userId123"})

    assert result == (
        "Total transactions for userId123: 4 items, Total spending: $40.00"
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
        "Budget evaluation is unavailable for alice: actual spending is "
        "unknown because no transaction records are available."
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
