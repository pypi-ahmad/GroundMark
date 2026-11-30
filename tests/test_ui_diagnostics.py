"""AppTest regressions: model selection, upload identity, and rerun-safe previews."""
import io
from pathlib import Path
from types import SimpleNamespace

from PIL import Image
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from src import graph
from src.diagnostics import PageDiagnostic
from src.layout import ParseResult, ParsePage

APP = Path(__file__).resolve().parents[1] / "src/ui/app.py"


def upload(color="white", pages=1):
    buffer = io.BytesIO()
    image = Image.new("RGB", (100, 100), color)
    image.save(buffer, "PDF", save_all=True, append_images=[image] * (pages - 1))
    return SimpleNamespace(name="same.pdf", getvalue=lambda: buffer.getvalue())


@pytest.fixture
def uploaded(tmp_path, monkeypatch, fake_layout_runtime):
    monkeypatch.chdir(tmp_path)
    holder = [upload()]
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: holder[0])
    return holder


@pytest.mark.parametrize("has_diagnostics", [True, False])
def test_failed_run_shows_current_diagnostics_and_excludes_stale_artifacts(uploaded, monkeypatch, has_diagnostics):
    output = Path("data/parse")
    output.mkdir(parents=True)
    (output / "doc.md").write_text("STALE MARKDOWN")
    current = ParseResult(doc_sha="doc", pages=[], page_diagnostics=[
        PageDiagnostic(page=1, outcome="content_filtered", finish_reason="content_filter")])
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: dict(
        doc_sha="doc", status="parse_failed", parse_error="Page 1 failed", markdown=None,
        parse_result=current if has_diagnostics else None, annotated_pdf_path=None,
        token_usage=[dict(input_tokens=0, output_tokens=0, cached_tokens=0, usage_known=False)]))
    app = AppTest.from_file(str(APP)).run()
    app.button[0].click().run()
    assert not app.exception
    assert not any("STALE MARKDOWN" in item.value for item in app.markdown)
    assert any("exclude unknown usage" in item.value for item in app.caption)
    assert all(item.label.startswith("Reported ") for item in app.metric)
    assert len(app.expander) == 2 * int(has_diagnostics)


def test_model_selection_preserves_results_and_tab_reruns_do_not_repeat_calls(uploaded, monkeypatch):
    from src.ui import clipboard
    monkeypatch.setattr(clipboard, "copy_buttons", lambda **kwargs: None)
    calls = []
    current = ParseResult(doc_sha="current", pages=[ParsePage(page=1, width_px=100, height_px=100, blocks=[])])

    def run(*args, **kwargs):
        calls.append(kwargs["model"])
        kwargs["on_progress"](dict(completed=1, total=1, successful=1, failed=0))
        return dict(status="parsed", model=kwargs["model"],
                    parse_result=current.model_copy(update={"model": kwargs["model"]}), markdown="CURRENT",
                    token_usage=[dict(model=kwargs["model"], input_tokens=1000,
                                      cached_tokens=0, output_tokens=100, usage_known=True)])

    monkeypatch.setattr(graph, "run_graph", run)
    app = AppTest.from_file(str(APP)).run()
    assert app.selectbox(key="parsing_model").options == ["gpt-6-luna", "gpt-6.1-sol"]
    assert app.selectbox(key="parsing_model").value == "gpt-6-luna"
    app.button[0].click().run()
    assert len(app.get("progress")) == 1
    assert not app.get("iframe")
    for tab in ("Markdown", "Annotated", "HTML", "JSON", "Input preview"):
        app.session_state["preview_tab"] = tab
        app.run()
        assert not app.exception
    assert calls == ["gpt-6-luna"]
    assert len(app.session_state["session_token_usage"]) == 1
    app.session_state["document_chat"] = [dict(question="old", answer="old", status="answered")]
    app.selectbox(key="parsing_model").select("gpt-6.1-sol").run()
    assert not app.exception and calls == ["gpt-6-luna"]
    assert app.session_state["last_parse_result"]["model"] == "gpt-6-luna"
    assert app.session_state["last_parse_result"]["parse_result"].model == "gpt-6-luna"
    assert app.session_state["document_chat"][0]["question"] == "old"
    assert len(app.session_state["session_token_usage"]) == 1
    assert any(c.value == "Result model: gpt-6-luna" for c in app.caption)
    app.button[0].click().run()
    assert not app.exception and calls == ["gpt-6-luna", "gpt-6.1-sol"]
    assert app.session_state["last_parse_result"]["model"] == "gpt-6.1-sol"
    assert app.session_state["document_chat"] == []
    assert len(app.session_state["session_token_usage"]) == 2
    assert next(m.value for m in app.metric if m.label == "Session cost") == "$0.0032"


