# Technology Stack

## 1) Runtime Summary

| Area | Value | Evidence |
|------|-------|----------|
| Primary language | Python | `pyproject.toml` |
| Runtime version | Python ≥ 3.14 (CI pins 3.14.7) | `pyproject.toml`, `.github/workflows/ci.yml` |
| Package manager | uv 0.12.18 | `.github/workflows/ci.yml` |
| Build system | Hatchling 1.32.4 | `pyproject.toml` `[build-system]` |
| Entry point | `groundmark` console script → `src.cli:main` | `pyproject.toml` `[project.scripts]` |

## 2) Production Frameworks and Dependencies

| Dependency | Version | Role |
|------------|---------|------|
| langchain-openai | 1.6.2 | OpenAI-compatible LLM client |
| langchain-core | 1.6.2 | LangChain base types and messages |
| langgraph | 1.2.11 | Fixed preprocess→parse pipeline graph |
| openai | 3.13.0 | Raw HTTP client used for structured output calls |
| pydantic | 2.13.5 | Model validation for parse results, diagnostics, layout types |
| python-dotenv | 1.2.3 | `.env` loading at startup |
| pillow | 12.3.0 | Image rendering and crops |
| streamlit | 1.63.0 | Web UI |
| pypdfium2 | 5.13.0 | PDF page rendering and page counting |

### Optional `layout` extra (PP-DocLayoutV3 ONNX inference)

| Dependency | Version | Role |
|------------|---------|------|
| huggingface-hub | 1.33.0 | Model weight download/cache |
| opencv-python-headless | 5.0.0.93 | Polygon/contour decoding |
| onnxruntime-gpu | 1.30.0 | CUDA/CPU ONNX inference |
| numpy | 2.5.3 | Array ops for inference output |

## 3) Development Toolchain

| Tool | Purpose | Evidence |
|------|---------|----------|
| uv | Dependency install, sync, build, test runner | `pyproject.toml`, CI |
| pytest 9.1.1 | Test runner | `pyproject.toml` `[dependency-groups]` |
| GitHub Actions | CI: test, build wheel, smoke-test | `.github/workflows/ci.yml` |
| hatchling | Wheel + sdist build | `pyproject.toml` |

No linter or formatter is configured (no `.ruff.toml`, `pyproject.toml [tool.ruff]`, or `.flake8` found).

## 4) Key Commands

```powershell
# Install (dev, all extras):
uv sync --locked --extra layout --all-groups

# Run tests:
uv run --locked python -m pytest tests -q --import-mode=importlib

# Launch UI:
uv run --extra layout groundmark

# CLI extraction:
uv run --extra layout groundmark invoice.pdf output --all

# Build wheel:
uv build
```

## 5) Environment and Config

- Config sources: `.env` in workspace (or `--env-file PATH`); process environment vars take precedence.
- Required vars: `OPENAI_API_KEY`
- Optional vars: `OPENAI_BASE_URL`, `REASONING_EFFORT`, `GROUNDMARK_MAX_SOURCE_MIB`, `GROUNDMARK_MAX_PAGES`, `GROUNDMARK_MAX_IMAGE_PIXELS`, `GROUNDMARK_MAX_PARSE_OUTPUT_TOKENS`, `GROUNDMARK_MAX_TABLE_CELLS`, `GROUNDMARK_MAX_FIGURES`, `GROUNDMARK_MAX_FIGURE_MIB`, `GROUNDMARK_LAYOUT_DEVICE`, `GROUNDMARK_LAYOUT_MODEL_DIR`
- Deployment: loopback-only UI bind; no containers; single-process model (one ONNX runtime per process).

## 6) Evidence

- `pyproject.toml`
- `.env.example`
- `.github/workflows/ci.yml`
- `src/config.py`
- `src/models.py`
