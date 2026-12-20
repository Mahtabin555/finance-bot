# FinanceBot: Current Architecture

## Scope and evidence

This document describes the files supplied for Phase 1: `agent-1.py` and the
three JSON files inside `mock_data-1.zip`. No repository checkout, dependency
manifest, README, tests, or other application files were supplied. Statements
about the existing implementation below are limited to that snapshot; an
omitted file is not proof that it does not exist elsewhere.

The supplied script identifies the OpenAI Agents SDK (`agents`) and uses
`gpt-4o`. The available evidence does not include installed package versions
or a way to run the application, so runtime behavior beyond the visible code
is described as intended SDK interaction rather than independently verified.

## Repository snapshot

```text
FinanceBot (supplied snapshot)
├── agent-1.py
└── mock_data/
    ├── user_transactions.json
    ├── user_budget.json
    └── savings_goals.json
```

The Python script contains the application, agent configuration, tools, sample
queries, and entry point in one module. The JSON files are mock records keyed
by user ID. The archive has no application configuration or test files.

## Current execution flow

```mermaid
flowchart TD
    A[Run agent-1.py] --> B[main loops over fixed DEMO_QUERIES]
    B --> C[Runner.run_sync sends query to FinanceBot]
    C --> D[Agents SDK and model interpret query]
    D --> E{Choose a registered function tool}
    E -->|Transactions| F[load_user_transactions]
    E -->|Category| G[analyze_category_spending]
    E -->|Budget| H[evaluate_monthly_budget]
    E -->|Savings timeline| I[calculate_savings_timeline]
    F --> J[In-memory JSON data]
    G --> J
    H --> K[In-memory budget JSON data]
    I --> L[Values supplied in tool arguments]
    J --> M[Tool returns formatted text]
    K --> M
    L --> M
    M --> N[SDK returns result.final_output]
    N --> O[Print answer and continue to next demo]
```

### Walk-through in plain language

1. Python executes the module from top to bottom. It sets an API-key
   placeholder, defines a JSON-loading helper, reads all three JSON files,
   defines four tools, creates the agent, and defines three fixed demo queries.
2. The `if __name__ == "__main__"` guard calls `main()` only when this file is
   run as a script. `main()` sends each demo query to the SDK synchronously.
3. The model interprets each natural-language query and can select among the
   registered tools. The SDK makes a selected Python function callable as a
   tool and passes its declared arguments. The tool does the calculation and
   returns text; it does not ask the model to do the arithmetic.
4. The SDK supplies a final response, which `main()` prints. The prompt asks
   the model to use tools and combine their results into a helpful response.

The model chooses whether and how to call tools; it is not the source of truth
for totals, comparisons, or timeline arithmetic. Tool choice is probabilistic,
so a natural-language request is not a guarantee that a particular tool will
be called.

## Functions and important module-level objects

| Name | Responsibility, inputs, and output | Dependencies and observations |
|---|---|---|
| `_load_json(relative_path: str) -> dict` | Joins a path to the directory containing the script, opens the file as UTF-8, parses JSON, and returns the decoded value. | Uses `os.path`, `open`, and `json.load`. The return annotation says `dict`, but parsing does not check the actual JSON shape or field types. File and parse errors propagate. |
| `load_user_transactions(user_id: str) -> str` | Looks up a user's transaction list and returns a count and sum of its `amount` values, or a “No transactions” message. | Reads `TRANSACTION_DATA`; uses dictionary `.get`, Python addition, and string formatting. The code treats every amount as spending and does not filter by date. |
| `analyze_category_spending(user_id: str, category: str) -> str` | Adds amounts whose category matches the requested category without case sensitivity; returns a formatted total or a no-data message. | Reads `TRANSACTION_DATA`; missing category values become an empty string. A user with transactions but no matching category receives a zero total. |
| `evaluate_monthly_budget(user_id: str) -> str` | Looks up a budget, checks that the monthly budget is greater than zero, compares current spending to that budget, and returns a status message. | Reads `BUDGET_DATA`. It uses only `current_month_spending` and `monthly_budget`; stored `remaining_budget` and `spending_percentage` are not consulted. |
| `calculate_savings_timeline(current_savings: float, savings_goal: float, monthly_contribution: float) -> str` | Rejects a contribution at or below zero, reports an already-met goal, otherwise divides the remaining amount by the contribution and formats a month estimate to one decimal place. | Uses only its arguments; it does not read `SAVINGS_DATA`. Inputs are not checked for finiteness or for negative savings/goal values. |
| `main() -> None` | Prints each fixed demo query, runs the configured agent synchronously, prints `result.final_output`, and separates results. | Depends on `DEMO_QUERIES`, `personal_finance_agent`, and `Runner.run_sync`. No local exception handling is present. |

