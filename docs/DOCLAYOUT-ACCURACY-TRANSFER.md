# DocLayout accuracy transfer

Do not replace GroundMark with DocLayout. Copy the page-reading request, then render that response as Markdown. A full product haul is not justified.

The words on a DocLayout page come from one whole-page model call. The call returns HTML. Local code sanitizes that HTML, may omit running headers and footers, and turns the HTML into Markdown. It does not send the page through another reading model unless refinement is turned on. Refinement is off by default. GroundMark already detects layout, reconciles boxes without editing transcription, continues after a bad page, and keeps chat and annotations. Those pieces do not explain a wording gap. The request that produces the words does not match.

No side-by-side corpus of the two current pipelines was found. Do not treat the recommendation as a measured accuracy gain.

## Judgment, measurement, and code

User judgment. DocLayout's project memory says the user finds the current PDF-to-Markdown pipeline highly accurate and wants it preserved, and that this assessment is user feedback, not a measured benchmark (`DocLayout/docs/project-memory.md:6-10`). This note takes that judgment as the reason to compare the pipelines. It does not add a score.

Measured results that exist are GroundMark-only, on older contracts, and are not a DocLayout comparison.

- Five pages, once each, compared GroundMark's legacy prompt with its detailed prompt. Both used `gpt-6-sol`, medium reasoning, 200 DPI capped at 1,600 pixels, an 8,192-token cap, and no preceding-page text. Unweighted mean token F1 was 95.67% and 95.99%. Source review found new errors, including a handwritten month read as 10 instead of 6. The note says the comparison does not measure general accuracy, predates V3, and does not measure detector correspondence or reading order (`docs/LAYOUT-EVALUATION.md:1-20`).
- An earlier prompt trial used a pre-migration model and temperature 0, so it does not validate the current `gpt-6.1-sol` setup. Mean reference-token F1 on five scored pages was 95.10%, 95.69%, and 95.68% (`docs/PROMPT-EVALUATION.md:29-45`).
- A resolution trial kept 200 DPI with a 1,600-pixel cap after a 300 DPI / 3,200-pixel candidate failed the no-regression check. Means were 95.57% and 95.02%. The note says five pages cannot show whether higher resolution helps other documents, and token F1 cannot confirm identifiers, checkboxes, order, or table associations (`docs/SOL-RESOLUTION-EVALUATION.md:1-8`, `docs/SOL-RESOLUTION-EVALUATION.md:27-37`).

Code facts below are from the current files. Where a doc is broader than the Sol HTML path, the code is the authority.

Package versions read for this note: DocLayout `3.1.0` (`DocLayout/pyproject.toml:3-6`), GroundMark `1.1.0` (`pyproject.toml:5-6`).

## What can change the words or the Markdown

### Model

DocLayout's page model defaults to `gpt-6.1-sol`. Accepted page models are `gpt-6-luna` and `gpt-6.1-sol`. Omitted `page_model` uses Sol for page reading (`DocLayout/doclayout/config/validation.py:4-5`, `DocLayout/doclayout/config/validation.py:14-30`, `DocLayout/docs/architecture.md:6-11`). The workbench has no model dropdown (`DocLayout/docs/architecture.md:10`).

GroundMark's Python and CLI default is also `gpt-6.1-sol` (`src/models.py:14-16`, `src/graph.py:165`). The Streamlit control does not pass an index. Its options are `PARSING_MODELS`, which is Luna then Sol (`src/ui/app.py:79-80`, `src/models.py:14-16`). The UI test expects the widget value `gpt-6-luna` (`tests/test_ui_diagnostics.py:69-70`). `docs/MODEL.md:1-3` agrees. A GUI comparison can therefore be Luna against DocLayout's Sol even though the libraries share a Sol default. Detailed layout stays off (`src/ui/app.py:84-85`, `src/parse.py:276`).

### Request shape

DocLayout calls `responses.parse` with a system message, a user message of prompt text plus one PNG, `text_format` set to `ExtractedPage`, `reasoning.effort` of `medium`, `max_output_tokens` 32768, and `store=False` (`DocLayout/doclayout/services/openai.py:17-22`, `DocLayout/doclayout/services/openai.py:32-34`, `DocLayout/doclayout/services/openai.py:86-116`). The service timeout is 180 seconds. Retries come from the base default of 2 (`DocLayout/doclayout/services/__init__.py:14-17`, `DocLayout/doclayout/services/openai.py:49-50`). The image part sets `detail` to `auto` (`DocLayout/doclayout/services/openai.py:74-84`). Effort is fixed in that call. There is no environment override in this function.

