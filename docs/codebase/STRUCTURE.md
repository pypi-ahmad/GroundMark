# Directory Structure

## Top-Level Layout

```
GroundMark/
├── src/                    # All production Python source
│   └── ui/                 # Streamlit UI module
├── tests/                  # pytest test suite
├── prompts/runtime/        # Markdown prompt files (bundled into wheel as src/_runtime_prompts/)
├── docs/                   # Project documentation
│   ├── codebase/           # Developer knowledge docs (this directory)
│   └── diagrams/           # Interactive architecture diagrams (HTML/JSON)
├── scripts/                # Build/release helper scripts
├── openwiki/               # Generated evidence wiki (do not hand-edit)
├── graphify-out/           # Generated knowledge graph output
├── knowledge/              # OKF knowledge bundle index
├── .github/workflows/      # CI/CD (GitHub Actions)
├── .codegraph/             # CodeGraph index DB
├── .code-review-graph/     # Code-review graph DB
├── .ua/                    # Understand-Anything intermediate artifacts
├── pyproject.toml          # Project manifest, dependencies, build config
├── uv.lock                 # Locked dependency tree
├── .env.example            # Template for environment variables
├── run.cmd                 # Windows convenience launcher (uv run + layout extra)
└── AGENTS.md / CLAUDE.md   # Agent context and OpenWiki instructions
```

## `src/` Module Map

| Module | Role |
|--------|------|
| `cli.py` | Entry point. Parses CLI args, loads `.env`, dispatches to UI or extraction. |
| `graph.py` | LangGraph pipeline: `preprocess → parse → END`. `run_graph` is the canonical extraction API. |
| `parse.py` | Per-page parsing: layout preflight, LLM calls, reconciliation, diagnostics. |
| `llm.py` | LLM client (`ChatOpenAI`), raw structured-output invocation, token accounting. |
| `models.py` | Model catalog: `DEFAULT_MODEL`, `CHAT_MODEL`, `PARSING_MODELS`, `MODEL_RATES`. |
| `layout.py` | Pydantic models for all layout/reconciliation types: `ParseResult`, `ReconcilePolicy`, etc. |
| `layout_detector.py` | ONNX inference wrapper (`LayoutRuntime`). Lazy init; CUDA→CPU fallback. |
| `layout_polygons.py` | PaddleX-derived polygon/contour decoding (Apache-2.0). |
| `layout_reconcile.py` | Box-to-block matching: `v3-authoritative-v1` policy logic. |
| `diagnostics.py` | `PageDiagnostic`, `ExtractionCallError`, filter allowlist, safe identifier. |
| `preprocess.py` | Source validation, page rendering (200 DPI/1600 px), SHA-256. |
| `export.py` | Artifact production: Markdown, HTML, JSON, annotated PDF, ZIP. |
| `annotate.py` | PDF/image annotation with matched/unmatched/detector overlays. |
| `markdown.py` | Block-to-Markdown rendering; full and clean view. |
| `figures.py` | Figure crop extraction and storage. |
| `chat.py` | Document chat: answer + verification calls using `gpt-6-luna`. |
| `config.py` | Env var parsing, `ConfigError`, loopback host validation, URL validation. |
| `usage.py` | Token usage ledger; `record` and `totals` helpers. |
| `prompts.py` | Loads runtime prompt Markdown files from the bundled package path. |
| `output_names.py` | Reserved output basename generation (timestamp + dedup). |
| `ui/app.py` | Streamlit app. Layout preflight, graph invocation, tabs, chat UI. |
| `ui/clipboard.py` | Streamlit clipboard helper component. |

## Entry Points

- **UI**: `groundmark` → `src.cli:main` (no file arg) → spawns `streamlit run src/ui/app.py`
- **CLI extraction**: `groundmark <file> <outdir>` → `src.cli:_extract` → `src.graph.run_graph`
- **Python API**: `src.graph.run_graph(...)` directly
- **Graph only**: `src.graph.build_graph().invoke(state)`

## Naming Conventions

- Files: `snake_case.py`
- Directories: lowercase, no separators (`src`, `tests`, `docs`)
- Pydantic models: `PascalCase` (e.g., `ParseResult`, `PageDiagnostic`, `ReconcilePolicy`)
- Functions/variables: `snake_case`
- Constants: `UPPER_SNAKE_CASE` (e.g., `DEFAULT_MODEL`, `PARSING_MODELS`)
- Private helpers: `_snake_case` prefix (e.g., `_build_llm`, `_invoke_structured`)