Other module-level objects:

- `TRANSACTION_DATA`, `BUDGET_DATA`, and `SAVINGS_DATA` hold parsed JSON and are
  populated during import.
- `SYSTEM_PROMPT` tells the model the assistant's role, available tasks, and
  that it should use tools and ask for missing information.
- `personal_finance_agent` registers the model, instructions, and four
  `@function_tool` functions with the SDK.
- `DEMO_QUERIES` contains three hard-coded user requests, including one
  multi-part analysis.
- `OPENAI_API_KEY` is assigned a key-shaped placeholder in the supplied
  source. It is not a real credential, but assigning it overwrites any
  externally configured value.

## Data loading and data movement

`_load_json` resolves files relative to `agent-1.py`, not relative to the
process's current working directory. This is a useful property for this
script's file lookup. However, the three reads happen immediately when Python
imports the module. The parsed data is held in module globals for the process
and reused by each tool call; the files are not reread for every query.

The JSON objects use a top-level `users` mapping:

- `user_transactions.json` contains arrays with `date`, `category`, and
  numeric `amount` fields for three sample users.
- `user_budget.json` stores budget, spending, remaining, and percentage
  values for five sample users.
- `savings_goals.json` stores goal name, target, current savings, deadline,
  and progress for five sample users.

The savings file is parsed into `SAVINGS_DATA`, but no function reads it. The
savings tool instead accepts all three numeric values as tool arguments. In
the combined demo query, the goal, current savings, and monthly contribution
are given directly in the request. This means the saved goal names/deadlines
and the calculation are not connected in the supplied implementation.

## Confirmed concerns and possible improvements

“Confirmed” means visible directly in the supplied code or data. “Potential”
means a risk that depends on inputs, use, or a decision not specified in the
snapshot; it is not a claim that a failure has already occurred.

| Area | Confirmed observation | Why it matters / what remains uncertain |
|---|---|---|
| Credential handling | The script hard-codes a placeholder and overwrites `OPENAI_API_KEY` in the process environment. | The shown value is not a secret, but this pattern would replace a real environment-provided key with the placeholder. A real key should be provided outside source control and should not be printed. |
| Import-time I/O | All three JSON files are opened and parsed during module import. | A missing or malformed file can prevent importing the module, including in a test that only wants one calculation. Whether this is inconvenient today depends on how the script is used. |
| Validation | Parsed JSON is trusted; tool lookups use defaults such as `{}`, `[]`, or `0`. | Missing fields can silently look like zero or “no data”; wrong types can raise errors during arithmetic or comparison. The mock files are well-formed examples, not evidence that arbitrary input is validated. |
| Money representation | Monetary JSON values are represented as JSON numbers and calculations use Python numeric addition/division. The savings signature explicitly uses `float`. | Binary floating-point cannot exactly represent many decimal fractions. Current examples format results to two decimal places, but rounding and currency rules are not defined. Integer cents or `Decimal` would make money rules explicit. |
| Transaction semantics | The transaction tool sums every amount and calls it spending; category sums also include any matching record. | The sample records have positive amounts, but treatment of refunds, income, date ranges, currencies, and duplicate transactions is unspecified. Do not silently add those behaviors without requirements. |
| Budget consistency | The file stores redundant derived values (`remaining_budget`, `spending_percentage`), while the tool derives status from only budget and current spending. | No validation checks that stored derived fields agree with the base values. Which values are authoritative is not specified. |
| Savings data and formula | `SAVINGS_DATA` is loaded but unused; the timeline uses caller-provided values. Its formula returns a fractional month rounded to one decimal. | It does not use a stored goal's deadline or progress. If contributions happen only once per month, the number of whole contributions may require rounding up; whether that is the intended meaning is a product decision. |
| Error handling | `_load_json` and `Runner.run_sync` have no local error handling; tools return human-readable strings for some missing/invalid cases. | File, JSON, SDK, network, or model errors can propagate and stop the demo. A future CLI may need clear user-facing errors, but broad catches or silently fabricated results would hide problems. |
| Testability | Calculations, SDK registration, global data loading, prompts, and demo execution share one module. No tests were supplied. | Importing a tool also triggers file reads and SDK imports. There is no evidence that tests do not exist elsewhere; a small unit/integration suite would make behavior repeatable. |
| Tool boundary | Each tool returns formatted prose rather than a typed result. | This is simple for a demo, but the AI/tool boundary mixes calculation results with presentation. Typed values make it easier to test and to reuse calculations; the agent adapter can format them afterward. |
| Runtime behavior | The demo loop uses synchronous calls and no visible retry or timeout policy. | This is straightforward for a small script. If calls are slow or fail, the whole sequence may stop; asynchronous behavior or retries should be added only if actual usage requires them. |

