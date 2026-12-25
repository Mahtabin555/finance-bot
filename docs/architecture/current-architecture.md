# FinanceBot: Current Architecture

## Scope

FinanceBot is a local, single-process educational application. SQLite is the
default persistent repository. The JSON repository remains available for
sample data, tests, and the explicit initial-data importer. No live model call
is required by the automated tests.

## Runtime data flow

```mermaid
flowchart TD
    U[User query] --> M[main.py]
    M --> A[Agent orchestration]
    A --> T[Four function tools]
    T --> S[FinanceService]
    S --> R[FinanceRepository protocol]
    R --> Q[SQLiteRepository by default]
    Q --> D[(SQLite database)]
    J[JsonRepository] -. fixtures/import .-> Q
    T --> C[Deterministic calculation services]
```

The model selects tools and presents results. Repository access and financial
arithmetic remain deterministic Python operations. `FinanceService` depends on
the `FinanceRepository` protocol; it does not know about SQL, JSON paths, or
database connections.

## Repository implementations

### SQLite

`SQLiteRepository` uses Python's built-in `sqlite3` module. Its path comes from
`FINANCEBOT_DB_PATH`, or defaults to `data/financebot.sqlite3`. It opens a
connection per operation, enables foreign keys on each connection, and uses
parameterized statements. The schema includes users, transactions, budgets,
and savings goals. `PRAGMA user_version` tracks schema migrations; version 2
adds transaction type with an `expense` default for records from version 1.

Transaction money is stored as decimal text, not SQLite floating-point values;
dates use ISO-8601 text. Transactions have UUID identifiers, an integer
version, and a validated type. Reads, updates, and deletes include both user
ID and transaction ID. Updates compare the expected version and increment it,
so a stale record cannot silently overwrite a newer one.

### JSON

`JsonRepository` validates the supplied JSON through the same Pydantic models.
Its targeted `get_transactions(user_id)` reads only that user's transaction
records, so an invalid record for an unrelated user does not block the request.
Writes are held in memory and never alter the checked-in fixtures.

`python -m financebot.repositories.json_importer` imports all JSON records into
an empty SQLite database in one transaction. It refuses any database that
already contains records. Re-running it cannot overwrite or duplicate an
existing database.

## Services and tools

`FinanceService` provides repository-backed reads and transaction CRUD. The
existing calculation modules remain pure: transaction summaries, category
totals, budget evaluation/reconciliation, and savings timelines do not open
files or databases.

The agent still registers exactly these four tools:

- `load_user_transactions`
- `analyze_category_spending`
- `evaluate_monthly_budget`
- `calculate_savings_timeline`

Tool adapters call the service/repository contract and format results. If a
user has no transaction records, the budget tool says the status cannot be
determined rather than claiming the user is on budget.

## Data constraints and limitations

- - The model supports expense, income, refund, transfer, and adjustment types.
  The mock JSON omits type, so those legacy records default to expenses.
  Expenses increase net spending, refunds reduce it, and income, transfers,
  and adjustments are excluded. Net spending is clamped to zero.
- The supplied data has no currency or natural duplicate key. The `$`/USD
  display is only a mock-data assumption, and duplicate detection uses a
  transaction UUID rather than comparing date/category/amount.
- A duplicate transaction ID for the same user is rejected. Identical
  date/category/amount values with different UUIDs are allowed.
- User scoping in repository methods is not authentication. A future phase
  must bind user IDs to authenticated identities before exposing this outside
  the local demo.
- Budget reconciliation still reports the supplied `userId123` transaction
  total of `$180.00` against the stored `$700.00` summary. The datasets are not
  modified to resolve that discrepancy.

## Verification

Repository tests use temporary SQLite files and cover CRUD, ownership scoping,
duplicate IDs, stale updates, rollback, exact decimal round-trips, schema
versioning, reopening the database, and JSON import behavior. Tool tests call
the SDK adapter directly and do not invoke a live model.
