# GroundMark

GroundMark turns scanned PDFs and images into layout-aware Markdown using `gpt-6-luna` or `gpt-6.1-sol`.

[GitHub repository](https://github.com/pypi-ahmad/GroundMark)

GroundMark asks the selected parsing model to preserve source text and layout, though transcription errors can still occur. The app keeps page, block, and bounding-box data for reading order, annotations, and JSON output. It does not extract business fields, apply a domain schema, or correct values. Document chat answers questions and summarizes parsed pages.

![GroundMark architecture: document input, parsing, exports, and document chat](docs/diagrams/groundmark.png)

[Explore the interactive architecture](docs/diagrams/groundmark-architecture.html).

## Install

GroundMark requires Python 3.14+. Install the GitHub release wheel with uv to use the app without cloning the repository:

```powershell
uv tool install --python 3.14 "groundmark[layout] @ https://github.com/pypi-ahmad/GroundMark/releases/download/v1.1.0/groundmark-1.1.0-py3-none-any.whl"
```

If `groundmark` is not on PATH, run `uv tool update-shell` and open a new terminal. [Install uv](https://docs.astral.sh/uv/getting-started/installation/) if needed.

You can also install the wheel in a Python 3.14+ virtual environment:

```powershell
# Using uv:
uv venv --python 3.14
uv pip install "groundmark[layout] @ https://github.com/pypi-ahmad/GroundMark/releases/download/v1.1.0/groundmark-1.1.0-py3-none-any.whl"
.\.venv\Scripts\groundmark.exe --help

# Or, inside an activated virtual environment, using pip:
pip install "groundmark[layout] @ https://github.com/pypi-ahmad/GroundMark/releases/download/v1.1.0/groundmark-1.1.0-py3-none-any.whl"
groundmark --help
```

Use the GitHub URL when installing. The package named `groundmark` on PyPI belongs to a different project.

### Configure your endpoint

Set your API key in PowerShell before starting the app:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
# Optional, for a compatible endpoint:
$env:OPENAI_BASE_URL = "https://your-endpoint.example/v1"
```

You can put the variables in a `.env` file in the working folder or pass `--env-file path/to/settings.env`. Variables already present in the process take priority. If you set them as Windows User or Machine variables, open a new terminal before starting GroundMark so it inherits them.

Leave `OPENAI_BASE_URL` unset or blank to use the SDK default. Custom endpoints must use HTTPS; HTTP is accepted only for loopback addresses. Never commit your key. See [.env.example](.env.example) for optional resource limits.

The endpoint must support the app's models and structured visual parsing. Parsing supports `gpt-6-luna` and `gpt-6.1-sol`; document chat always uses `gpt-6-luna`. Setting a base URL does not change those model names.

### Web UI

```powershell
groundmark
# Optional workspace and port:
groundmark --workspace D:\Documents\GroundMark --port 5806
```

The default address is `http://127.0.0.1:5805`. The launcher reads `.env` from the workspace, which defaults to the current folder. UI uploads and results use a separate per-session temporary directory. `--headless` suppresses opening a browser. An occupied port produces a startup error.

### Extract from the terminal

```powershell
groundmark invoice.pdf output
groundmark invoice.pdf output --all
groundmark invoice.pdf output --markdown --html
groundmark invoice.pdf output --json --start-page 2 --end-page 5
```

Without a format flag, the command writes Markdown and any figure images it references. You can combine format flags; the selected pages are parsed once for all requested formats.

| Option | Output or behavior |
| --- | --- |
| `--markdown` | Markdown and figure images |
| `--html` | Self-contained HTML with embedded figures |
| `--json` | Full extraction, grounding, and page diagnostics |
| `--annotated-pdf` | PDF with selected V3 contours, parsed boxes, and detector-only overlays |
| `--annotated-images` | Annotated page PNGs |
| `--markdown-zip` | ZIP containing the named Markdown file and figures |
| `--all` | All six formats |
| `--start-page N`, `--end-page N` | Inclusive page range; all pages by default |
| `--view full`, `--view clean` | Rendering view; `full` by default; JSON stays complete |
| `--detailed-layout` | Experimental structure extraction, off by default |
| `--env-file PATH` | Explicit configuration file |
| `--overwrite` | Allow saving a new run in a nonempty output directory |
| `--version`, `--help` | Version and usage |

Use a new or empty output directory unless you pass `--overwrite`. The input file must be outside it. CLI exports and GUI downloads use the original filename and extraction start time in UTC, such as `invoice_20260923_100045Z.md`. One basename covers every format and stays fixed when you switch between Clean and Full. If the name is taken, GroundMark adds fractional seconds. It replaces unsupported filename characters and shortens long stems. The source hash remains in the grounded JSON.

The command prints generated paths to stdout and progress and diagnostics to stderr. Exit codes are `0` for success, `1` for failure, `2` for invalid arguments or configuration, `3` for partial extraction or export problems, and `130` for interruption. Usable partial output stays in the output directory.

### Clone and run locally

```powershell
git clone https://github.com/pypi-ahmad/GroundMark.git
cd GroundMark
uv sync --extra layout
uv run --extra layout groundmark
# Or extract without opening the UI:
uv run --extra layout groundmark invoice.pdf output --all
```

Windows users can also run `run.cmd`, which includes the layout extra and forwards launcher arguments. For development, run `uv run --locked python -m pytest tests -q --import-mode=importlib`. The [Runbook](docs/RUNBOOK.md) covers artifacts, builds, upgrades, and troubleshooting.

GroundMark attempts local PP-DocLayoutV3 analysis before each parsing request. The `layout` extra supplies the runtime dependencies; base imports and offline tests still work without them. First use downloads the pinned official model into the user cache unless an explicit local model directory is configured. The pinned `PaddlePaddle/PP-DocLayoutV3_onnx` export supplies boxes, native order, and decoded mask contours. Preparation verifies CUDA inference, with CPU fallback. A later CUDA execution failure gets one CPU retry; successful recovery retains CPU for later pages. If neither works, or dependencies are absent, extraction continues with parsed blocks and records a safe layout-fallback diagnostic. See [runtime configuration and verification](docs/LAYOUT-V3.md).

In Streamlit, select the Parsing model: `gpt-6-luna` (default) or `gpt-6.1-sol`. Changing this selection preserves the current results and chat until the next Parse click. Python API and CLI defaults remain `gpt-6.1-sol`. The first valid Parse click shows “Preparing PP-DocLayoutV3…” and then the actual GPU (CUDA) or CPU device. Uploads and previews do not load the model. Preparation failure shows a warning and continues with the selected parsing model; another Parse click retries V3. Failed CPU recovery after a page CUDA failure is latched until process restart. The process keeps one ready model across reruns and uploads. Tab/view changes do not rerun inference. The Detailed layout checkbox remains a separate, experimental structure option.

CLI extraction prints readiness, reuse, timings, and each page's outcome to stderr. The UI's Layout summary shows match/review counts; JSON `layout_metadata` retains full evidence. Review counts can overlap accepted matches and do not measure accuracy. Configure `GROUNDMARK_LAYOUT_DEVICE=cpu` for explicit CPU use or leave `auto` for verified CUDA with CPU fallback. `GROUNDMARK_LAYOUT_MODEL_DIR` selects existing pinned files; otherwise the standard Hugging Face cache is used. Restart the process after configuration changes.

## Outputs

- Input preview shows the selected source pages before processing.
- Markdown has rendered and raw views, plus copy and download controls.
- Annotated shows matched V3 contours, unmatched parsed boxes, and detector-only regions, with a PDF download.
- HTML shows the self-contained rendered output and provides a download.
- JSON shows the internal layout data with copy and download controls.
- Chat answers document questions with `gpt-6-luna` at medium reasoning, using short responses and inline page references.

UI artifacts use a per-session temporary directory, cleaned when the upload is replaced or removed. Browser disconnects do not guarantee immediate cleanup or request cancellation; see the [runbook](docs/RUNBOOK.md). CLI extraction writes selected artifacts to the supplied output directory.

Markdown and HTML open in Clean view. Full also shows running headers and footers when the parsing model has classified them. Both views keep unclassified content. JSON and chat include all extracted content from successful pages; annotations also show unmatched detector regions for inspection. Tables without identified headers keep their first row as data. Figures with valid boxes appear as crops in the previews and HTML. **Download Markdown with images** packages the Markdown and crops in a ZIP.

Detailed layout (experimental) adds heading levels, nested lists, checkbox states, merged cells, and page-header/footer roles. It is off by default. In a five-page comparison before V3 integration, mean word-token F1 rose from 95.67% to 95.99%, but source review found new transcription errors. Those results do not measure the V3 path. See [Layout evaluation](docs/LAYOUT-EVALUATION.md) for the results and limits.

## How it works

LangGraph runs a fixed preprocess, parse, and finish sequence. It has no automatic extraction review or correction loop. The default prompt and response contract do not classify running headers or footers, so Clean and Full show the same blocks in default-mode results. Switching views makes no model calls and cannot recover structure the parser did not capture.

Saved JSON records `schema_version: 2`, the extraction profile, and separately validated `layout_metadata` with V3 regions, provenance, and reconciliation evidence. Older JSON without that field still loads. Neither strict parsing response schema includes it. The GUI graph saves the full Markdown and HTML; UI downloads use the selected view. CLI exports use the view chosen with `--view`.

GroundMark renders selected pages with the existing 200-DPI/1,600-pixel profile. V3 analyzes the same page image sent to the selected parsing model, and both parsing prompts receive bounded region hints. The image remains the transcription source. After strict response validation, polygon-aware one-to-one assignment applies qualified V3 boxes and native relative order without changing parsed content, IDs, transcription confidence, or semantic structure. Full contours supply matching evidence and blue matched overlays on annotated images and PDFs. Unmatched parsed boxes are red; detector-only regions are amber and add no text. Unusable contours explicitly use V3 AABBs. Crops and rectangle consumers retain the selected AABB envelopes. All exports, figure crops, annotations, and chat evidence use the reconciled pages.

Pages run in source order. Each parsing request can include up to 12,000 characters from earlier successful pages. Runtime or unusable-guide failure uses the selected parsing model with explicit diagnostics. A reconciliation application defect retains the untouched parsed page and makes the document partial. Unmatched blocks keep their parsed geometry; unmatched V3 regions never invent text. Split/merge matches are allowed with review flags and coverage evidence. Matching thresholds are configurable provisional rules, not measured accuracy claims; see [layout policy](docs/LAYOUT-V3.md). The [completion report](docs/V3-INTEGRATION-COMPLETION.md) separates CPU/CUDA execution and official-decoder checks from still-unmeasured correspondence and reading-order quality, and documents local replay without parsing calls.

[LlamaParse](https://developers.llamaindex.ai/llamaparse/parse/getting_started/) describes a parse-first approach. [LandingAI ADE](https://docs.landing.ai/ade/ade-parse-visualize-sample) shows a similar Markdown and annotation workflow. The [GPT-6.1 parsed page](https://developers.openai.com/api/docs/models/gpt-6.1-sol) covers the model's capabilities and pricing.

Supported inputs are PDF, PNG, JPEG, TIFF, and WebP. Parsing accepts `gpt-6-luna` and `gpt-6.1-sol`; chat uses only `gpt-6-luna`.

Chat reads successfully parsed pages from the current run. It does not read the original files or failed pages. Before showing an answer, the app checks quoted excerpts against the parsed text and makes a separate verification call. Chat refuses unrelated requests and has no tools or browsing. These controls reduce prompt-injection risk, though they cannot prevent every attack. History stays in the browser session and resets when the document, page range, extraction mode, or parse run changes.

For development, install the test dependency and run the suite through uv:

```powershell
uv sync --locked
uv run --locked python -m pytest tests -q --import-mode=importlib
```

The suite uses fake layout runtimes and fake model responses; it needs neither weights nor paid calls. Use `uv run --extra layout` to include V3 after a base-only sync. Without the extra, extraction uses the documented parsing fallback.

New contributors can start with [onboarding](docs/ONBOARDING.md), then follow the hands-on [zero-to-mastery tutorial](docs/ZERO-TO-MASTERY.md). The [developer guide](docs/DEVELOPER-GUIDE.md) maps the Python modules and their test boundaries; the [contributor runbook](docs/CONTRIBUTOR-RUNBOOK.md) covers a local change and review handoff.

## Diagrams

The diagrams show parsing, artifact flow, run outcomes, and document chat. Each image has an interactive version.

<details>
<summary>Document parsing workflow</summary>

![Document parsing workflow from upload through export and diagnostics](docs/diagrams/groundmark-document-parsing-workflow.png)

[Explore the workflow](docs/diagrams/groundmark-workflow.html).
</details>

<details>
<summary>Document extraction data flow</summary>

![Data flow from source pages through layout validation to output artifacts](docs/diagrams/groundmark-document-extraction-data-flow.png)

[Explore the data flow](docs/diagrams/groundmark-dataflow.html).
</details>

<details>
<summary>Document execution lifecycle</summary>

![Execution lifecycle with page diagnostics and full, partial, or failed parse outcomes](docs/diagrams/groundmark-document-execution-lifecycle.png)

[Explore the lifecycle](docs/diagrams/groundmark-lifecycle.html).
</details>

<details>
<summary>Parse and chat sequence</summary>

![Parse and chat calls, including local quote checks and a separate verification call](docs/diagrams/groundmark-parse-chat-sequence.png)

[Explore the sequence](docs/diagrams/groundmark-sequence.html).
</details>

The editable JSON and visual-check captures are in [docs/diagrams](docs/diagrams/).

## Documentation

- Learn and contribute: [Onboarding](docs/ONBOARDING.md), [Zero to mastery](docs/ZERO-TO-MASTERY.md), [Developer guide](docs/DEVELOPER-GUIDE.md), [Contributor runbook](docs/CONTRIBUTOR-RUNBOOK.md), [Contributing](docs/CONTRIBUTING.md).
- Runtime and reference: [Runbook](docs/RUNBOOK.md), [Architecture](docs/ARCHITECTURE.md), [Python API](docs/PYTHON-API.md), [Model](docs/MODEL.md), [V3 runtime and matching](docs/LAYOUT-V3.md), [Prompt contract](docs/PROMPTS.md), [Data and output boundaries](docs/COMPLIANCE.md).
- V3 evidence: [ONNX artifact research](docs/PP-DocLayoutV3-ONNX-RESEARCH.md), [runtime implementation](docs/PP-DocLayoutV3-IMPLEMENTATION.md), [reconciliation](docs/V3-AUTHORITATIVE-RECONCILIATION.md), and [completion and offline replay](docs/V3-INTEGRATION-COMPLETION.md).
- Recorded evaluations: [Layout](docs/LAYOUT-EVALUATION.md), [Sol resolution](docs/SOL-RESOLUTION-EVALUATION.md), [Earlier prompts](docs/PROMPT-EVALUATION.md), [Content-filter diagnostics](docs/CONTENT-FILTER-DIAGNOSTICS.md). These reports record the methods and results from each run.

## License

GroundMark's original code is [MIT licensed](LICENSE). Adapted PaddleX polygon routines in `src/layout_polygons.py` retain their [Apache-2.0 notice](LICENSE-PADDLEX).