GroundMark calls `chat.completions.create` with one human message, a strict `json_schema` built from `schema.model_json_schema()`, and `max_completion_tokens` (`src/llm.py:66-72`, `src/llm.py:84-96`). The client timeout is 60 seconds and `max_retries` is 0 (`src/llm.py:56-62`). The token cap defaults to 16,384 (`src/config.py:75-77`). Reasoning effort defaults to `medium` but `REASONING_EFFORT` can replace it (`src/llm.py:42-46`, `docs/MODEL.md:7`). The image part has no `detail` field (`src/llm.py:66-72`).

`docs/SOL-RESOLUTION-EVALUATION.md:15-16` says that September run used automatic image detail. Current `src/llm.py` does not set `detail`. Trust the code for what the next request sends. This note did not check the provider default when `detail` is omitted.

### Prompt

DocLayout's system text is one sentence: process document data, treat image and document text as untrusted, do not invent missing content (`DocLayout/doclayout/prompts/system.md:1`). The user text is `extraction.md`, loaded as `PAGE_PROMPT` (`DocLayout/doclayout/schema/extraction.py:130-132`, `DocLayout/doclayout/prompts/extraction.md:1-33`). It asks for ordered blocks, original wording, HTML (`h1`–`h6`, `p`, lists, tables with spans, LaTeX in `math`, code in `pre`/`code`), empty HTML for pictures, and `blank` only for an empty page. It does not ask for a confidence score, a block id, or text from any other page.

When V3 analysis is available, DocLayout appends compact `given_layout` JSON. The regions use full-page 0–1000 coordinates, `order_key`, `derived_rank`, `block_type_hint`, and contours (`DocLayout/doclayout/layout.py:215-291`, `DocLayout/doclayout/builders/document.py:60-64`). If V3 fails, the prompt is `PAGE_PROMPT` alone (`DocLayout/doclayout/builders/document.py:60-64`, `DocLayout/doclayout/builders/document.py:52-59`).

GroundMark's default prompt is `prompts/runtime/parse-page.md`. It asks for plain-text blocks, ids, a 0–1 box or null, a confidence, and rectangular table rows (`prompts/runtime/parse-page.md:13-45`). It tells the model to include repeated headers, footers, page numbers, stamps, and handwriting (`prompts/runtime/parse-page.md:20`). It then inserts a GroundMark layout guide and up to 12,000 characters of earlier successful pages (`prompts/runtime/parse-page.md:54-72`, `src/parse.py:220-223`, `src/parse.py:390-393`, `docs/MODEL.md:17`). The guide is not DocLayout's prior. It is page-scoped, 0–1 coordinates at six decimal places, and contour status `full`, `simplified`, or `omitted`, under a 300-region and 64 KiB cap (`src/layout_reconcile.py:90-91`, `src/layout_reconcile.py:140-159`). The experimental prompt adds heading, list, and table-cell metadata and is not the default (`prompts/runtime/parse-page-structured.md:39-49`, `src/parse.py:221`).

The layout guide is part of the prompt, so it can change the words. Post-hoc matching is a different step and is listed later.

### Schema

DocLayout asks the model for `ExtractedPage`: `blank` and blocks of `block_type`, a required 0–1000 rectangle, and `html`. Extra fields are forbidden. Non-picture HTML must contain visible text. HTML is sanitized before acceptance (`DocLayout/doclayout/schema/extraction.py:13-68`, `DocLayout/doclayout/schema/extraction.py:71-127`). The upstream block classes are not this request schema. They are the in-memory tree the builder fills after the response (`DocLayout/doclayout/schema/__init__.py:5-36`, `DocLayout/doclayout/schema/registry.py:49-64`, `DocLayout/doclayout/builders/document.py:167-173`).

GroundMark's default request is `LegacyParsePage`: page size plus blocks of `id`, a different type enum (`title`, `heading`, `text`, `list`, `table`, `key_value`, `figure`, `marginalia`, `other`), plain `text`, optional box, `conf`, and a rectangular `table` (`src/layout.py:101-123`, `src/layout.py:186-204`, `src/parse.py:227-228`). There is no HTML field. Null boxes are allowed (`prompts/runtime/parse-page.md:42`). A failed schema check becomes a page diagnostic and the document continues (`src/llm.py:157-164`, `src/parse.py:367-373`). DocLayout has no per-page catch around `future.result()`; a page-model or schema failure leaves the builder and aborts the document (`DocLayout/doclayout/builders/document.py:106-107`, `DocLayout/doclayout/builders/document.py:197-200`, `DocLayout/docs/architecture.md:34`, `DocLayout/docs/architecture.md:66`).