## What should remain deterministic

These are arithmetic and data-access rules, not language-generation tasks:

- Summing transaction amounts and grouping by an exact category rule.
- Comparing spending with a budget and deriving remaining amount or percentage,
  once the authoritative fields and rounding rules are decided.
- Validating savings inputs and computing a timeline, including the rule for
  partial months.
- Parsing and validating dates, amounts, and required fields.

The model is useful for understanding a user's wording, choosing a relevant
tool, asking follow-up questions, and explaining tool results in natural
language. It should not be asked to invent a total or perform the authoritative
financial calculation in prose.

## Assumptions and open questions

- The supplied files are the complete Phase 1 evidence, but may not be the
  complete project.
- The mock records represent educational data only; the snapshot has no
  authentication or authorization layer.
- The JSON examples do not establish how missing users or malformed external
  data should be presented to users.

## Decisions recorded after this snapshot analysis

The project owner selected CAD, date filtering, separate income/expense/refund
classification, saved-goal-based savings calculations with user overrides,
whole monthly contributions rounded up, and no interest or fees initially.
The target stack is Python 3.12, the OpenAI Agents SDK, Pydantic, `Decimal`,
`pytest`, environment-based configuration, and `pyproject.toml`; the compatible
stable SDK/dependency versions must be verified and pinned before
implementation.

These are decisions for the target design, not claims about current behavior:
the supplied script still sums all transaction amounts, does not filter by
date or transaction type, uses floats, accepts savings values as tool
arguments, and does not read the saved goal. The existing data also leaves
implementation details unresolved: transactions have no income/expense/refund
type; the transaction sum for userId123 is `$180` while the budget JSON says
`current_month_spending` is `$700`; and saved goals have no monthly
contribution field. Those differences require explicit treatment rather than
inference during a refactor.

The approved initial rules resolve those design details as follows:

- Treat the supplied category examples as expenses when assigning transaction
  types. Keep expenses and refunds separately displayed; exclude income from
  spending. Define net spending as expenses minus refunds.
- Use inclusive date-range bounds. With no requested range, include all
  available records and report the date coverage represented by those records.
- Initially use `current_month_spending` from the budget JSON as the spending
  value for budget evaluation, and derive remaining budget as
  `monthly_budget - current_month_spending`. Add a `YYYY-MM` budget period.
  Reconcile the userId123 transaction total of `$180` against the stored
  `$700` before changing the spending source.
- Select the saved savings goal for the current user. Allow explicit
  user-provided target and current-savings values to override saved values;
  require the monthly contribution from the user. Round up to whole months
  and do not include interest or fees.

The target remains Python 3.12, Pydantic, `Decimal`, CAD, `pytest`, and
environment-based configuration in `pyproject.toml`. Verify compatible stable
dependency versions, including the Agents SDK, before pinning or implementing
the integration.
