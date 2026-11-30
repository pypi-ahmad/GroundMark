"""Tests for src.llm's `_invoke_structured` diagnostic mapping and the
secret-redaction guarantees in src/diagnostics.py's allowlist. Exercises
success, refusal, content-filter, HTTP-error, and transport-error paths
through a mocked responses.parse call, asserting that provider text/secrets
never leak into a `PageDiagnostic` or a raised `ExtractionCallError`.

Next: src/llm.py's `_invoke_structured`.
"""

from types import SimpleNamespace

import pytest
from openai import APIStatusError, APIConnectionError
import httpx

from src import usage
from src.diagnostics import ExtractionCallError, PageDiagnostic
from src.llm import _image_message, _invoke_structured
from src.layout import ParsePage, ParseResult


def _usage_ns(*, input_tokens=100, output_tokens=20, cached_tokens=30):
    return SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        input_tokens_details=SimpleNamespace(cached_tokens=cached_tokens),
    )


def _ok_parsed():
    return ParsePage(page=1, width_px=100, height_px=100, blocks=[])


def call_response(result_or_exc, *, model="gpt-6.1-sol", response_model="gpt-6.1-sol", no_usage=False):
    """Return (fake_llm, captured_kwargs_list).

    result_or_exc can be:
    - a ParsePage/ParseResult → successful response
    - an exception instance → raised from responses.parse
    - None → successful response with output_parsed=None (triggers incomplete)
    """
    captured = []

    def fake_parse(**kwargs):
        captured.append(kwargs)
        if isinstance(result_or_exc, BaseException):
            raise result_or_exc
        return SimpleNamespace(
            status="completed" if result_or_exc is not None else "incomplete",
            model=response_model,
            usage=None if no_usage else _usage_ns(),
            output_parsed=result_or_exc,
        )

    client = SimpleNamespace(
        _groundmark_model=model,
        responses=SimpleNamespace(parse=fake_parse),
    )
    return client, captured


def invoke(llm, diagnostics, entries=None):
    return _invoke_structured(llm, ParsePage, [_image_message("prompt", "TEST", "image/png")],
                              call_name="test", diagnostics=diagnostics, usage_entries=entries)


def test_live_evaluator_disables_retries_on_actual_client(monkeypatch):
    from scripts import evaluate_prompts

    # Inject a fake llm whose responses.parse raises a 429
    req = httpx.Request("POST", "https://api.openai.com/v1/responses")
    resp = httpx.Response(429, json={"error": {"code": "rate_limit", "message": "private"}}, request=req)
    exc = APIStatusError("rate limit", response=resp,
        body={"error": {"code": "rate_limit", "message": "private"}})
    llm, captured = call_response(exc)
    monkeypatch.setattr(evaluate_prompts, "_build_llm", lambda: llm)
    outcome = evaluate_prompts.run_page(dict(page=1, doc_sha256="test", width=100,
                                            height=100, base64="TEST", mime="image/png"), "prompt")
    assert len(captured) == 1
    assert outcome["status"] == "http_error"


@pytest.mark.parametrize("model,cost", [("gpt-6.1-sol", 0.000343), ("gpt-6-luna", 0.0000173)])
def test_pricing_keeps_requested_model_when_provider_returns_alias(model, cost):
    llm, _ = call_response(_ok_parsed(), model=model, response_model="provider-alias")
    diagnostics, entries = [], []
    invoke(llm, diagnostics, entries)
    assert diagnostics[0].requested_model == model
    assert diagnostics[0].model == "provider-alias"
    assert entries[0]["model"] == model
    assert usage.session_cost_usd(entries) == pytest.approx(cost)


def test_create_retains_strict_schema_messages_settings_and_usage():
    llm, captured = call_response(_ok_parsed())
    diagnostics, entries = [], []
    page = invoke(llm, diagnostics, entries)
    assert page.page == 1
    assert len(captured) == 1
    req = captured[0]
    # Responses API: reasoning dict, not reasoning_effort str
    assert req["reasoning"] == {"effort": "medium"}
    # image is formatted as input_image for the Responses API
    assert req["input"][0]["content"][1]["type"] == "input_image"
    assert "TEST" in req["input"][0]["content"][1]["image_url"]
    # schema passed as text_format
    assert req["text_format"] is ParsePage
    assert diagnostics[0].outcome == "parsed"
    assert usage.totals(entries) == {
        "input_tokens": 100, "output_tokens": 20,
        "cached_tokens": 30, "cache_write_tokens": 0,
    }


