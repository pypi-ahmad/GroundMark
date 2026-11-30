# Python API reference

The installed package is named `src`. These are the current callable and data boundaries, not a promise of a stable third-party SDK. Function signatures and concise docstrings remain in the linked source files. Importing the layout runtime does not import optional ML dependencies or load weights.

The [developer guide](DEVELOPER-GUIDE.md) traces a page through these APIs. [Onboarding](ONBOARDING.md) and the [zero-to-mastery tutorial](ZERO-TO-MASTERY.md) include exercises you can run offline.

## Parsing and orchestration

The `model=` argument on `parse_page`, `parse_document`, and `run_graph` accepts `gpt-6-luna` or `gpt-6.1-sol`. These Python APIs and CLI extraction default to Sol; the UI dropdown defaults to Luna. Results and usage record the requested model, and document chat always uses Luna.

| Entry point | Contract and side effects |
| --- | --- |
| [`src.preprocess.count_pages`, `inspect_source`](../src/preprocess.py) | Validate the source, count pages, and obtain source identity. PDFs are not rasterized for inspection. Raster inputs count as one page, including TIFF. File/decoder and configured-limit failures propagate. |
| `preprocess`, `preprocess_pages`, `iter_preprocessed_pages` | Return one page, a list, or a lazy iterator of page payloads. Bounds are 1-based and inclusive. Payloads include base64 PNG, MIME, source page, dimensions, and source hash. Defaults preserve 200-DPI PDF rendering and a 1,600-pixel long-edge cap. |
| [`src.parse.parse_page`](../src/parse.py) | Accept one preprocessed image and its identity/dimensions. Attempt V3, render the selected parsing prompt, validate the response, and reconcile. Returns `ParsePage`; optional diagnostic, usage, and layout-metadata lists collect evidence. Makes a paid parsing call; does not write files. Invalid image/parsing response failures raise `ExtractionCallError`. V3 failure retains model extraction. |
| `parse_document` | Prepare V3 once and parse the selected range sequentially. Returns `ParseResult` with successful pages and per-page diagnostics. A page-call failure does not discard other pages. By default, writes `<doc_sha>.json` under `output_dir`; use `save_json=False` to suppress it. Source preprocessing and filesystem errors can propagate. |
| `analyze_page_layout`, `reconcile_parsed_page` | Strict lower-level helpers: typed layout failures become `ExtractionCallError`. The active parser catches those for parsing fallback; direct callers and current-template evaluations must handle them themselves. |
| [`src.graph.run_graph`](../src/graph.py) | Runs preprocessing, parsing, and selected exports; returns graph state with `parse_result`, status, diagnostics, usage, and output paths. `formats=None` selects the UI artifact set, otherwise use the six names in `src.export.FORMATS`. Defaults to full rendering and a separate run directory under `data/parse/runs/`. May make paid calls. |
| `GraphState`, `build_graph`, `node_preprocess`, `node_parse` | Internal orchestration contract and nodes. They are not separate extraction services. A UI preparation failure can be carried as `layout_initialization_failure` so the parser does not retry initialization for that run. |
| [`src.cli.main`](../src/cli.py) | Dispatches UI launch or extraction and returns the documented exit status. Loads environment configuration at the entry point; library imports do not discover dotenv files. |

