# ADR-001: Keep FinanceBot Modular and Single-Process

- **Status:** Accepted for the initial architecture; storage choice superseded by ADR-002
- **Date:** 2026-12-19
- **Scope:** Initial application architecture for the educational FinanceBot

## Context

The supplied snapshot is a small Python script that configures an OpenAI
Agents SDK agent, registers four function tools, loads three mock JSON files,
and runs fixed demo prompts. Data access, tool adapters, deterministic
calculations, prompts, SDK setup, and console output are all in `agent-1.py`.

The calculations are understandable, but import-time file reads and module
globals couple them to local files. JSON is parsed without schema validation.
The source assigns an API-key placeholder to the process environment, and the
savings-goal file is loaded but not connected to the savings calculation.
There is no evidence in the supplied snapshot of test or dependency
configuration.

FinanceBot is described as an educational portfolio project using mock data,
not a real financial service. Its likely needs are clarity, safe local setup,
predictable calculations, and a codebase a junior developer can explain.

## Decision

Adopt a small, single-process layered structure:

1. Keep the entry point responsible for startup and displaying the response.
2. Keep the Agents SDK agent and prompt configuration in an orchestration
   area.
3. Expose thin function-tool adapters to the agent.
4. Put financial calculations and business rules in plain deterministic
   service functions.
5. Centralize JSON access and boundary validation in a small repository.
6. Represent validated records with simple typed models.
7. Test calculations independently of the model, then test wiring with
   controlled integration tests.
8. Keep mock data, documentation, and local configuration examples outside
   application logic.
9. Target Python 3.12, Pydantic validation, `Decimal` monetary values, CAD,
   `pytest`, environment-based configuration, and `pyproject.toml`.
10. Use saved savings goals as defaults, allow user-provided values to
    override them, round timelines up to whole monthly contributions, and
    initially exclude interest and fees.
11. Represent income, expenses, and refunds separately, support transaction
    date filtering, and derive remaining budget as budget minus spending.
    Verify and pin a stable Agents SDK release compatible with Python 3.12
    before implementation.

Begin with the simplest viable implementation: functions and focused modules
are enough. Do not introduce abstract interfaces or classes unless a concrete
need (such as a second data source) appears.

## Rationale

**Problem — one module has several unrelated responsibilities.** A learner
must understand file paths, JSON, arithmetic, tool decorators, model
instructions, and demo flow in the same file.

**Decision — separate code by reason to change.** A prompt edit should not
require touching a budget formula; a calculation test should not read files
or import the model runner.

**Why it is better —** Boundaries make responsibilities visible and allow
deterministic behavior to be tested cheaply. For example, a test can pass
three grocery transactions to a category-total service without an API key.

**Trade-off —** There are more modules and dependency wiring to learn. Keep
the layers shallow, avoid one-class-per-function design, and move code only
when the separation improves testability or clarity.

**Problem — financial totals should not vary with model output.**

**Decision —** The model interprets requests and explains results; ordinary
Python services validate data and calculate totals, budget status, and savings
timelines.

**Why it is better —** The same input produces the same result and can be
covered by unit tests. For example, a request phrased in different ways may
select the category tool, but both calls use the same deterministic sum.

**Trade-off —** Tool selection and natural-language explanations can still
vary. Validate tool inputs and do not treat model prose as authoritative
financial data.

**Problem — JSON decoding alone does not ensure valid records.**

**Decision —** Validate records at the repository/data boundary, with a
focused JSON repository that can be replaced by in-memory data in tests.

**Why it is better —** Invalid records fail with context instead of becoming
silent zeros or surfacing later as confusing arithmetic errors. A local
repository is sufficient for the three mock files.

**Trade-off —** Validation adds code and requires an explicit policy for a
bad record. Start with required fields and types; do not build a generic
storage framework before another storage backend is needed.

**Problem — binary floats and untyped JSON can make money rules unclear.**

**Decision —** Use Pydantic models at the JSON boundary and `Decimal` for
money, with CAD as the target currency.

**Why it is better —** Invalid records can be reported at the data boundary,
and decimal amounts can be calculated without binary-float approximation.
For example, adding `Decimal("82.40")` and `Decimal("15.75")` yields the
exact `Decimal("98.15")`.

