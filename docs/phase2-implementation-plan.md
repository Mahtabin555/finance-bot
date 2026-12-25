# Phase 2: SQLite Persistence Plan

**Status:** Implemented.

## Investigation findings

Before Phase 2, FinanceBot composed `JsonRepository` in its agent and tool
setup. The base branch also introduced typed transaction calculations:
legacy JSON records default to expenses, while explicit expense, income,
refund, transfer, and adjustment values are supported. The fixtures still
omit type values. The four existing tool names remain covered by SDK
integration tests.

Confirmed Phase 1 issues:

- The budget tool can report “on budget” when there are no transaction records;
  it does append a warning, but the status itself is unsupported.
- The JSON repository validates every user's transactions even when a tool
  requests only one user.
- The fixtures contain no explicit transaction type. Preserve their legacy
  expense default and persist explicit types without changing the fixtures.
- The budget service does not import the private helper mentioned in the
  preflight.

The initial unqualified test run resolved an installed package from a
different worktree. Setting `PYTHONPATH` to this checkout's `src` directory
confirmed the actual baseline: 32 tests pass.

## Implementation stages

1. **Repository contract and models**
   - Add a `FinanceRepository` protocol and focused repository exceptions.
   - Give transactions UUID identity and a positive version for stale-write
     detection; persist the optional transaction type while keeping fixture
     fields valid without requiring fixture edits.
   - Add user-scoped read and CRUD operations. Preserve existing JSON load
     methods as compatibility helpers.
2. **SQLite storage**
   - Implement SQLite with `sqlite3`, per-operation connections, foreign keys,
     parameterized SQL, indexed user/date lookups, and explicit schema version
     migrations through `PRAGMA user_version`, including a legacy-safe
     transaction-type migration.
   - Store `Decimal` values as canonical text and dates as ISO-8601 strings.
   - Implement ownership checks, duplicate-ID rejection, and optimistic
     version checks in the repository.
3. **Application integration and import**
   - Add `FinanceService` as the repository-dependent use-case boundary; keep
     calculation functions deterministic and repository-agnostic.
   - Make SQLite the default composition, configurable with
     `FINANCEBOT_DB_PATH`; keep JSON available for sample and test use.
   - Add an explicit atomic JSON importer that refuses a database containing
     any records.
   - Keep the existing four AI tools and their names/purpose unchanged.
4. **Tests and documentation**
   - Add temporary-file SQLite tests for CRUD, user isolation, validation,
     duplicate IDs, stale updates, rollback, and reopening the database.
   - Test JSON/SQLite service and tool compatibility, import safety, exact
     decimal persistence, and the no-transactions budget correction.
   - Update README, architecture documentation, and an ADR; leave mock
     datasets unchanged.

## Key decisions and trade-offs

- **Protocol rather than a base class:** callers need a small typed contract,
  not inheritance or a storage framework.
- **UUID identity:** fixture records have no IDs, so the model supplies a UUID
  when one is absent. SQLite makes that ID unique. Re-submitting the same
  identified transaction is rejected; identical amounts/dates/categories with
  different IDs remain valid because the project defines no natural duplicate
  rule.
- **Optimistic concurrency:** each update must include the transaction's
  current version. A successful update increments it, preventing stale writes
  from silently overwriting newer data.
- **Decimal text storage:** SQLite `REAL` is floating-point and unsuitable for
  exact monetary round-trips. Decimal strings preserve the model's exact
  value; dates use ISO strings, which remain sortable and parseable.
- **Migrations:** a small ordered schema-version mechanism is enough for this
  local application; no additional dependency or destructive schema reset is
  needed.
- **JSON behavior:** the JSON adapter remains a sample-data implementation;
  writes are in-memory and never modify committed fixture files.
- **User isolation:** every transaction query/update/delete includes both the
  requested user ID and transaction ID. This is repository-level scoping, not
  authentication.

## Files expected to change

- Add repository protocol, SQLite repository, importer, and finance service.
- Update transaction model, JSON repository, repository package exports,
  agent/tool composition, entry point, and budget tool behavior.
- Add SQLite repository, service, importer, and tool integration tests.
- Update README and current/proposed architecture docs; add ADR-002.
- Add a database ignore rule; do not change data fixtures or runtime
  dependencies.

## Definition of done

All Phase 2 requirements in the task are implemented; the original four tools
remain registered; persistence survives closing and reopening SQLite; importer
and CRUD tests use temporary databases; all tests pass when run against this
checkout; compilation and `git diff --check` pass; docs describe the actual
storage and migration behavior.
