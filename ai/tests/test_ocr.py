"""4단계: 받아쓰기(OCR) — 이미지 준비, 공급자별 이미지 메시지, 가짜 LLM으로 전체 흐름. 실제 품질은 eval/ocr_eval.py."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("pypdfium2")

from otp_ai.ingest import images as IM  # noqa: E402
from otp_ai.ingest.source import IngestError, ingest, ingest_many  # noqa: E402

VO = ROOT / "samples" / "valset_ocr"


def test_prepare_images():
    pages = IM.pdf_page_images((VO / "scan_hw_graph.pdf").read_bytes(), 30)
    assert len(pages) == 1 and max(pages[0].width, pages[0].height) <= IM.MAX_SIDE and pages[0].png[:4] == b"\x89PNG"
    photo = IM.image_file_pages((VO / "photo_code.jpg").read_bytes())
    assert len(photo) == 1 and photo[0].png[:4] == b"\x89PNG"
    figs = IM.pdf_figures((VO / "text_with_figure.pdf").read_bytes())
    assert [(f.page, f.index) for f in figs] == [(1, 1)]
    assert IM.pdf_figures((ROOT / "samples" / "valset_pdf" / "hw_graph.pdf").read_bytes()) == []   # 그림 없는 PDF


def test_image_messages_per_provider():
    from otp_ai.llm import _claude_content, _openai_content, loggable, text_of
    c = [{"type": "text", "text": "옮기세요"}, {"type": "image", "media_type": "image/png", "data": "QUJD"}]
    assert _openai_content(c)[1] == {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}}
    assert _claude_content(c)[1] == {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}}
    assert loggable([{"role": "user", "content": c}])[0]["content"][1] == {"type": "image", "media_type": "image/png", "bytes": 3}
    assert text_of(c) == "옮기세요" and _openai_content("글") == "글"


def test_clean_transcript():
    from otp_ai.ocr import clean_transcript
    assert clean_transcript("다음은 옮긴 글입니다.\n```\n  def f():\n      pass\n\n\n\nx\n```\n") == ["  def f():", "      pass", "", "x"]


def test_ingest_needs_ocr_for_images():
    with pytest.raises(IngestError) as e:
        ingest((VO / "photo_code.jpg").read_bytes(), "photo_code.jpg")
    assert e.value.code == "E_OCR_REQUIRED"
    from otp_ai.ocr import OcrDoc
    doc = OcrDoc("image", pages=[["#include <stdio.h>", "", "int main(void) {", "    return 0;", "}"]])
    src = ingest_many([("photo_code.jpg", (VO / "photo_code.jpg").read_bytes(), False)], ocr={"photo_code.jpg": doc})
    assert src.kind == "text" and src.lines[0] == "[p.1]" and "    return 0;" in src.lines
    assert src.meta["documents"][0]["source"] == "ocr"
    fig = OcrDoc("figures", figures={1: [(1, ["$ ./queue", "0 1 4 9 16"])]})
    src = ingest_many([("t.pdf", (VO / "text_with_figure.pdf").read_bytes(), False)], ocr={"t.pdf": fig})
    i = src.lines.index("[그림 p.1-1]")
    assert src.lines[i + 1:i + 3] == ["$ ./queue", "0 1 4 9 16"] and src.meta["documents"][0]["figures"] == 1


def test_run_job_ocr_flows_fake(monkeypatch):
    import asyncio
    from otp_ai import config
    from otp_ai.llm import LLM
    from otp_ai.runner import run_job
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    run = lambda name, **kw: asyncio.run(run_job(LLM(), (VO / name).read_bytes(), name, **kw))
    job = run("scan_hw_graph.pdf", scope="solve")   # 스캔 PDF → 받아쓰기 → 글 과제 (가짜 받아쓰기에 문제 2개)
    assert job.status == "ready" and len(job.extract.todo_sites) == 2 and job.source.lines[0] == "[p.1]"
    assert job.source.meta["documents"][0]["source"] == "ocr"
    assert run("photo_code.jpg").status == "ready"
    job = run("text_with_figure.pdf")               # 텍스트 PDF 속 그림
    assert job.status == "ready" and "[그림 p.1-1]" in job.source.lines and "$ python3 run.py" in job.source.lines


def test_duplicate_figures_are_transcribed_once(monkeypatch):
    """같은 그림이 여러 쪽에 나오면 한 번만 받아쓰고 나머지는 처음 그림을 가리킨다."""
    import asyncio
    from otp_ai.llm import LLM, use_provider
    from otp_ai.ocr import transcribe_inputs
    figs = IM.pdf_figures((VO / "dup_figure.pdf").read_bytes())
    assert [(f.page, f.index, f.dup_of) for f in figs] == [(1, 1, None), (2, 1, (1, 1))]
    with use_provider("fake"):
        docs = asyncio.run(transcribe_inputs(LLM(), [("dup.pdf", (VO / "dup_figure.pdf").read_bytes(), False)]))
    d = docs["dup.pdf"]
    assert d.calls == 1 and d.duplicates == 1 and d.figures[2] == [(1, ["(p.1-1 그림과 같은 그림)"])]
    src = ingest_many([("dup.pdf", (VO / "dup_figure.pdf").read_bytes(), False)], ocr=docs)
    assert src.meta["documents"][0]["ocr_duplicates"] == 1


def test_unreadable_is_normalized():
    from otp_ai.ocr import UNREADABLE, clean_transcript
    assert clean_transcript("a\n(판독 불능)\n[illegible] b\n（읽을 수 없음）") == ["a", UNREADABLE, f"{UNREADABLE} b", UNREADABLE]
    assert clean_transcript("") == [] and UNREADABLE == "[판독 불가]"


def test_failed_transcription_becomes_unreadable(monkeypatch):
    import asyncio
    from otp_ai import ocr
    from otp_ai.llm import LLM

    async def boom(*a, **k):
        raise RuntimeError("vision down")
    monkeypatch.setattr(ocr, "transcribe_image", boom)
    docs = asyncio.run(ocr.transcribe_inputs(LLM(), [("p.jpg", (VO / "photo_code.jpg").read_bytes(), False)]))
    assert docs["p.jpg"].pages == [["[판독 불가]"]] and docs["p.jpg"].failed == 1