`on_progress` receives `layout_preparing`, `layout_ready`, and `page_complete` dictionaries. Only page completion advances source-order counters. These events contain safe statuses/counts, not source text. See the [runbook](RUNBOOK.md#diagnostics-and-match-inspection) for timing boundaries and exit codes.

## Local layout runtime and pure reconciliation

| API | Contract |
| --- | --- |
| [`get_layout_runtime`, `LayoutRuntime`](../src/layout_detector.py) | Lazy process singleton, configured on first access. `prepare()` resolves pinned files, probes actual device execution, and returns `LayoutReadiness`. `predict(PIL_image, page_number=1)` returns one `LayoutPageResult`; calls are serialized. No transcription occurs here. |
| `LayoutReadiness`, `LayoutRegion`, `LayoutPageResult` | Frozen runtime records for actual device/reuse/timing, original pixel geometry/class/score/order, contour source, and page dimensions/model provenance. |
| `LayoutBackend`, `resolve_model_snapshot` | Backend protocol and pinned-file resolver. `LayoutRuntime` accepts a backend factory and snapshot resolver for offline tests; the resolver accepts an injected downloader. Use the existing protocol rather than importing a native engine in tests. |
| `LayoutModelUnavailable`, `LayoutInferenceError` | Safe typed initialization and page-inference failures. Auto mode makes one CPU recovery attempt after a native CUDA execution failure, then reuses CPU if recovery succeeds. The parser owns parsing fallback. Invalid input and malformed decode do not trigger GPU recovery. |
| [`convert_layout`](../src/layout_reconcile.py) | Validates and clips pixel geometry, then returns `NormalizedLayoutPage`. Invalid geometry raises `LayoutConversionError` with safe page/index/code information; no partially converted page is returned. |
| `given_layout_json` | Produces bounded, compact hints. Complete metadata remains separate. Required hints exceeding 300 regions or 64 KiB raise a conversion error; optional contours may be omitted. |
| `reconcile_page` | Pure deterministic matching of a `ParsePage` and same-sized normalized layout, with an optional `ReconcilePolicy`. Returns `ReconciliationResult(page, metadata)` without changing either input. Only accepted geometry and matched-block positions change. |
| `layout_match_counts`, `layout_inspection_summary` | Derive count-only matches, unmatched blocks/regions, accepted review flags, model provenance, device, timing, and safe failure details. Missing reconciliation produces null counts where unavailable. |

See [V3 runtime and matching](LAYOUT-V3.md) for the pinned model, device probe, cache, full-contour handling, authoritative policy, and calibration limits.

## Schema types

These descriptions live here because adding class docstrings to Pydantic models can change the JSON schemas sent to models. Live parsing responses use only `LegacyParsePage` or `ParsePage`; artifact metadata is validated separately.

Documentation audit: 92 of 116 top-level public functions and classes have docstrings. The 24 without them are Pydantic models; their contracts are described below because class docstrings can alter generated schema descriptions. All 15 public methods declared in `src/` have docstrings, including the layout-backend protocol and artifact validators. New and updated docstrings use Google-style sections where parameters, return values, or exceptions need explanation. These counts exclude inherited methods, tests, scripts, and private names; they measure presence, not quality.

### Pages and blocks in `src.layout`

| Type | Meaning and validation boundary |
| --- | --- |
| `BBox` | Source page plus four XYXY coordinates, conventionally normalized to 0–1. This model enforces tuple length; it does **not** alone enforce finite, in-range, nondegenerate geometry. Reconciliation and drawing/crop consumers perform their own eligibility checks. |
| `LegacyBlock` | Required ID, role, text, nullable box/confidence/table. Tables are padded with empty trailing cells within the configured cell budget. |
| `ParseBlock` | Legacy fields plus detailed roles and nullable `BlockStructure`. `validate_structure()` rejects incompatible heading/list/table metadata, nesting jumps, uncovered/overlapping spans, and nonempty covered cells. |
| `ListItem`, `TableCell`, `BlockStructure` | List text/marker/depth/checkbox, table position/span/header status, and optional heading/list/table detail. Text remains in the block/table arrays. |
| `ParsePage`, `LegacyParsePage` | Page number, raster dimensions, and ordered blocks for the detailed and default strict responses. `LegacyParsePage.to_page()` adds unknown (`None`) structure without inventing detail. All model-facing fields are required; unavailable values are null. |
| `ParseResult` | Saved document artifact: source hash, schema version, extraction profile, successful pages, diagnostics, content-filtered page numbers, model, and optional layout metadata. `model_validate_json` loads saved JSON; `model_dump_json` serializes it. Legacy artifacts are upgraded in memory, never by relaxing live response validation. |

`expanded_table_cells` counts rectangularized table cells. `check_document_tables` enforces the document-wide budget; schema validation handles malformed shapes. They read the configured resource limit and do not call models.

### Artifact-only layout evidence in `src.layout`

| Type | Retained information |
| --- | --- |
| `NormalizedLayoutRegion` | Original index, class ID, raw/canonical labels, role hint, score, pixel box/polygon, normalized box/polygon, native order, clipping flags, contour status, and mask/AABB-fallback provenance. Normalized coordinates are 0–1. |
| `NormalizedLayoutPage` | Source page/dimensions, all regions, model/revision/engine, actual device, device-fallback reason, and order base. Region identities and box normalization must agree with the page. |
| `ReconcilePolicy` | Validated initial matching thresholds. This is a Python argument, not a GUI toggle or a calibrated quality guarantee. |
| `MatchEvidence` | Candidate block/region indices, IoU, both directional coverages, normalized center distance, score, geometry source and fallback reason, rejection reasons, and independent review flags. |
| `BlockDecision` | Original/output block positions, nullable accepted region index, rejection reasons, and informational review flags. Original indices are used because block IDs can repeat. |
| `ReconciliationDetails` | Policy/version, candidates, decisions, and unmatched region indices. New results use `v3-authoritative-v1`; saved conservative versions remain loadable. Missing version defaults to `conservative-v1` for compatibility. |
| `ReconciliationMetadata` | Reconciliation details plus the normalized layout, returned by pure matching. |
| `LayoutPageArtifact` | Normalized layout plus nullable reconciliation. Analysis can survive a later Sol failure. Reference validators enforce one-to-one matches; `check_parsed_page` checks identity/dimensions and accepted boxes against output blocks. |
| `ReconciliationResult` (`src.layout_reconcile`) | Copied output page and its complete reconciliation metadata. |

Metadata models forbid extra fields and nonfinite values and are frozen at the model level. `ParseResult.validate_layout_metadata()` rejects duplicate/unknown layout page identities and inconsistent reconciliation references. Old saved JSON without `layout_metadata` loads with an empty list. Original V3 polygons are retained for matching and annotation; compact prompt contours do not replace them.

### Diagnostics and chat

| Type | Purpose |
| --- | --- |
| [`FilterAnnotation`](../src/diagnostics.py) | Allowlisted prompt/completion filtering category and status. |
| `PageDiagnostic` | parsing outcome, safe provider/usage metadata, nullable device/timings, layout fallback stage/code and CPU recovery history, plus a distinct reconciliation application error. Rejected block matches stay in reconciliation metadata. |
| `ExtractionCallError` | Exception carrying a safe `PageDiagnostic`. Local layout helpers also use it at the parser boundary. |
| [`Evidence`, `Statement`, `Draft`, `Verification`](../src/chat.py) | Strict chat response contracts: page quote; text with evidence; answer/not-found/out-of-scope decision with statements; and approval boolean. |
| `ChatResult` | Displayable answer/status with usage and safe diagnostics. Rejected drafts are not returned as approved answers. |

`document_pages` creates nonempty text/table evidence from successful pages, including successful Sol-fallback pages. `answer_document_question` makes a draft call, checks quoted evidence locally, and makes a separate verification call before display. It accepts an injected client for offline tests. Clean view does not filter chat evidence.

## Rendering and exports

- [`parse_to_markdown`, `parse_to_html`, `markdown_bundle`](../src/markdown.py) return text or ZIP bytes without file writes or model calls. `view="full"` is the default; `clean` filters classified running headers/footers only. HTML escapes source text and embeds supplied figure bytes.
- `render_and_save` validates a size-limited saved JSON file, loads adjacent figures, and writes adjacent full-view Markdown. `save_markdown_for_doc` and `save_html_for_doc` write a supplied result under the chosen directory/basename.
- [`extract_figures`](../src/figures.py) verifies source identity and returns PNG bytes plus warnings, optionally writing crops. `load_figures` reads bounded adjacent crops. Run these after reconciliation because crop names use output block indices.
- [`annotate_document`, `page_overlays`](../src/annotate.py) resolve validated block-to-region references and draw full matched V3 contours on page PNGs and the raster PDF. Unmatched parsed boxes and detector-only regions have distinct overlays. Unusable contours use V3 AABBs with a recorded reason. PDF, PNGs, and inspection metadata can be selected independently; invalid parsed boxes are skipped.
- [`export_result`](../src/export.py) writes selected artifacts from one `ParseResult` and returns completed paths, figure warnings, and export errors. JSON stays complete regardless of the rendering view. It makes no model calls.
- [`source_stem`, `artifact_name`, `figure_name`, `reserve_basename`](../src/output_names.py) sanitize/validate names and reserve a shared UTC basename. Reservation is a context manager with a filesystem lock; it does not rename the source.

## Configuration, prompts, and evaluation tools

[`src.config`](../src/config.py) validates environment-backed resource limits, loopback hosts, endpoint URLs, and layout configuration; invalid values raise `ConfigError`. `LayoutConfig` carries the device mode and optional local model directory. See [.env.example](../.env.example) for supported names and defaults.

[`render_prompt`](../src/prompts.py) loads the four packaged Markdown templates and formats supplied variables. Missing variables raise a descriptive error. [`src.usage`](../src/usage.py) records usage and aggregates local cost estimates; these are not provider bills.

The Streamlit helpers in [`src/ui/app.py`](../src/ui/app.py) operate on session state and temporary artifacts. They are UI implementation details, not headless library entry points.

Evaluation scripts under [`scripts/`](../scripts/) are checkout tools, not wheel contents. `evaluate_reconciliation` replays saved parsing responses against hash-bound rasters and saved V3 artifacts, or runs local V3 when explicitly requested; it makes no parsing calls or automatic threshold choices. Its correspondence, contour-overlap, and order-error metrics require reviewer-supplied labels. Other live evaluation runners can make paid calls. The current-template prompt evaluator requires successful V3 analysis/reconciliation, unlike production fallback. Archived templates retain their historical path. `evaluate_chat` makes paid calls when invoked and has no `--live` safety flag; do not use it as a smoke test. `verify_release_artifacts.main` checks archive manifests and source-byte identity after a build without making model calls.