**Trade-off —** The project takes on Pydantic and needs deliberate JSON
decoding; constructing `Decimal` from a float would undermine the choice.
The existing JSON has no currency field, so CAD is a project-level assumption
until the data format says otherwise.

**Problem — source code should not supply or overwrite credentials.**

**Decision —** Read the key from the environment or the SDK's supported
configuration, provide only a placeholder in `.env.example`, and ignore
local `.env` files.

**Why it is better —** Developers can configure their own environment without
committing a working secret. This also avoids the current behavior of
replacing an externally configured key with a literal placeholder.

**Trade-off —** A developer must configure a local variable before a live
model call. Unit tests should not require it.

## Alternatives considered

### Keep the single script

- **Advantage:** Minimal files and setup; easy to run for a tiny demonstration.
- **Disadvantage:** The current combination of import-time I/O, global data,
  SDK setup, and calculations makes isolated tests and future changes harder.
- **Assessment:** Reasonable for a throwaway snippet, less suitable for the
  stated portfolio and learning goals.

### Add only tests around the current module

- **Advantage:** Smallest immediate change and a useful first step.
- **Disadvantage:** Importing the module still reads all JSON files and brings
  in SDK setup; tests would have to work around that coupling.
- **Assessment:** Valuable as an initial milestone if desired, but does not
  remove the root boundary problem. A gradual extraction can preserve small
  steps.

### Use a database and a larger web/service framework now

- **Advantage:** Could support a deployed multi-user service if those
  requirements existed.
- **Disadvantage:** Adds operational, security, migration, and configuration
  complexity without solving a present requirement in this local mock-data
  demo.
- **Assessment:** Not selected. Revisit only when a real deployment or
  persistence need is defined.

### Split into microservices

- **Advantage:** Independently deployable services can help teams scale
  ownership or workloads with distinct operational needs.
- **Disadvantage:** Requires network communication, service discovery,
  deployment/monitoring, authentication between services, and distributed
  error handling. It would complicate a project that currently runs one
  process and reads local files.
- **Assessment:** Not selected. There is no independent deployment,
  availability, scaling, or team-boundary requirement. Modules provide
  adequate separation without a network boundary.

## Consequences

### Positive

- Financial calculations can be tested without an API key or model call.
- JSON parsing and validation have a clear owner.
- The AI integration is a replaceable adapter rather than the owner of
  financial rules.
- Prompts and configuration are easier to inspect without mixing them into
  calculations.
- A future database or CLI/UI can be considered without first rewriting every
  calculation.

### Negative and trade-offs

- Developers must understand a few more folders and pass dependencies during
  startup.
- Validation and money representation choices need to be made explicitly.
- More test fixtures and documentation will need maintenance.
- Separating modules does not make an educational demo production-safe. It
  still lacks requirements and controls such as user authentication,
  authorization, privacy policy, operational monitoring, and financial-domain
  review.

## Approved initial data rules

- Classify the supplied category examples as expenses. Display gross expenses
  and refunds separately, exclude income from spending, and calculate net
  spending as expenses minus refunds.
- Date-range bounds are inclusive. With no requested range, include all
  available records and report their date coverage.
- Use transaction records as the source for calculated actual spending.
  Budget JSON supplies the allocation and stored summary. Reconcile
  transaction-derived spending against `current_month_spending` and report
  mismatches explicitly without changing datasets. The userId123 `$180`
  versus `$700` difference remains unresolved data-quality information until
  scope or currency metadata is available.
- Use the saved goal keyed by the current user. Explicit target and
  current-savings values may override saved values; the monthly contribution
  must be provided by the user. Round up to whole months, with no interest or
  fees.

The target stack remains Python 3.12, Pydantic, `Decimal`, CAD, `pytest`,
environment-based configuration, and `pyproject.toml`. Verify compatibility
and stable versions for the Agents SDK and other dependencies before pinning
them or beginning implementation.

## Approval boundary

This ADR records the approved target direction. It does not claim that
application code has been changed. Resolve the remaining questions that affect
financial semantics and verify compatible dependency versions before
implementing those behaviors.