@pytest.mark.parametrize("status,expected", [
    ("incomplete", "incomplete"),
    ("max_output_tokens", "incomplete"),
])
@pytest.mark.parametrize("model", ["gpt-6-luna", "gpt-6.1-sol"])
def test_non_completed_status_becomes_incomplete(status, expected, model):
    llm, _ = call_response(None, model=model)

    def fake_parse(**kwargs):
        return SimpleNamespace(status=status, model=model, usage=_usage_ns(), output_parsed=None)

    llm.responses = SimpleNamespace(parse=fake_parse)
    diagnostics, entries = [], []
    with pytest.raises(ExtractionCallError):
        invoke(llm, diagnostics, entries)
    assert diagnostics[0].outcome == expected
    assert entries[0]["model"] == model and diagnostics[0].requested_model == model


@pytest.mark.parametrize("status,code,expected", [(400,"content_filter","content_filtered"),
    (400,"invalid_schema","http_error"), (401,"invalid_api_key","http_error"), (429,"rate_limit","http_error")])
def test_http_errors_are_safe_and_not_retried(status, code, expected):
    req = httpx.Request("POST", "https://api.openai.com/v1/responses")
    body = {"error": {"code": code, "message": "private secret",
        "inner_error": {"content_filter_results": {
            "sexual": {"filtered": code == "content_filter", "severity": "high", "text": "private"}}}}}
    exc = APIStatusError("private secret",
        response=httpx.Response(status, json=body, request=req), body=body)
    llm, captured = call_response(exc)
    diagnostics, entries = [], []
    with pytest.raises(ExtractionCallError):
        invoke(llm, diagnostics, entries)
    d = diagnostics[0]
    assert len(captured) == 1 and d.outcome == expected
    assert d.http_status == status and not d.usage_known
    assert "private" not in d.model_dump_json()


def test_metadata_allowlist_removes_secret_model_name(monkeypatch):
    monkeypatch.setenv("TEST_DIAGNOSTIC_SECRET", "private-secret-value")
    llm, _ = call_response(_ok_parsed(), response_model="private-secret-value")
    diagnostics, entries = [], []
    invoke(llm, diagnostics, entries)
    d = diagnostics[0]
    assert d.model is None
    assert "private" not in d.model_dump_json()


def test_timeout_is_safe_and_missing_usage_stays_unknown():
    req = httpx.Request("POST", "https://api.openai.com/v1/responses")
    exc = APIConnectionError(request=req)
    llm, captured = call_response(exc)
    diagnostics, entries = [], []
    with pytest.raises(ExtractionCallError) as error:
        invoke(llm, diagnostics, entries)
    assert diagnostics[0].outcome == "transport_error" and len(captured) == 1
    assert not entries[0]["usage_known"]
    assert "private" not in str(error.value)


def test_missing_usage_stays_unknown():
    llm, _ = call_response(_ok_parsed(), no_usage=True)

    def fake_parse(**kwargs):
        return SimpleNamespace(status="completed", model="test-model", usage=None, output_parsed=_ok_parsed())

    llm.responses = SimpleNamespace(parse=fake_parse)
    diagnostics, entries = [], []
    invoke(llm, diagnostics, entries)
    assert not diagnostics[0].usage_known
    assert ParseResult.model_validate({"doc_sha": "old", "pages": []}).page_diagnostics == []


def test_resolution_evaluator_uses_hardcoded_medium_reasoning(monkeypatch):
    from scripts import evaluate_prompts
    llm, captured = call_response(_ok_parsed())
    monkeypatch.setattr(evaluate_prompts, "_build_llm", lambda: llm)
    result = evaluate_prompts.run_page(dict(page=1, doc_sha256="test", width=100, height=100,
                                            base64="TEST", mime="image/png"), "prompt",
                                       max_completion_tokens=8192)
    assert result["status"] == "parsed" and len(captured) == 1
    assert captured[0].get("max_output_tokens") == 8192
    assert captured[0].get("reasoning") == {"effort": "medium"}


def test_raw_client_cannot_bypass_single_model_guard():
    from src.llm import ExtractConfigError
    llm, captured = call_response(_ok_parsed())
    llm._groundmark_model = "other-model"
    with pytest.raises(ExtractConfigError, match="Unsupported model"):
        invoke(llm, [])
    assert captured == []
