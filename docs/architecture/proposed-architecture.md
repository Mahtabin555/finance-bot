# FinanceBot: Proposed Architecture

## Goal and scope

Keep FinanceBot a small Python application while making financial rules easy
to test and keeping the model away from authoritative arithmetic. Phase 2 now
uses SQLite for persistence while retaining JSON fixtures as an explicit
import source. This remains a single-process portfolio project, not a
production banking service; no web framework or generic plugin system is
needed.

## Suggested project structure

```text
finance-bot/
├── src/
│   └── financebot/
│       ├── agent/
│       ├── tools/
│       ├── services/
│       ├── repositories/
│       ├── models/
│       ├── prompts/
│       └── main.py
├── data/
│   └── mock_data/
├── tests/
│   ├── unit/
│   └── integration/
├── docs/
│   ├── architecture/
│   └── decisions/
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md
```

The Phase 1 migration established the listed source directories. Phase 2 adds
the repository contract, SQLite implementation, and explicit JSON importer.

## Approved technology and behavior direction

The following choices describe the modular implementation and its current
direction.

- Storage composition and persistence are implemented as described here.
  Saved savings-goal defaults remain proposed behavior; the savings tool still
  accepts values as arguments. Transaction-type fields and calculations are
  implemented, with legacy mock records defaulting to expenses.

- **Language:** Python 3.12.
- **AI:** OpenAI Agents SDK `openai-agents==0.28.0`, retaining the existing
  integration.
- **Architecture and storage:** Modular, single-process application using a
  repository protocol, SQLite by default, and JSON fixtures for import/testing.
- **Validation:** Pydantic models at data boundaries.
- **Money and currency:** `Decimal` for monetary values; CAD as the target
  currency.
- **Testing and project configuration:** `pytest`, environment-based
  configuration, and `pyproject.toml`.
- **Savings (proposed):** Read the selected goal from saved data, allow
  user-provided values to override saved values, report whole monthly
  contributions rounded up, and exclude interest and fees initially.
- **Transactions (current behavior):** Expenses increase spending, refunds
  reduce it, and income, transfers, and adjustments are excluded. Net spending
  is clamped to zero. Legacy JSON records default to expenses. Date bounds are
  inclusive; by default, include all available records and report coverage.
- **Budget:** Transaction records are the source for calculated actual spending.
  Budget JSON supplies allocation and stored-summary values. A reconciliation
  result compares the transaction total with `current_month_spending`,
  preserves both values, and reports a match, mismatch, missing transactions,
  or an empty date range without modifying JSON.

Some implementation details remain open below. In particular, the supplied
transaction records do not identify their type, and the budget file's
`current_month_spending` does not match the sum of the supplied transactions
for the same user. Do not infer a new source of truth from those examples.

## Dependency direction

```mermaid
flowchart TD
    U[User / demo input] --> M[main.py]
    M --> A[agent orchestration]
    A --> P[prompts]
    A --> T[function tools]
    T --> S[deterministic services]
    S --> R[repositories]
    R --> D[(SQLite database by default)]
    R -. sample/import .-> J[mock JSON files]
    R --> V[validated models]
    S --> V
    M --> C[configuration / environment]
    I[unit tests] --> S
    I --> V
    I --> R
    X[integration tests] --> T
    X --> A
```

The arrow means “uses” or “depends on.” Runtime calls move from the entry
point toward tools and services, then toward data access. Dependencies should
not point back upward: a calculation service should not import the AI agent,
and a repository should not depend on prompts. Tests can call lower-level
components directly and can replace dependencies with small fixtures or
fakes.

## Component responsibilities and boundaries

