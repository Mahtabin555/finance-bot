# FinanceBot

FinanceBot is an educational personal-finance assistant built with Python,
Pydantic, and the OpenAI Agents SDK. Phase 1 preserves the original script's
four financial tools and three demonstration queries while separating agent,
tool, service, repository, model, and prompt responsibilities.

## Stack

- Python 3.12
- OpenAI Agents SDK `openai-agents==0.28.0`
- Pydantic 2
- `Decimal` monetary calculations
- pytest

## Project layout

```text
src/financebot/
  agent/       Agents SDK agent and demo orchestration
  tools/       Four SDK-facing tool adapters
  services/    SDK-independent financial calculations
  repositories/JSON dataset loading and validation
  models/      Pydantic data structures
  prompts/     FinanceBot system instructions
  main.py      Application entry point
data/mock_data/
tests/unit/
tests/integration/
```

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

```powershell
$env:OPENAI_API_KEY = "your-api-key-here"
```

## Run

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

The transaction and category tools sum mock transaction amounts; category
matching remains case-insensitive. The budget tool calculates actual spending
from that user's transaction records and compares it with `monthly_budget`.
It also compares the transaction total with the budget JSON's stored
`current_month_spending` summary and reports reconciliation differences.
The savings tool calculates the original fractional-month estimate and
formats it to one decimal place.

## Tests

```powershell
python -m pytest
```

Unit tests cover deterministic transaction, budget, and savings behavior.
Integration tests cover repository loading and all four tool adapters. These
tests do not make live OpenAI calls.

## Budget reconciliation and data discrepancy

Transaction-derived spending uses inclusive date bounds. When no range is
provided, all available records for the selected user are included, and the
coverage dates are reported by the reconciliation result. All positive mock
amounts are treated as spending because the supplied JSON has no
income, expense, refund, or currency fields.

For `userId123`, the transaction records sum to `$180.00`, while
`user_budget.json` says `current_month_spending` is `$700.00`. The transaction
total is authoritative for calculated actual spending. The `$520.00`
difference remains an unresolved data-quality discrepancy because the mock
data contains no scope or currency metadata that establishes whether `$700`
represents missing transactions, a broader period, or a different calculation.
No dataset is modified or invented to force a match.

## Phase boundaries

Phase 1 does not add FastAPI, PostgreSQL, Docker, authentication, or
additional agents.