def test_same_name_new_bytes_reset_count_and_result(uploaded, monkeypatch):
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: dict(status="parsed", token_usage=[]))
    app = AppTest.from_file(str(APP)).run()
    first_id = app.session_state["upload_id"]
    old_directory = Path(app.session_state["session_files"].name)
    app.button[0].click().run()
    assert app.subheader
    uploaded[0] = upload("red", pages=2)
    app.run()
    assert not app.exception and not app.subheader
    assert app.session_state["upload_id"] != first_id
    assert app.session_state["detected_total_pages"] == 2
    assert app.session_state["start_page_input"] == 1
    assert app.session_state["end_page_input"] == 2
    session_dir = Path(app.session_state["session_files"].name)
    assert not old_directory.exists()
    assert len(list(session_dir.glob("*.pdf"))) == 1


def test_bad_upload_and_invalid_range_make_no_calls(uploaded, monkeypatch):
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: pytest.fail("Unexpected paid call"))
    app = AppTest.from_file(str(APP)).run()
    next(item for item in app.number_input if item.label == "Start page").set_value(2).run()
    assert app.button[0].disabled and app.error
    uploaded[0] = SimpleNamespace(name="broken.pdf", getvalue=lambda: b"not a PDF")
    app.run()
    assert not app.exception and app.error and not app.button


def test_migration_resets_legacy_ledger_without_repricing(uploaded):
    app = AppTest.from_file(str(APP))
    app.session_state["session_token_usage"] = [dict(model="legacy-model")]
    app.session_state["last_parse_result"] = dict(status="old")
    app.run()
    assert not app.exception and not app.subheader
    assert app.session_state["session_token_usage"] == []
    assert any("not been repriced" in item.value for item in app.info)


def test_chat_submission_reruns_and_reset(uploaded, monkeypatch):
    from src import chat
    from tests.test_chat import document
    calls = []
    uploaded[0] = upload(pages=2)
    # AppTest cannot select a tab; use the real tabs with Chat as the default.
    tabs = st.tabs
    monkeypatch.setattr(st, "tabs", lambda *a, **k: tabs(*a, default="Chat", **k))
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: dict(
        status="parsed", parse_result=document(), token_usage=[], run_id="run-chat"))
    def answer(doc, question, history):
        calls.append((question, len(history)))
        return chat.ChatResult("Coverage lasts 30 days. (p. 2)", "answered")
    monkeypatch.setattr(chat, "answer_document_question", answer)
    app = AppTest.from_file(str(APP)).run()
    app.session_state["preview_tab"] = "Chat"
    app.run()
    assert app.chat_input[0].disabled
    app.button[0].click().run()
    app.chat_input[0].set_value("How long?").run()
    assert not app.exception and calls == [("How long?", 0)]
    assert len(app.session_state["document_chat"]) == 1
    app.run()
    assert len(calls) == 1
    app.button(key="clear_document_chat").click().run()
    assert not app.session_state["document_chat"]
    app.chat_input[0].set_value("How long?").run()
    app.button[0].click().run()
    assert not app.session_state["document_chat"]
    app.chat_input[0].set_value("How long?").run()
    app.number_input[0].set_value(2).run()
    assert not app.session_state["document_chat"] and app.chat_input[0].disabled
    old_directory = Path(app.session_state["session_files"].name)
    uploaded[0] = None
    app.run()
    assert not app.session_state["document_chat"]
    assert "last_parse_result" not in app.session_state
    assert not old_directory.exists()


def test_chat_sessions_do_not_share_history(uploaded):
    one = AppTest.from_file(str(APP)).run()
    one.session_state["document_chat"] = [dict(question="private", answer="private", status="answered")]
    two = AppTest.from_file(str(APP)).run()
    assert two.session_state["document_chat"] == []