| Component | Belongs here and why it exists | Should not do | May depend on |
|---|---|---|---|
| `main.py` | Application entry point: load configuration, build dependencies, construct/run the agent, and display the final answer. It provides one clear startup path. | Contain financial formulas, JSON parsing details, or the long system prompt. | Agent setup, configuration, and SDK runner. |
| `agent/` | Build and configure the Agents SDK agent, model choice, and tool registration. This keeps model/SDK orchestration in one place. | Calculate budgets or reach directly into JSON files. | Tools, prompts, and SDK. |
| `tools/` | Thin `@function_tool` adapters. Convert validated tool arguments into service calls and turn results into a tool-friendly representation. The SDK-facing boundary belongs here. | Contain the authoritative arithmetic or load files. | Services and SDK tool decorators/types. |
| `services/` | Deterministic calculations and repository-backed use cases such as transaction CRUD and user-specific reads. | Know about `Runner`, model prompts, SQL, or console output. | Models and the repository protocol. |
| `repositories/` | Implement the shared contract with SQLite persistence or the JSON sample adapter; keep SQL and JSON parsing out of services. | Decide what “over budget” means, perform agent orchestration, or silently repair invalid records. | Models, standard library storage APIs, and validation. |
| `models/` | Define Pydantic models for validated transaction, budget, and savings-goal data, plus result types if useful. | Read files, call the AI, or hide business calculations. | Pydantic and standard library types. |
| `prompts/` | Store the system instructions and concise behavior guidance separately so agent wording can be reviewed without editing calculation code. | Claim that the model can replace validation or deterministic rules. | No application layer is required; agent setup reads prompt text. |
| `data/mock_data/` | Educational JSON fixtures that represent sample transactions, budgets, and goals. | Contain code, secrets, or real personal financial information. | Nothing in application code. |
| `tests/unit/` | Fast `pytest` tests of services and validation with small in-memory inputs; no model/network calls. These prove financial rules deterministically. | Depend on API credentials, live service availability, or unrelated test users. | Services and models. |
| `tests/integration/` | Check that repository-to-service and tool/agent boundaries are connected as intended. Prefer fixtures and controlled SDK/model behavior to live calls. | Make the normal test suite depend on an actual paid model call. | Application components and test doubles/fixtures. |
| `docs/architecture/` | Explain current and target structure and data flow. This is for maintainers and learners. | Become an alternative source of executable business rules. | Nothing at runtime. |
| `docs/decisions/` | Record decisions, rationale, alternatives, and consequences in ADRs. It makes later changes understandable. | Replace implementation or require a new tool/framework. | Nothing at runtime. |
| `.env.example` | Show the names of configuration variables, with safe placeholder values, so a developer knows what to configure. | Contain a working API key or real user data. | Human setup; optionally a local environment-file loader if later chosen. |
| `.gitignore` | Exclude local `.env`, caches, virtual environments, and other generated/local-only files from commits. | Be the only safeguard for secrets; developers must still avoid sharing them. | Git. |
| `pyproject.toml` | Declare package metadata, supported Python version, runtime dependencies, and test/lint configuration in one standard project file. | Contain application behavior or credentials. | Python packaging and chosen tools. |
| `README.md` | Explain project purpose, setup, safe mock-data use, how to run tests, and known limitations. | Promise production-grade financial advice or security that is not implemented. | Documentation and project commands. |

### Keep patterns proportional

- **Layered architecture — use a few layers, not a framework.** The current
  script combines model orchestration, data loading, calculations, and
  printing. Separating those responsibilities lets a unit test run the budget
  comparison without importing the SDK. The trade-off is a few more modules
  and files to navigate.
- **Service layer — recommended.** The sums, comparison, and timeline are
  business rules. Putting them in plain Python functions makes their inputs
  explicit and their results testable. It is not necessary to create a
  separate service class for every function; modules with focused functions
  are enough.
- **Repository pattern — keep the contract small.** `FinanceRepository`
  defines the operations used by services; `SQLiteRepository` persists
  records, while `JsonRepository` remains useful for fixtures and sample
  behavior. This avoids storage-specific business logic without introducing a
  generic plugin framework.
- **Models and validation — recommended at the data boundary.** A type
  annotation on `_load_json` does not validate parsed content. Use the
  selected Pydantic models to validate required fields and numeric/date types
  when reading JSON, and report which record is invalid. The cost is a
  dependency and a policy for handling bad records; the project owner chose
  the clearer validation errors as worthwhile for this learning project.
- **AI vs. calculations — keep separate.** The tool is an adapter that exposes
  a service to the model; the service determines the result. This prevents
  different phrasings or model behavior from changing a financial total.
- **Tests — add focused unit tests first.** Test zero/negative inputs,
  missing users, category matching, and representative money values. Then
  add an integration check for JSON loading and tool wiring. The trade-off is
  test maintenance; tests are worthwhile here because financial rules should
  remain predictable when the prompt or SDK setup changes.

## Data and money recommendations

### Load and validate data at a controlled boundary

**Problem:** In the supplied implementation, importing the module reads all
three files, and parsed JSON is trusted. That couples tests and imports to
filesystem state and can turn missing fields into plausible-looking zeros.

**Solution:** Have the repository load data when the application is
constructed or when a repository method is first called. Resolve data paths
from an explicit project/data location, not an accidental current working
directory. Validate each record at that boundary and raise/report a clear
error that identifies the file and record.

**Why it helps:** A bad file fails near the source, and a test can inject a
small in-memory repository rather than preparing global module state.

**Trade-off/example:** Validation and dependency setup add a little code. For
example, a transaction missing `amount` should produce a useful invalid-data
error rather than silently count as `$0.00`. Whether startup validates every
file eagerly or loads one dataset on demand is a small implementation choice;
either is better than hidden import-time reads.

### Make monetary rules explicit

**Problem:** Python `float` is binary floating-point, so values such as some
decimal cents cannot be represented exactly. Formatting to two decimals only
changes display; it does not define calculation and rounding policy.