### Image

DocLayout renders each selected page at 192 DPI with no long-edge resize. The scale is `dpi / 72`. Oversized rasters are rejected at 16,000,000 pixels, not scaled down (`DocLayout/doclayout/builders/document.py:29`, `DocLayout/doclayout/providers/pdf.py:75-93`, `DocLayout/doclayout/settings.py:30`, `DocLayout/doclayout/security.py:85-108`). Form appearance is drawn: `flatten_pdf` defaults to true, and render is called with `may_draw_forms=True` (`DocLayout/doclayout/providers/pdf.py:21`, `DocLayout/doclayout/providers/pdf.py:66-67`, `DocLayout/doclayout/providers/pdf.py:92-93`). PDFium is called on the constructing thread, then up to three page requests run at once (`DocLayout/doclayout/builders/document.py:30`, `DocLayout/doclayout/builders/document.py:73-103`).

GroundMark renders at 200 DPI and caps the long edge at 1,600 pixels in the same scale: `min(dpi / 72, max_long_edge / max(width, height))` (`src/preprocess.py:28-29`, `src/preprocess.py:170-186`). A 612 by 792 point page therefore is not a 200 DPI bitmap. The render call does not pass `may_draw_forms` (`src/preprocess.py:186`). Pages are parsed sequentially (`src/parse.py:44`, `src/parse.py:375-380`). Both paths encode PNG.

Concurrency itself does not change an independent prompt. GroundMark's sequence matters because each success is appended to the next prompt (`src/parse.py:390-393`).

### Processors and renderer

DocLayout's processor list includes the old upstream LLM rewriters, but `use_llm` defaults to false, and those processors return before any rewrite (`DocLayout/doclayout/converters/pdf.py:69-100`, `DocLayout/doclayout/config/validation.py:29`, `DocLayout/doclayout/processors/llm/__init__.py:137-139`). Line merge also returns immediately when `use_llm` is false (`DocLayout/doclayout/processors/line_merge.py:122-125`). Sol blocks are stored with HTML and with `structure is None` (`DocLayout/doclayout/schema/blocks/base.py:92-94`, `DocLayout/doclayout/builders/document.py:167-173`). Blockquote continuation, list indentation, and line-number stripping skip a block whose `structure` is `None` (`DocLayout/doclayout/processors/blockquote.py:36-40`, `DocLayout/doclayout/processors/list.py:61-62`, `DocLayout/doclayout/processors/line_numbers.py:46`). The repeated-text filter only inspects blocks that have structure (`DocLayout/doclayout/processors/ignoretext.py:51-52`). Code leaves model HTML unchanged (`DocLayout/doclayout/processors/code.py:15-20`). Section headers that already have HTML keep the model's heading tag (`DocLayout/doclayout/processors/sectionheader.py:50-56`). Block relabel does nothing when its rule string is empty, which is the default (`DocLayout/doclayout/processors/block_relabel.py:23-28`, `DocLayout/doclayout/processors/block_relabel.py:62-64`). Blank-page removal is off unless `filter_blank_pages` is set (`DocLayout/doclayout/processors/blank_page.py:25-27`, `DocLayout/doclayout/processors/blank_page.py:55-57`).

`docs/architecture.md:76-78` says later processors can group, merge, relabel, or hide blocks. On the default Sol HTML path, the line and LLM processors do not rewrite the HTML. Two local steps still change the Markdown:

- Running headers and footers are omitted unless the renderer is told to keep them. Matched V3 labels `header`, `header_image`, `footer`, and `footer_image` count as furniture. Otherwise the Sol types `PageHeader` and `PageFooter` do (`DocLayout/doclayout/layout.py:1179-1199`, `DocLayout/doclayout/renderers/__init__.py:35-40`).
- Unmatched short text in the margin zones can be marked `ignore_for_output`. A block that already has a matched region is left alone (`DocLayout/doclayout/processors/marginalia.py:86-112`).
- When `html` is set, render appends that HTML rather than rebuilding it from lines (`DocLayout/doclayout/schema/blocks/base.py:368-382`, `DocLayout/doclayout/schema/blocks/text.py:20-24`). Markdownify then converts it: ATX headings, `-` bullets, `$` / `$$` math, escaped underscores, asterisks, and dollars, and Markdown tables rather than raw HTML tables. Page markers are off (`DocLayout/doclayout/renderers/markdown.py:391-421`, `DocLayout/doclayout/renderers/markdown.py:423-435`, `DocLayout/doclayout/renderers/html.py:39-42`).

