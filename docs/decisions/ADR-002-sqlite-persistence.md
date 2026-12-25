# ADR-002: SQLite Persistence with a Shared Repository Contract

- **Status:** Accepted and implemented
- **Date:** 2026-12-25
- **Scope:** Local persistence for FinanceBot Phase 2
- **Supersedes:** The JSON-only storage direction in ADR-001

## Context

Phase 1 loads mock financial data from JSON through `JsonRepository`. Tool
adapters read repository data, while calculation services are deterministic
functions. Phase 2 needs persistent transaction CRUD and user-scoped access
without changing the four existing AI tools or adding a runtime dependency.

The transaction fixtures contain date, category, and amount, but no explicit
type, currency, or natural duplicate key. Phase 1 defines legacy records as
expenses and supports typed expense, income, refund, transfer, and adjustment
records. Phase 2 must persist that type without changing the mock fixtures.

## Decision

1. Define a small `FinanceRepository` protocol for user-scoped transaction
   CRUD and budget/savings-goal access.
2. Implement `SQLiteRepository` with the standard-library `sqlite3` module;
   use it by default in application composition. Accept a database path from
   `FINANCEBOT_DB_PATH`, defaulting to `data/financebot.sqlite3`.
3. Keep `JsonRepository` as a compatible sample/test adapter. Its mutations
   are in-memory and do not write to fixture files.
4. Use UUID transaction IDs and integer record versions. A repeated ID for
   the same user is rejected; updates/deletes require the expected version.
5. Store `Decimal` values as text and dates as ISO-8601 strings. SQLite
   floating-point `REAL` is not used for money.
6. Enforce ownership in every transaction query/update/delete by matching
   both user ID and transaction ID. This is repository scoping, not
   authentication.
7. Use `PRAGMA user_version` for ordered schema migrations. The first
   migration creates users, transactions, budgets, savings goals, constraints,
   and a user/date transaction index. A second migration adds transaction type
   with an `expense` default so version 1 data remains valid.
8. Provide an explicit JSON importer that validates through the existing
   models, imports all records atomically, and refuses a database containing
   any records.
9. Keep the existing four tools and deterministic calculation behavior.
   When no transactions exist, the budget tool must report that status cannot
   be determined rather than assert “on budget.”

## Rationale and trade-offs

- **SQLite is proportional to this application.** It supports durable local
  storage and transactions without a server or dependency. It is appropriate
  for the single-process portfolio app, but does not supply multi-user
  authentication or production deployment controls.
- **A protocol keeps storage replaceable.** Services need repository
  operations, not SQL statements or JSON file paths. A protocol is less
  machinery than an abstract base class or plugin framework.
- **Decimal text preserves exact values.** SQLite's numeric floating-point
  representation can round monetary values. Converting a `Decimal` to and
  from its string form preserves the exact decimal value, including scale.
- **UUID identity avoids inventing a natural key.** Two legitimate
  transactions may share date, category, and amount. Duplicate submissions
  are therefore identified by a reused transaction UUID, not by comparing
  financial fields.
- **Optimistic versions prevent lost updates.** An update built from an older
  version fails explicitly instead of overwriting the newer record.
- **Small migration mechanism avoids extra dependencies.** Schema upgrades
  add ordered migrations and never drop/recreate existing tables. Alembic is
  unnecessary for the initial local schema.

## Consequences

- The first application run creates an empty database. Developers seed it
  once with `python -m financebot.repositories.json_importer`; the importer
  will not overwrite an existing database.
- Tests use temporary database files and do not write into project fixtures.
- The repository enforces ownership only when callers provide the user ID.
  Authentication and trusted identity mapping remain future work.
- Current calculations use the existing transaction-type policy. Legacy
  fixture records default to expenses; no type values are invented in the
  source JSON.