def test_document_view_changes_rendered_raw_copy_and_download_without_calls(uploaded, monkeypatch):
    from tests.test_layout_structure import block, document
    from src.ui import clipboard
    copies = []
    downloads = []
    filenames = []
    monkeypatch.setattr(clipboard, "copy_buttons", lambda **kwargs: copies.append(kwargs["data"]))
    tabs = st.tabs
    monkeypatch.setattr(st, "tabs", lambda *a, **k: tabs(*a, default="Markdown", **k))
    original_download = st.download_button
    def download(label, data, **kwargs):
        downloads.append((label, data))
        filenames.append(kwargs["file_name"])
        return original_download(label, data, **kwargs)
    monkeypatch.setattr(st, "download_button", download)
    current = document(block("page_header", "FAX METADATA"), block("text", "Body\nSecond line"),
                       block("table", table=[["A", "B"]]))
    calls = []
    def run(*a, **kw):
        calls.append(kw["original_filename"])
        return dict(status="parsed", parse_result=current, markdown="unused", token_usage=[], run_id="view-test",
                    output_basename="same_20260923_100045Z")
    monkeypatch.setattr(graph, "run_graph", run)
    app = AppTest.from_file(str(APP)).run()
    app.button[0].click().run()
    app.session_state["preview_tab"] = "Markdown"
    app.run()
    assert not app.exception
    assert "FAX METADATA" not in copies[-1]["markdown"]
    assert "Body<br>Second line" in copies[-1]["html"]
    assert "<td>A</td>" in copies[-1]["markdown"]
    assert any(label == "Download Markdown" and data == copies[-1]["markdown"] for label, data in downloads)
    app.segmented_control(key="view-test_document_view").set_value("Full").run()
    assert not app.exception
    assert "FAX METADATA" in copies[-1]["markdown"]
    app.segmented_control(key="view-test_markdown_view").set_value("Raw").run()
    assert "FAX METADATA" in app.code[0].value
    assert calls == ["same.pdf"]
    assert set(filenames) == {"same_20260923_100045Z.md"}
    uploaded[0] = SimpleNamespace(name="renamed.pdf", getvalue=uploaded[0].getvalue)
    app.run()
    assert not app.exception
    assert "last_parse_result" not in app.session_state


def test_detailed_layout_requires_opt_in_and_resets_old_results(uploaded, monkeypatch):
    calls = []
    def run(*a, **kw):
        calls.append(kw["detailed_layout"])
        return dict(status="parsed", token_usage=[])
    monkeypatch.setattr(graph, "run_graph", run)
    app = AppTest.from_file(str(APP)).run()
    assert app.checkbox[0].value is False
    app.button[0].click().run()
    assert calls == [False]
    app.checkbox[0].check().run()
    assert "last_parse_result" not in app.session_state
    assert calls == [False]
    app.button[0].click().run()
    assert calls == [False, True]


@pytest.mark.parametrize("device,fallback,label", [("cuda", None, "GPU (CUDA)"),
                                                   ("cpu", "cuda_probe_failed", "CPU")])
def test_layout_preparation_is_click_only_and_device_survives_reruns(uploaded, monkeypatch, fake_layout_runtime,
                                                                  device, fallback, label):
    from src.layout_detector import LayoutReadiness
    calls, spinners = [], []
    original_prepare = fake_layout_runtime.prepare
    def prepare():
        info = original_prepare()
        return LayoutReadiness(device, fallback, .125, info.reused)
    monkeypatch.setattr(fake_layout_runtime, "prepare", prepare)
    spinner = st.spinner
    def record_spinner(text, **kwargs):
        spinners.append(text)
        return spinner(text, **kwargs)
    monkeypatch.setattr(st, "spinner", record_spinner)
    def run(*a, **kw):
        assert fake_layout_runtime.ready
        calls.append(True)
        return dict(status="parsed", token_usage=[])
    monkeypatch.setattr(graph, "run_graph", run)
    app = AppTest.from_file(str(APP)).run()
    assert not fake_layout_runtime.events
    app.button[0].click().run()
    assert not app.exception and "Preparing PP-DocLayoutV3…" in spinners
    assert any(label in c.value for c in app.caption)
    if fallback:
        assert any("verified CPU fallback" in c.value for c in app.caption)
    for tab in ("JSON", "Markdown", "Input preview"):
        app.session_state["preview_tab"] = tab
        app.run()
        assert not app.exception and any(label in c.value for c in app.caption)
    uploaded[0] = upload("red")
    app.run()
    assert fake_layout_runtime.events == [("prepare",)] and len(calls) == 1
    app.button[0].click().run()
    assert len(calls) == 2 and any("reused" in c.value for c in app.caption)