GroundMark joins escaped block text with blank lines. Headings become `#` from the block type, not from an HTML tag. Tables become a pipe table only for a simple detailed table; other tables are HTML. Figures can become image links. The default function view is `full` (`src/markdown.py:40-47`, `src/markdown.py:194-233`). The UI opens on Clean, which drops only blocks typed `page_header` or `page_footer` (`src/ui/app.py:238-243`, `src/markdown.py:22-29`). The default schema has neither type, so Clean and Full show the same blocks until detailed layout is on (`docs/ARCHITECTURE.md:51-53`). Headers the model called `text` stay in the Markdown. DocLayout drops them before Markdownify.

## What does not rewrite the words

V3 reconciliation does not edit transcription.

DocLayout's `reconcile` assigns page-space boxes and a merged order. Its contract says it matches blocks without changing their text or types (`DocLayout/doclayout/layout.py:945-958`, `DocLayout/doclayout/layout.py:1100-1111`). Thresholds are score greater than 0.5, IoU at least 0.5, ambiguity margin 0.10, and containment 0.8. They are marked provisional, not calibrated accuracy (`DocLayout/doclayout/layout.py:112-117`).

GroundMark copies the parsed page, replaces accepted boxes, and reorders matched slots. The function contract says V3 owns geometry and Sol owns content (`src/layout_reconcile.py:442-444`, `src/layout_reconcile.py:502-510`). The active gates are minimum score 0.80 and minimum coverage 0.90, not DocLayout's 0.5 IoU (`src/layout.py:300-307`). A reconciliation defect keeps the parsed page and marks the document partial (`src/parse.py:236-250`, `docs/MODEL.md:13`).

Reordering can change the sequence of the same words in the Markdown file. It does not change the characters inside a block. Do not copy either matcher in order to chase wording. Copy the guide JSON only if a same-page check still differs after the request and the raster match, because that JSON is inside the prompt.

These are product behavior, not the reading contract:

- Annotations draw contours and boxes after parse (`docs/ARCHITECTURE.md:25`, `docs/MODEL.md:15`).
- Chat is a separate Luna Responses call over parsed text (`src/chat.py` is outside the parse graph; `docs/ARCHITECTURE.md:55`, `docs/MODEL.md:30`).
- Partial pages: GroundMark returns earlier successes (`src/parse.py:367-373`, `src/parse.py:407-418`). DocLayout aborts (`DocLayout/doclayout/builders/document.py:197-200`).
- Field extraction and classification exist in DocLayout and are downstream of finished Markdown (`DocLayout/docs/project-memory.md:6-10`). GroundMark's field-extraction plan says implementation has not started (`docs/POST-MARKDOWN-EXTRACTION-PLAN.md:1-8`).
- Office, HTML, EPUB, spreadsheet, and PowerPoint providers are DocLayout input paths (`DocLayout/doclayout/providers/registry.py:8-26`, `DocLayout/doclayout/providers/registry.py:60-75`). GroundMark accepts a raster or a PDF (`src/preprocess.py:31`, `src/preprocess.py:199-205`). DocLayout's HTTP API is an optional server extra (`DocLayout/pyproject.toml:58-68`). GroundMark's graph is preprocess then parse (`src/graph.py:152-159`).

## Why a full haul is not justified

The upstream document model is required for DocLayout's own renderer and processor objects. It is not what the page model is asked to fill. On the default path those processors do not rewrite Sol HTML, apart from the furniture and marginalia omissions above. Hauling `doclayout/schema/blocks`, the processor package, or `PdfConverter` would copy that behavior only by also copying abort-on-failure, header omission, and the office/EPUB stack.

A dependency on the `doclayout` package is not a source copy, but calling `PdfConverter` would still run that product's failure and render policy. It is a larger behavior change than replacing the request.

Copying upstream-derived source is an Apache-2.0 obligation, not a MIT paste. DocLayout is Apache-2.0 (`DocLayout/pyproject.toml:6`, `DocLayout/LICENSE:1-2`). Its NOTICE says the tree includes upstream code under Apache-2.0 and that `doclayout/layout_geometry.py` adapts PaddleX under Apache-2.0 (`DocLayout/NOTICE:1-23`). GroundMark is MIT for its own files and already ships Apache-2.0 for `src/layout_polygons.py` (`LICENSE:1-3`, `LICENSE-PADDLEX:1-2`, `pyproject.toml:10-11`). Any copied upstream or PaddleX file must keep that file's Apache-2.0 notice and a statement of the changes. Do not drop those notices to match `LICENSE`.