**Solution:** Use `Decimal` consistently for monetary values and use CAD as
the target currency. Parse JSON decimal values directly as `Decimal` (or
encode monetary values as strings); do not pass through binary `float`.
Define display rounding at the output boundary.

**Why it helps:** Tests can assert exact totals and rounding behavior instead
of relying on approximate binary results.

**Trade-off/example:** `Decimal` requires care not to construct it from a
float, and JSON loading needs a deliberate conversion strategy. For example,
`Decimal("82.40") + Decimal("15.75")` is exactly `Decimal("98.15")`. The
existing `$` formatting must be changed to CAD presentation at the output
boundary; do not imply that the supplied data already carries a currency
field.

### Reconcile savings-goal behavior

**Problem:** The saved goal records include targets, current savings, and
deadlines, but the current timeline calculation is disconnected from those
records.

**Solution:** Load the saved goal through the repository and pass validated
values to the deterministic savings service. User-supplied values override
the corresponding saved values. Calculate remaining savings divided by the
monthly contribution and round up to a whole number of monthly contributions.
Do not include interest or fees in this initial model.

**Why it helps:** One source of truth avoids asking the model to reconcile
duplicated numbers in prose.

**Trade-off/example:** The current JSON has one goal object per user and does
not store a monthly contribution. A contribution therefore still needs to be
provided by the user unless the schema changes. If a user can have multiple
goals, the tool will need an unambiguous selector. Rounding up means a
remaining amount of `$401` with `$200` contributed monthly takes three
contributions, not a 2.0-month estimate.

### Decide transaction and budget semantics

**Problem:** The supplied transaction records have dates, categories, and
positive numeric amounts, but no transaction type. The model defaults those
legacy records to expenses; typed records distinguish income, expenses,
refunds, transfers, and adjustments.

**Solution:** The supplied category examples default to expenses because the
mock records do not identify their type. Typed records apply the net spending
policy. Date bounds are inclusive; with no requested range, include all
available records and report their date coverage. Use transaction-derived
spending as actual spending and compare it with `current_month_spending`
without overwriting either value. Derive displayed remaining budget from the
authoritative calculated spending minus the monthly allocation.

**Why it helps:** Clear rules prevent an architecture refactor from quietly
changing what an existing total means.

**Trade-off/example:** UserId123's three transaction amounts total `$180`,
while the budget file says `current_month_spending` is `$700`; the data does
not establish whether `$700` includes missing transactions, another period,
or a different scope. The reconciliation result reports a `$520` mismatch
and an unresolved data-quality status. It does not invent records or rewrite
JSON. The supplied dates are date-only strings, so no timezone policy is
currently implied.

## API-key and error-handling guidance

The current value is a placeholder, but assigning it to `OPENAI_API_KEY`
overwrites a key that may already be configured outside the script. The
target should read credentials from the environment or the SDK's supported
configuration mechanism, never from committed Python/JSON. `.env.example`
should show only a placeholder variable name/value; `.env` should be ignored.
Do not print key contents or put them in prompts, tool results, or logs.

Handle expected errors narrowly at appropriate boundaries: report invalid
configuration before contacting the model, identify missing/unreadable JSON,
and present a clear message if an SDK call fails. Avoid broad exception
handling that returns an apparently successful financial answer. Tests should
not need a real key or make live model calls by default.

## Suggested testing strategy

1. **Unit tests:** Test service functions using explicit in-memory records.
   Include empty lists, a missing category, case differences, income/expense/
   refund separation, date-range boundaries, zero and negative contributions,
   an already-reached goal, round-up behavior, and exact `Decimal` values.
2. **Repository tests:** Exercise JSON validation and SQLite CRUD, isolation,
   exact decimal round trips, schema versioning, rollback, and reopening a
   temporary database. Keep fixtures local and never use real financial
   records.
3. **Tool/agent integration tests:** Verify tool arguments reach the right
   service and a result can be returned through the SDK boundary. Use the
   SDK's supported test/mocking mechanism or a controlled test double; do not
   make every test call a live model.

Start with unit tests because they are fast, cheap, and directly prove the
financial rules. Add integration tests for wiring rather than duplicating
every arithmetic case through the model.

## Remaining implementation details

- SQLite is the default local store; the explicit JSON importer seeds it from
  the educational mock data and refuses non-empty databases.
- The target language is Python 3.12, with Pydantic, `Decimal`, `pytest`, and
  `pyproject.toml`; the Agents SDK is pinned in `pyproject.toml`.
- CAD is the target currency; the current JSON has no currency field.
- Use the saved goal keyed by the current user. Explicit target and
  current-savings inputs override saved values; the monthly contribution must
  be supplied by the user. Round up to whole months, with no interest or fees.
- SQLite uses Python's standard-library `sqlite3`; no runtime dependency was
  added for persistence.
- The proposed directories can be introduced incrementally; they do not have
  to appear in one large migration.
