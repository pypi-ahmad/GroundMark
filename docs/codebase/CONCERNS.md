# Known Concerns

## TODOs / FIXMEs / HACKs

None found in production source (`src/`). Scan confirmed zero occurrences.

## High-Churn Files (last 90 days)

| File | Commits | Note |
|------|---------|------|
| `README.md` | 15 | Documentation; expected churn |
| `docs/RUNBOOK.md` | 15 | Documentation |
| `docs/CONTRIBUTING.md` | 11 | Documentation |
| `src/graph.py` | 7 | Pipeline entry point; layout integration work |
| `src/layout.py` | 7 | Layout Pydantic models; actively evolving |
| `src/parse.py` | 7 | Per-page parsing; V3 integration |
| `src/ui/app.py` | 7 | UI; layout readiness, diagnostics display |
| `src/annotate.py` | 6 | Annotation rendering |
| `tests/test_ui_diagnostics.py` | 7 | Tracking UI diagnostic changes |

`src/layout.py` and `src/parse.py` are the highest-churn production modules and the most likely sources of future defects.

## Large Files / Mixed Responsibilities

- `src/layout.py` (~490 lines): holds all Pydantic layout types plus reconciliation policy models. Single responsibility is well-defined (layout data contracts), but it is the largest module.
- `src/ui/app.py` (~340+ lines): combines UI rendering, layout preflight, graph invocation, and chat. Standard for Streamlit apps but hard to unit-test in isolation.
- `src/parse.py` (~340+ lines): per-page orchestration touching layout, LLM, reconciliation, and diagnostics. Cross-cutting coordinator.

## Sequential Processing

`MAX_PARALLEL_PAGES = 1` (src/parse.py line 44). Pages are processed one at a time. This is a deliberate simplification. Parallelization would require thread-safe layout runtime access and concurrent LLM rate-limit management.

`ponytail: serial page loop, parallelizable if throughput matters and rate limits allow`

## Hardcoded Values

| Value | Location | Note |
|-------|----------|------|
| Default port 5805 | `src/cli.py` | Intentional default; overridable via `--port` |
| 192 DPI render, no long-edge cap | `src/preprocess.py` | Matches DocLayout reference pipeline |
| `max_retries=0` | `src/llm.py` | No SDK retry; failures surface immediately |
| 180 s LLM timeout | `src/llm.py` | Hardcoded; covers long reasoning responses |
| Reasoning effort hardcoded `medium` | `src/llm.py` | Not configurable; `REASONING_EFFORT` env var removed |
| 32,768 output-token cap | `src/config.py` | Overridable via `GROUNDMARK_MAX_PARSE_OUTPUT_TOKENS` |
| `document_context` accumulation removed | `src/parse.py` | Pages are parsed independently (Step 1 of DocLayout accuracy transfer) |

## Security Considerations

- **No auth on the UI**: Streamlit is loopback-only by policy (enforced in `config.py`), not by authentication. Anyone who can reach the loopback interface can use the app.
- **Prompt injection**: Chat verification reduces but cannot prevent all injection attacks. Explicitly documented in README.
- **Raw error exposure**: prevented by the `safe_identifier` allowlist. No raw provider text in diagnostics.
- **API key**: never logged or persisted. `GROUNDMARK_ENV_LOADED` flag prevents re-loading after CLI already loaded it.
- **File access**: input file must be outside the output directory (enforced in CLI). No path traversal protection beyond this in the UI upload flow. [ASK USER]: Is there a plan for upload path sanitization?

## Performance Patterns

- **In-memory extraction state**: `ParseResult` and all artifacts are held in memory during a run. Very large documents (many pages with figures) could exhaust RAM.
- **Single ONNX runtime per process**: correct for single-process use; becomes a bottleneck if multiple concurrent requests are needed (not currently a scenario).
- **No caching of parsed results**: each Parse click re-runs inference from scratch. The UI preserves results only until the next Parse click.

## Dependency Risks

- `onnxruntime-gpu[cuda,cudnn]==1.30.0` pins CUDA toolkit compatibility. Upgrading CUDA on the host may break inference without an `onnxruntime-gpu` update.
- `openai==3.13.0` is a major version; LangChain integration may lag OpenAI SDK releases.
- Python `>=3.14` is required. As of November 2026 this is the latest Python release series; some deployment environments may not have it.

## Intent vs. Reality Gaps

- **Detailed layout (experimental)**: enabled via `--detailed-layout` / UI checkbox. The 5-page pre-V3 evaluation showed marginal F1 gain with new transcription errors introduced. No post-V3 measurement reported. Use with caution.
- **Review flags vs. accuracy**: reconciliation match/review counts are explicitly not accuracy measurements (stated in README and docs/LAYOUT-V3.md).
- **`schema_version: 2`**: legacy JSON without `schema_version` loads via `load_legacy` validator. No migration tool for very old artifacts.
