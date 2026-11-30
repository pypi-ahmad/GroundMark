"""Parsing model client and layout-response plumbing.

The active parser uses the internal layout response format to validate model
output, record safe diagnostics, and account for tokens. It does not extract
business fields or accept a user-defined extraction schema.

Must not let a model call raise anything other than `ExtractionCallError`
(with a populated `PageDiagnostic`) out of `_invoke_structured` -- callers
(src/parse.py) depends on that single failure
shape to turn a bad page into a soft error instead of crashing the run. Must
also never let raw provider text, headers, or request/response bodies reach
a `PageDiagnostic` (see src/diagnostics.py's allowlist).

Next: src/parse.py for the caller, or src/diagnostics.py for the
allowlist that keeps diagnostics safe to log/display.
"""

from __future__ import annotations

import os
from pathlib import Path

import openai
from dotenv import load_dotenv
from openai import APIStatusError, APIConnectionError, ContentFilterFinishReasonError

from src import usage as _usage
from src.config import validated_openai_base_url
from src.models import DEFAULT_MODEL, PARSING_MODELS
from src.diagnostics import ExtractionCallError, PageDiagnostic, filter_annotations, safe_identifier, token_count

if os.environ.get("GROUNDMARK_ENV_LOADED") != "1":
    load_dotenv(Path.cwd() / ".env")

MODEL_NAME = DEFAULT_MODEL


class ExtractConfigError(Exception):
    """Raised when the environment isn't configured to call the model. Never hangs."""


def _build_llm(model: str = DEFAULT_MODEL) -> openai.OpenAI:
    if model not in PARSING_MODELS:
        raise ExtractConfigError("Unsupported model")
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ExtractConfigError("OPENAI_API_KEY is not set")
    base_url = validated_openai_base_url()
    client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=180, max_retries=0)
    client._groundmark_model = model  # type: ignore[attr-defined]
    return client


def _image_message(text: str, image_b64: str, mime: str) -> dict:
    return {
        "role": "user",
        "content": [
            {"type": "input_text", "text": text},
            {"type": "input_image", "image_url": f"data:{mime};base64,{image_b64}", "detail": "auto"},
        ],
    }


def _invoke_structured(llm: openai.OpenAI, schema, messages: list, *, call_name: str,
                       diagnostics: list[PageDiagnostic] | None = None,
                       usage_entries: list[dict] | None = None,
                       max_completion_tokens: int | None = None):
    model = llm._groundmark_model  # type: ignore[attr-defined]
    if model not in PARSING_MODELS:
        raise ExtractConfigError("Unsupported model")
    diagnostic = PageDiagnostic(requested_model=safe_identifier(model))
    metadata = None
    try:
        kwargs: dict = {"reasoning": {"effort": "medium"}, "store": False}
        if max_completion_tokens is not None:
            kwargs["max_output_tokens"] = max_completion_tokens
        response = llm.responses.parse(
            model=model,
            input=messages,
            text_format=schema,
            **kwargs,
        )
        diagnostic.model = safe_identifier(response.model)
        usage = response.usage
        if usage:
            diagnostic.input_tokens = token_count(usage.input_tokens)
            diagnostic.output_tokens = token_count(usage.output_tokens)
            details = getattr(usage, "input_tokens_details", None)
            diagnostic.cached_tokens = token_count(getattr(details, "cached_tokens", None))
            diagnostic.usage_known = diagnostic.input_tokens is not None and diagnostic.output_tokens is not None
            metadata = {"input_tokens": diagnostic.input_tokens, "output_tokens": diagnostic.output_tokens,
                        "input_token_details": {"cache_read": diagnostic.cached_tokens, "cache_write": None}}
        status = response.status
        if status == "completed" and response.output_parsed is not None:
            diagnostic.finish_reason = "stop"
            diagnostic.outcome = "parsed"
            return response.output_parsed
        diagnostic.finish_reason = status
        diagnostic.outcome = "incomplete"
        raise ExtractionCallError(diagnostic)
    except APIStatusError as exc:
        diagnostic.http_status = exc.status_code
        diagnostic.request_id = safe_identifier(exc.request_id)
        body = exc.body if isinstance(exc.body, dict) else {}
        error = body.get("error", body)
        error = error if isinstance(error, dict) else {}
        inner = error.get("innererror", error.get("inner_error", {}))
        inner = inner if isinstance(inner, dict) else {}
        diagnostic.filters.extend(filter_annotations(inner.get("content_filter_results"), "prompt"))
        diagnostic.outcome = "content_filtered" if error.get("code") == "content_filter" or any(f.filtered for f in diagnostic.filters) else "http_error"
        raise ExtractionCallError(diagnostic) from None
    except ContentFilterFinishReasonError:
        diagnostic.outcome = "content_filtered"
        raise ExtractionCallError(diagnostic) from None
    except APIConnectionError:
        diagnostic.outcome = "transport_error"
        raise ExtractionCallError(diagnostic) from None
    except ExtractionCallError:
        raise
    except Exception:
        diagnostic.outcome = "invalid_response"
        raise ExtractionCallError(diagnostic) from None
    finally:
        _usage.record(call_name, model, metadata,
                      usage_known=diagnostic.usage_known, entries=usage_entries)
        if diagnostics is not None:
            diagnostics.append(diagnostic)