## What stays, and what has to match

Keep, if the goal is Markdown wording only:

- Partial pages and their diagnostics (`src/parse.py`).
- Chat and its Luna client (`src/chat.py`).
- Annotations, figure crops, and Clean/Full as views over stored blocks (`src/annotate.py`, `src/figures.py`, `src/markdown.py`, `src/ui/app.py`).
- The existing V3 matcher and its thresholds, until a check shows the remaining gap is reading order rather than wording (`src/layout_reconcile.py`).
- The experimental detailed prompt, left off (`prompts/runtime/parse-page-structured.md`).

Copy exactly for the accuracy path:

- `DocLayout/doclayout/prompts/system.md` and `DocLayout/doclayout/prompts/extraction.md`, as the system and user text.
- The `ExtractedPage` / `ExtractedBlock` response contract, including required 0–1000 boxes, HTML, and the blank-page rule (`DocLayout/doclayout/schema/extraction.py`).
- 192 DPI, no long-edge downscale, and `may_draw_forms=True` (`DocLayout/doclayout/builders/document.py`, `DocLayout/doclayout/providers/pdf.py`).
- `gpt-6.1-sol`, effort `medium` with no `REASONING_EFFORT` override on this path, 32,768 output tokens, 180-second timeout, and 2 retries (`DocLayout/doclayout/services/openai.py`, `DocLayout/doclayout/services/__init__.py`).
- The Responses call shape: system plus user, PNG `input_image` with `detail=auto`, `text_format` of that schema, `store=False` (`DocLayout/doclayout/services/openai.py:86-116`).
- DocLayout's `given_layout` appendix when V3 is available, and the extraction prompt alone when it is not (`DocLayout/doclayout/layout.py:215-291`). No preceding-page text.

The UI should default the parsing control to Sol so a GUI run uses that contract. Leave Luna selectable. Do not change the chat model.

## Ordered transfer

Edit only GroundMark. Do not change DocLayout's conversion prompts or pipeline.

1. Change the raster and the request together. Edit `src/preprocess.py`, `src/llm.py`, `src/config.py`, `src/parse.py`, `src/ui/app.py`, and the default runtime prompt. Add a request-only schema for `ExtractedPage`. Stop appending `_page_context`. On V3 success, append DocLayout's guide JSON; on V3 failure, send the extraction prompt alone. Keep `parse_document`'s per-page failure behavior.
2. Check before any further edit. On the same PDF pages, save DocLayout's block HTML (`use_llm` false) and GroundMark's new block HTML. Also save both PNG byte hashes and both prompt strings. Compare visible text after the same sanitizer. If the text differs and the PNG or the prompt differs, fix that pair and repeat. Do not change the matcher, annotations, or chat in this step.
3. If the HTML text matches and the Markdown does not, edit `src/markdown.py` to apply DocLayout's Markdownify settings and the same header and footer omission. Compare Markdown only after step 2 passes.
4. If the HTML text still differs and only the guide JSON differs, replace the prompt payload built in `src/layout_reconcile.py` (`project_layout_guide`) with DocLayout's prior shape. Leave `ReconcilePolicy` and `reconcile_page` alone.
5. Stop when the same pages match at the step that failed, or when the only remaining diffs are boxes, match diagnostics, annotation drawings, chat, or a page DocLayout would have aborted and GroundMark kept. Do not copy providers, the server, field extraction, classification, or the upstream processor package to get past that point.

Acceptance is a same-page diff against DocLayout, not GroundMark's older token-F1 tables. Those tables used other prompts, token caps, and rasters, and they never ran DocLayout.

## Unverified

- No head-to-head run of current DocLayout against current GroundMark was found. No F1 is claimed for that pair.
- The provider default for an image part that omits `detail` was not checked. Current GroundMark code omits it; DocLayout sets `auto`.
- The PDFium default for `page.render` when `may_draw_forms` is omitted was not checked. GroundMark omits it; DocLayout passes true.
- The two V3 decoders were not byte-compared. Same weights can still produce different guide JSON.
- `LegacyParsePage` has a class docstring and is sent through `model_json_schema()` (`src/layout.py:186-188`, `src/llm.py:94-96`). `ExtractedPage` has no class docstring (`DocLayout/doclayout/schema/extraction.py:116-119`). This note did not dump either schema.
- Letter-page pixel sizes were not rendered. The scale formulas are cited above; bitmap rounding was not measured.
