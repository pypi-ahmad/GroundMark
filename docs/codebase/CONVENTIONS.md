# Coding Conventions

## File and Module Naming

- All Python source files: `snake_case.py`
- No package aliases or barrel exports; each module is imported by its full path (`from src.diagnostics import PageDiagnostic`)
- Test files: `test_<subject>.py` in `tests/`; fakes: `fake_<subject>.py`

## Python Naming

| Category | Convention | Example |
|----------|------------|---------|
| Classes / Pydantic models | `PascalCase` | `ParseResult`, `PageDiagnostic`, `ReconcilePolicy` |
| Functions and methods | `snake_case` | `run_graph`, `parse_document`, `layout_failure_diagnostic` |
| Module-level constants | `UPPER_SNAKE_CASE` | `DEFAULT_MODEL`, `PARSING_MODELS`, `MAX_PARALLEL_PAGES` |
| Private helpers | `_snake_case` prefix | `_build_llm`, `_invoke_structured`, `_layout_error` |
| Private Pydantic validators | `_snake_case` prefix | `_check_xyxy`, `_bounded_blocks` |
| Type aliases | `PascalCase` | `Point`, `MatchReason`, `ReviewFlag` |

## Imports

- Explicit, no star imports.
- Standard library imports first, then third-party, then `src.*`. Ruff enforces import ordering.
- `from __future__ import annotations` present in modules with forward-reference type hints.
- Circular-import-sensitive imports (e.g., `src.layout_detector` inside `src.diagnostics`) deferred to function scope.

## Error Handling

- LLM-layer errors: always raised as `ExtractionCallError(PageDiagnostic)`; never propagate raw exception text.
- Config errors: `ConfigError(ValueError)` from `src/config.py`; raised by all env-var readers.
- Layout errors: `LayoutModelUnavailable` with `.code` attribute (matches `LayoutCode` literal).
- Application errors in reconciliation: `ReconciliationInvariantError`; caught in `parse.py` and turned into a diagnostic.
- General extraction failure: `node_parse` catches `Exception` and returns `parse_failed` state; extraction continues.

## Pydantic Model Conventions

- `model_config = ConfigDict(extra="forbid")` on every model that could receive untrusted data.
- `frozen=True` on internal metadata models (`_LayoutMetadata` subclasses).
- No Python field defaults on models sent as strict JSON schemas to OpenAI (required by strict mode).
- `model_copy(update=...)` used instead of mutation on frozen/immutable models.
- Validators named `_check_<field>` for field validators, `validate_<role>` for model validators.

## Logging

- No logging library used. Progress output goes to `stderr` via `print(...)`.
- LangGraph custom stream events carry safe local status values only (phase, counts, codes). Page content never enters progress messages.
- `[ADE]` prefix on `print` calls in `src/graph.py` node functions.

## Docstrings

- Google-ish style with `Args:`, `Returns:`, `Raises:` sections.
- Module-level docstrings explain the module's invariants and name the "must not" constraints.
- `Next:` comments at module top point to the next module in the reading order.

## Security Conventions

- `safe_identifier(value)` gates all string values entering `PageDiagnostic` from API responses.
- `OPENAI_BASE_URL` validated: HTTPS required; HTTP only for loopback.
- UI bind restricted to loopback by `validate_loopback_host`.
- `GROUNDMARK_ENV_LOADED` env flag prevents double-loading `.env` after CLI already loaded it.

## Linter / Formatter

Ruff (default config) is used for linting and formatting; ty for type checks. Both are dev dependencies in `pyproject.toml`. Run with `uv run ruff check src` and `uv run ty check src`.
