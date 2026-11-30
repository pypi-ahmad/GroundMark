# Testing

## Runner and Location

- **Framework**: pytest 9.1.1
- **Test directory**: `tests/`
- **Run command**: `uv run --locked python -m pytest tests -q --import-mode=importlib`
- **CI**: runs on every PR and push to `main` (`.github/workflows/ci.yml`)
- **Coverage threshold**: none configured

## Test File Inventory

| File | Covers |
|------|--------|
| `test_chat.py` | Chat answer + verification flow |
| `test_cli.py` | CLI argument parsing and dispatch |
| `test_cli_extraction.py` | CLI extraction end-to-end |
| `test_config.py` | Env var parsing, ConfigError, URL/host validation |
| `test_diagnostics.py` | PageDiagnostic population, safe_identifier, filter_annotations |
| `test_graph.py` | LangGraph pipeline node functions, run_graph |
| `test_layout_detector.py` | ONNX runtime init, CUDA/CPU fallback |
| `test_layout_evaluation.py` | Recorded layout evaluation metrics |
| `test_layout_integration.py` | V3 layout + parsing integration |
| `test_layout_reconcile.py` | Box-to-block matching, policy logic |
| `test_layout_structure.py` | Pydantic layout model validation |
| `test_launcher.py` | Streamlit launcher subprocess args |
| `test_markdown.py` | Block-to-Markdown rendering |
| `test_output_names.py` | Output basename reservation |
| `test_parse.py` | Per-page parse flow |
| `test_preprocess.py` | Source validation, page rendering |
| `test_prompt_evaluation.py` | Prompt evaluation fixtures |
| `test_prompts.py` | Runtime prompt loading |
| `test_resolution_evaluation.py` | Sol resolution evaluation records |
| `test_resource_limits.py` | Resource limit enforcement |
| `test_ui_diagnostics.py` | UI diagnostic display |
| `test_usage.py` | Token usage accounting |
| `test_v3_completion.py` | V3 integration completion checks |
| `test_annotate.py` | Annotation overlay logic |
| `test_evaluate_reconciliation.py` | Reconciliation evaluation |

## Fakes and Mocking Strategy

| Fake | Used for |
|------|----------|
| `tests/fake_llm.py` | Replaces real LLM calls; returns pre-canned structured responses |
| `tests/fake_layout.py` | `FakeLayoutRuntime`; replaces ONNX inference |

**Key fixture** (`conftest.py`):
- `forbid_native_layout_initialization` (autouse): raises `pytest.fail` if any test triggers real ONNX model init. Prevents accidental weight downloads or GPU calls in the test suite.
- `fake_layout_runtime`: injects `FakeLayoutRuntime` via `monkeypatch` into `src.parse` and `src.layout_detector`.

Mocking approach: `monkeypatch` (pytest built-in) for module-level singletons. No `unittest.mock` or `MagicMock` patterns observed.

## Integration vs. Unit Split

- All tests are offline: no live API calls, no model weights required, no paid calls.
- Base install (`uv sync --locked`) is sufficient for all tests; `--extra layout` is not required.
- Without the layout extra, V3 inference uses the documented parsing fallback.

## Assertions

Standard pytest `assert` statements. No third-party assertion library.

## Test Data / Fixtures

- `tests/fixtures/chat-evaluation.md`: recorded chat evaluation fixture.
- Inline `pytest.fixture` functions for state setup; no shared fixture files beyond `conftest.py`.
