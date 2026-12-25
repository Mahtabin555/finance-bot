# FinanceBot

FinanceBot is an educational personal-finance assistant built with Python,
Pydantic, and the OpenAI Agents SDK. Phase 2 adds SQLite persistence while
preserving the original four financial tools and three demonstration queries.
Agent orchestration, tool adapters, repository-backed services, models, and
prompts remain separate.

## Stack

- Python 3.12
- OpenAI Agents SDK `openai-agents==0.28.0`
- Pydantic 2
- `Decimal` monetary calculations
- SQLite via Python's standard-library `sqlite3`
- pytest

## Project layout

```text
src/financebot/
  agent/       Agents SDK agent and demo orchestration
  tools/       Four SDK-facing tool adapters
  services/    SDK-independent financial calculations
  repositories/SQLite persistence, repository contract, JSON importer
  models/      Pydantic data structures
  prompts/     FinanceBot system instructions
  main.py      Application entry point
data/mock_data/
data/          Local SQLite database (ignored by Git)
tests/unit/
tests/integration/
```

SQLite is the default repository. Its path can be set with
`FINANCEBOT_DB_PATH`; otherwise it uses `data/financebot.sqlite3`. JSON remains
available as a read-only fixture source with in-memory repository writes.
Neither the importer nor tests modify the checked-in mock datasets.

## Setup

Requires Python 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in your environment or local `.env` setup. Never commit
the key. Unit and integration tests do not use the API.
The application loads `.env` at startup without overriding an existing exported
`OPENAI_API_KEY`.

```powershell
$env:OPENAI_API_KEY = "your-api-key-here"
```

## Run

To seed a new, empty SQLite database from the checked-in sample data, run the
explicit importer once:

```powershell
python -m financebot.repositories.json_importer
```

The importer atomically copies transactions, budgets, and savings goals. It
refuses to run if the database already contains any records; back up or choose
a separate empty database rather than overwriting existing data.

Set a custom database path before importing or running the app:

```powershell
$env:FINANCEBOT_DB_PATH = "C:\path\to\financebot.sqlite3"
```

Then run the live demo:

```powershell
python -m financebot.main
```

Without `OPENAI_API_KEY`, the command exits safely after reporting that the key
is missing. With a key configured, it runs the original three demonstration
queries synchronously.

## Preserved financial tools

- `load_user_transactions(user_id)`
- `analyze_category_spending(user_id, category)`
- `evaluate_monthly_budget(user_id)`
- `calculate_savings_timeline(current_savings, savings_goal, monthly_contribution)`

The transaction summary, category, and budget calculations share a net
spending policy: expenses increase spending, refunds reduce it, and income,
transfers, and adjustments are excluded. Net spending is not reported below
zero. Legacy transactions without a type are treated as expenses; adjustments
are excluded until their financial meaning is defined. Category matching
remains case-insensitive. The budget tool calculates actual spending from that
user's transaction records and compares it with `monthly_budget`.
It also compares the transaction total with the budget JSON's stored
`current_month_spending` summary and reports reconciliation differences.
Currency and reporting-period fields are not present in the supplied JSON.
The Phase 1 implementation therefore describes both sources as assuming USD
for the intended mock reporting period, but it does not infer or invent scope
metadata that the datasets do not provide.
The savings tool calculates the original fractional-month estimate and
formats it to one decimal place.

Transaction CRUD is available through `FinanceService` and the repository
contract. Each transaction has a UUID and version; updates require the
expected version, and repository reads/updates/deletes are scoped by user ID.
The transaction type is also persisted. This is data-layer ownership
enforcement, not authentication.

## Tests

```powershell
python -m pytest
```

Unit tests cover deterministic transaction, budget, and savings behavior.
Integration tests cover JSON and SQLite persistence, import safety, CRUD,
repository isolation, and all four tool adapters. These tests do not make live
OpenAI calls.

## Budget reconciliation and data discrepancy

Transaction-derived spending uses inclusive date bounds. When no range is
provided, all available records for the selected user are included, and the
coverage dates are reported by the reconciliation result. The supplied
transaction fixture contains only positive amounts and no type field, so those
legacy records default to expenses. Typed records apply the net spending rules
described below.

For `userId123`, the transaction records sum to `$180.00`, while
`user_budget.json` says `current_month_spending` is `$700.00`. The transaction
total is authoritative for calculated actual spending. The `$520.00`
difference remains an unresolved data-quality discrepancy because the mock
data contains no scope or currency metadata that establishes whether `$700`
represents missing transactions, a broader period, or a different calculation.
No dataset is modified or invented to force a match.
If a user has no transaction records, actual spending is unknown and the
budget tool does not return an on-budget or over-budget conclusion.

The supplied datasets do not state their currency or reporting period. Phase 1
uses `$`/USD only as a display assumption for the mock data and never adds
currency or month fields to the JSON. Therefore, the `$180` versus `$700`
comparison is a numerical discrepancy report, not proof both values cover the
same currency or reporting period.

## Transaction type semantics

The Pydantic transaction model supports legacy expense records and typed
`expense`, `income`, `refund`, `transfer`, and `adjustment` transaction types.
Legacy records without a type remain expenses. Spending calculations:

- Add expenses.
- Reduce spending for refunds.
- Exclude income and transfers.
- Exclude adjustments until their semantics are defined.

The SQLite schema stores the transaction type. Version 2 adds the column with a
legacy-safe `expense` default, so existing version 1 databases migrate without
losing records. Current mock records retain the legacy expense behavior.

## Phase boundaries

The project remains a local, single-process application. Phase 2 does not add
FastAPI, PostgreSQL, Docker, authentication, or additional agents.
