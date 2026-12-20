# FinanceBot

An educational finance assistant scaffold using mock data. The existing
`agent-1.py` logic has not been migrated; the `src/financebot` modules are
starting points for a future implementation.

## Target stack

- Python 3.12+
- OpenAI Agents SDK and Pydantic
- `Decimal` for monetary calculations, with CAD as the target currency
- `pytest`

Dependency versions are intentionally unpinned until compatibility with
Python 3.12 and the SDK has been verified. Do not put a real API key in this
file or commit a local `.env` file. No environment-file loader or live agent
is implemented yet, so the current scaffold does not need an API key.

## Project layout

- `src/financebot/`: application package and future modular implementation
- `data/mock_data/`: supplied educational JSON fixtures
- `tests/`: future unit and integration tests
- `docs/`: Phase 1 architecture and decision records

## Local setup

Requires Python 3.12 or later. From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

The dependency declarations are unpinned and have not yet been verified
against the Agents SDK, so treat this as preliminary setup until compatibility
is checked.

## Run

```powershell
python -m financebot.main
```

This only confirms that the scaffold is ready. It does not run an agent, make
network calls, or implement financial calculations.

## Tests and quality checks

The `tests/unit` and `tests/integration` directories are currently empty, so
there are no tests to run yet. `pytest` is declared as a development
dependency. Linting and formatting tools are not configured.