def test_preparation_failure_warns_continues_and_retries_only_on_click(uploaded, monkeypatch, fake_layout_runtime):
    from src.layout_detector import LayoutModelUnavailable
    fake_layout_runtime.initialization_error = LayoutModelUnavailable("devices_failed")
    calls = []
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: calls.append(k["layout_initialization_failure"]) or dict(status="parsed", token_usage=[]))
    app = AppTest.from_file(str(APP)).run()
    app.session_state["last_parse_result"] = dict(status="stale")
    app.session_state["document_chat"] = [dict(question="old", answer="old")]
    app.button[0].click().run()
    assert not app.exception and not app.error and "Continuing with the selected parsing model" in app.warning[0].value
    assert len(calls) == 1 and calls[0].layout_code == "devices_failed"
    assert calls[0].requested_model == "gpt-6-luna"
    assert not app.session_state["document_chat"]
    assert app.session_state["last_parse_result"]["status"] == "parsed"
    app.run()
    assert fake_layout_runtime.events == [("prepare",)] and app.warning and len(calls) == 1
    fake_layout_runtime.initialization_error = None
    app.button[0].click().run()
    assert not app.exception and not app.error and len(calls) == 2 and calls[1] is None


def test_layout_summary_uses_saved_counts_and_does_not_blame_provider_for_v3_failure(uploaded, monkeypatch):
    from src.parse import reconcile_parsed_page
    from src.layout_reconcile import convert_layout
    from tests.test_layout_integration import sol_page, regions
    from tests.test_layout_reconcile import runtime
    page, artifact = reconcile_parsed_page(sol_page(), convert_layout(runtime(*regions())))
    parsed = ParseResult(doc_sha="test", pages=[page], layout_metadata=[artifact], page_diagnostics=[
        PageDiagnostic(page=1, outcome="parsed"),
        PageDiagnostic(page=2, outcome="layout_failed", layout_stage="inference", layout_code="inference_failed")])
    monkeypatch.setattr(graph, "run_graph", lambda *a, **k: dict(
        status="parsed_partial", parse_result=parsed, token_usage=[], parse_error="Page 2: layout_failed"))
    app = AppTest.from_file(str(APP)).run()
    app.button[0].click().run()
    assert not app.exception
    summary = next(e for e in app.expander if e.label == "Layout summary")
    import json
    assert json.loads(summary.json[0].value)[0]["matches"] == 4
    assert not any("provider did not supply" in c.value for c in app.caption)


def test_cpu_recovery_updates_readiness_on_reruns_without_inference(uploaded, monkeypatch, fake_layout_runtime):
    from src.layout_detector import LayoutReadiness
    calls = []
    monkeypatch.setattr(fake_layout_runtime, "prepare", lambda: LayoutReadiness("cuda", None, .1, False))
    def run(*a, **kw):
        calls.append(True)
        kw["on_progress"](dict(phase="page_complete", completed=1, total=1, successful=1, failed=0,
                               device="cpu", fallback_reason="cuda_execution_failed",
                               execution_failures=("cuda_execution",)))
        return dict(status="parsed", token_usage=[])
    monkeypatch.setattr(graph, "run_graph", run)
    app = AppTest.from_file(str(APP)).run()
    app.button[0].click().run()
    assert not app.exception and app.session_state["layout_readiness"]["device"] == "cpu"
    app.run()
    assert len(calls) == 1 and not app.exception
    assert any("CPU recovery" in c.value for c in app.caption)
    assert not any("GPU (CUDA)" in c.value for c in app.caption)
