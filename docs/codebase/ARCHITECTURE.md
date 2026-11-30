# Architecture

## Overview

GroundMark is a document extraction pipeline. It converts PDFs/images into layout-aware Markdown using an LLM (GPT-6 Sol or Luna), optionally augmented by a local ONNX layout detector (PP-DocLayoutV3). It exposes a Streamlit UI and a CLI/Python API.

## Pipeline (data flow)

```
Source file (PDF/PNG/JPEG/TIFF/WebP)
        │
        ▼
  [preprocess]  src/preprocess.py
  - Validate file type and size limits
  - Count pages; compute SHA-256
  - Render each selected page at 200 DPI / 1600 px → base64 PNG
        │
        ▼
  [parse]       src/parse.py  (called by src/graph.py node_parse)
  For each page (sequential, MAX_PARALLEL_PAGES=1):
    1. Layout preflight: src/layout_detector.py
       - Lazy-init ONNX runtime (once per process)
       - CUDA→CPU fallback; one CUDA-failure CPU retry
       - Outputs NormalizedLayoutPage (regions, polygons, order)
    2. Build prompt: src/prompts.py + layout guide contours
    3. LLM call: src/llm.py _invoke_structured
       - ChatOpenAI raw HTTP call
       - Strict JSON schema (pydantic model_json_schema)
       - Response → ParsePage / LegacyParsePage validation
    4. Reconciliation: src/layout_reconcile.py
       - v3-authoritative-v1 policy: polygon-aware one-to-one match
       - Replaces parsed bboxes with V3 bboxes; retains text/IDs
       - Records MatchEvidence, BlockDecision, ReviewFlags
    5. Diagnostics: src/diagnostics.py
       - PageDiagnostic populated on every path (success + failure)
        │
        ▼
  ParseResult   src/layout.py
  - pages: list[ParsePage]
  - layout_metadata: list[LayoutPageArtifact]
  - page_diagnostics: list[PageDiagnostic]
  - schema_version: 2
        │
        ▼
  [export]      src/export.py
  - Markdown (src/markdown.py), HTML, JSON, annotated PDF (src/annotate.py),
    figure crops (src/figures.py), ZIP
  - Output basename reserved atomically via src/output_names.py
```

## LangGraph Pipeline

`src/graph.py` defines a two-node LangGraph `StateGraph`:

```
START → preprocess → parse → END
```

`GraphState` (TypedDict) carries all inputs, outputs, diagnostics, and artifact paths. `run_graph` is the only supported external entry point; `build_graph` is exposed for direct invocation. No conditional edges, retries, or loops.

## Key Design Patterns

### Strict Pydantic everywhere
All LLM response schemas, internal layout types, diagnostics, and the `ParseResult` artifact use Pydantic v2 with `extra="forbid"` and strict field validators. OpenAI strict JSON schema mode requires no field defaults (`required` for all).

### Single failure shape
`_invoke_structured` in `llm.py` guarantees that any error (API, schema validation, connection) surfaces as `ExtractionCallError(PageDiagnostic)`. Callers in `parse.py` use this to convert a bad page into a soft error without crashing the run.

### Allowlisted diagnostics
`PageDiagnostic` in `diagnostics.py` is shown directly in the UI and persisted in JSON. Every field is a bounded literal, int count, or value passed through `safe_identifier`. Raw provider text never enters diagnostics.

### Lazy layout runtime (singleton per process)
`layout_detector.LayoutRuntime` initializes the ONNX model only on first use (not at import time). Tests inject a `FakeLayoutRuntime` via monkeypatch; the `conftest.py` autouse fixture guards against accidental native init in unit tests.

### Fallback chain
V3 layout failure at any stage → `layout_fallback=True` diagnostic → extraction continues using parsed blocks (Sol geometry). A reconciliation application defect → `application_error` → untouched parsed page retained.

### Chat verification
Document chat (src/chat.py) makes two LLM calls: answer + verification. Quoted excerpts are checked against parsed text; unrelated requests are refused. `gpt-6-luna` only; no tool use.

## Initialization Order

1. `cli.py` loads `.env` and sets `GROUNDMARK_ENV_LOADED=1`.
2. `llm.py` skips its own `.env` load if that flag is set.
3. Layout runtime initializes lazily on first Parse click (UI) or first page (CLI).
4. One ONNX runtime is kept per process; config changes require a restart.

## Background Workers / Queues

None. All extraction is synchronous and single-process. Streamlit reruns are the only form of concurrency (one rerun at a time per session). No message queues or event buses.
