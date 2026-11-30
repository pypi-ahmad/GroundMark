# External Integrations

## LLM API (OpenAI-compatible)

| Item | Detail |
|------|--------|
| Client | `langchain-openai` `ChatOpenAI` + `openai` raw HTTP client |
| Call site | `src/llm.py` `_invoke_structured` |
| Endpoint | `OPENAI_BASE_URL` env var (defaults to OpenAI SDK default) |
| Auth | `OPENAI_API_KEY` env var; never logged or committed |
| Models used | `gpt-6.1-sol` (parsing default), `gpt-6-luna` (chat + UI default) |
| Request format | `chat.completions` with `response_format: json_schema` (strict mode) |
| Timeout | 60 s, `max_retries=0` (no SDK-level retry; failures surface as `ExtractionCallError`) |
| Reasoning | `REASONING_EFFORT` env var (default: `medium`); passed as `reasoning_effort` kwarg |

No other HTTP clients. No internal API gateway.

## Hugging Face Hub (layout weights)

| Item | Detail |
|------|--------|
| Library | `huggingface-hub` |
| Model | `PaddlePaddle/PP-DocLayoutV3_onnx` (SHA-256-pinned revision) |
| Download | On first layout inference; cached in standard HF user cache |
| Override | `GROUNDMARK_LAYOUT_MODEL_DIR` env var (must contain `inference.onnx` + `inference.yml`) |
| Required for | `layout` optional extra only |

## ONNX Runtime

| Item | Detail |
|------|--------|
| Library | `onnxruntime-gpu[cuda,cudnn]` 1.30.0 |
| Device | `GROUNDMARK_LAYOUT_DEVICE=auto` (CUDA probe → CPU fallback) or `cpu` |
| Init | Lazy, singleton per process (`src/layout_detector.py` `LayoutRuntime`) |

## Streamlit (UI hosting)

Launched as a subprocess from `src/cli.py` via `subprocess.call([..., "streamlit", "run", ...])`. Bind restricted to loopback. CORS and XSRF protection enabled. Upload size limit from `max_source_mib()`.

## Credentials and Secrets

- `OPENAI_API_KEY` read from env or `.env` file; validated for presence only.
- Never logged, committed, or echoed. `safe_identifier` in `src/diagnostics.py` actively filters env-var values from diagnostic strings.
- `.env.example` provided; `.env` is gitignored.

## Databases / Data Stores

None. All extraction state is in-memory during a run. JSON output written to the output directory is the only persistence. No ORM, no database connection.

## Monitoring / Observability

None configured. Token usage is tracked in-memory per run via `src/usage.py` and surfaced in the UI and CLI output. No APM, Prometheus, or logging pipeline.

## Message Queues / Event Buses

None. LangGraph custom stream events are in-process callbacks.

## CI/CD

GitHub Actions (`ci.yml`): install uv, sync deps, run pytest, build wheel, smoke-test installed wheel. No deployment step.
