"""v2-0-3: 새 입력 형식 (csv·tsv·xlsx 데이터 문서, docx·pptx·tex 글 문서, 오피스 속 그림 받아쓰기)."""
import asyncio
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("openpyxl")
pytest.importorskip("docx")
pytest.importorskip("pptx")

from otp_ai.ingest.source import IngestError, ingest, ingest_many  # noqa: E402

VO = ROOT / "samples" / "valset_office"


def test_csv_data_document():
    src = ingest((VO / "survey.csv").read_bytes(), "survey.csv")
    d = src.documents[0]
    assert d.kind == "data" and src.lines[0].startswith("[데이터] survey.csv: 120행 × 4열")
    assert any(ln.startswith("hours | 수 | 0 | 평균 ") for ln in src.lines)
    assert "… (나머지 100행은 원본 파일에 있음)" in src.lines
    meta = src.meta["documents"][0]
    assert meta["rows"] == 120 and [c["type"] for c in meta["columns"]] == ["글", "수", "수", "수"]
    tsv = ingest(b"a\tb\n1\t2\n3\t4\n", "t.tsv")
    assert tsv.meta["documents"][0]["delimiter"] == "tab" and "a | b" in tsv.lines


def test_xlsx_sheet_per_document():
    src = ingest((VO / "lab_data.xlsx").read_bytes(), "lab_data.xlsx")
    assert [d.name for d in src.documents] == ["lab_data.xlsx#단진자", "lab_data.xlsx#옴의 법칙"]
    assert all(d.kind == "data" for d in src.documents)
    assert any("값 없음" in ln for ln in src.lines)   # 계산 값이 저장되지 않은 수식 칸


def test_docx_headings_tables_and_figure_in_place():
    from otp_ai.ocr import transcribe_inputs
    from otp_ai.llm import LLM, use_provider
    raw = (VO / "guide.docx").read_bytes()
    src = ingest(raw, "guide.docx")
    assert [s.label for s in src.documents[0].segments] == ["안내", "문제 1", "문제 2", "문제 3"]
    assert "1 | insert 5, 3, 8" in src.lines and not any("\x00" in ln for ln in src.lines)
    with use_provider("fake"):
        docs = asyncio.run(transcribe_inputs(LLM(), [("guide.docx", raw, False)]))
    src = ingest_many([("guide.docx", raw, False)], ocr=docs)
    i, j = src.lines.index("[그림 1]"), next(k for k, ln in enumerate(src.lines) if ln.startswith("- 채점 기준"))
    assert src.lines.index("### 문제 3") < i < j   # 그림 글은 문제 3 본문 자리에
    assert src.meta["documents"][0]["figures"] == 1


def test_pptx_slides_notes_and_pages():
    from otp_ai.limits import count_pages
    raw = (VO / "pitch.pptx").read_bytes()
    src = ingest(raw, "pitch.pptx")
    assert src.lines[0] == "[s.1]" and "## 문제 정의" in src.lines and "기간 | 할 일" in src.lines
    assert "(발표자 노트)" in src.lines
    assert [p["page"] for p in src.meta["pages"]] == [1, 2, 3, 4] and src.meta["pages"][0]["unit"] == "slide"
    assert count_pages([("pitch.pptx", raw, False)]) == 4


def test_tex_sections():
    src = ingest((VO / "hw.tex").read_bytes(), "hw.tex")
    assert src.lines[0] == "## 문제 1" and not any(ln.startswith("\\begin{document}") for ln in src.lines)
    assert [s.label for s in src.documents[0].segments] == ["문제 1", "문제 2", "문제 3"]


@pytest.mark.parametrize("name,raw,code", [
    ("broken.xlsx", b"PK\x03\x04 not really", "E_OFFICE_INVALID"),
    ("broken.docx", b"not a zip", "E_OFFICE_INVALID"),
    ("broken.pptx", b"not a zip", "E_OFFICE_INVALID"),
    ("ragged.csv", b"a,b,c\n1,2\n3\n4,5,6,7\n8\n9,1\n", "E_DATA_INVALID"),
    ("old.xls", b"\xd0\xcf\x11\xe0", "E_UNSUPPORTED_TYPE"),
])
def test_office_failures(name, raw, code):
    with pytest.raises(IngestError) as e:
        ingest(raw, name)
    assert e.value.code == code


def test_data_too_large(monkeypatch):
    import importlib
    office = importlib.import_module("otp_ai.ingest.office")
    monkeypatch.setattr(office, "MAX_DATA_ROWS", 10)
    with pytest.raises(IngestError) as e:
        ingest(("x\n" + "1\n" * 11).encode(), "big.csv")
    assert e.value.code == "E_DATA_TOO_LARGE"


def test_data_with_instructions_multi_doc():
    src = ingest_many([("survey.csv", (VO / "survey.csv").read_bytes(), False)], instructions="survey.csv로 회귀 분석을 하시오.")
    assert [d.kind for d in src.documents] == ["text", "data"] and src.kind == "multi"


def test_length_requirement_and_basic_checks():
    from otp_ai.checkers import basic, length_requirement, measure
    assert length_requirement("400자 내외로 비평하시오") == (400, "chars", "about")
    assert length_requirement("Write a 150-word essay") == (150, "words", "about")
    assert length_requirement("5문장 이내로 요약") == (5, "sentences", "max")
    assert length_requirement("1,000자 이상") == (1000, "chars", "min")
    assert length_requirement("힙의 높이를 구하시오") is None
    assert length_requirement("3자리 수를 만드시오. 2자 간 협상") is None   # '자리', '2자 간'은 분량이 아님
    assert length_requirement("(300자)") == (300, "chars", "about")
    assert measure("I like it. However, it is hard.", "words") == 7
    src = ingest(b"1. Write a 10-word essay in English.\n", "q.txt")
    c = {"id": "c1", "ranges": [[1, 1]]}
    assert [d["ok"] for d in basic(src, c, "one two three")] == [True, False]
    assert [d["ok"] for d in basic(src, c, "one two three four five six seven eight nine ten")] == [True, True]


def test_check_submission_fake():
    """글 문제 답안 점검: 결정적 점검(분량 요구 여러 개) + 체크리스트. 결정적 미달이면 looks_correct가 될 수 없다."""
    from otp_ai import grading as G
    import asyncio as aio
    from otp_ai.llm import LLM, use_provider
    s = ingest((ROOT / "samples" / "valset_genre" / "humanities_mix.txt").read_bytes(), "humanities_mix.txt")
    c = {"id": "c1", "name": "녹지 글 요약·비평", "summary": "요약과 비평", "kind": "question", "role": "task",
         "ranges": [[5, 8]], "genre": "reading"}
    rub = {"task": "t", "points": [{"id": "p1", "text": "핵심 주장 요약", "lines": [5, 8], "category": "requirement"}]}
    with use_provider("fake"):
        r = aio.run(G.check_submission(LLM(), s, c, rub, "짧음", job_id="j"))
    assert r["checker"] == "reading" or r["checker"] == "question"
    det = {d["id"]: d["ok"] for d in r["deterministic"]}
    assert {k: det[k] for k in ("nonempty", "length_sentences", "length_chars")} == {"nonempty": True, "length_sentences": True, "length_chars": False}   # 5문장 이내 OK, 400자 내외 미달 (C단계부터 reading은 원문 대조도)
    assert r["verdict"] == "needs_work" and r["items"][0]["status"] == "issue"


def test_original_image_helper():
    """v2-1: 받아쓴 쪽·그림의 원본 그림 (백엔드가 원문 뷰어의 '원본 보기'에 씀)."""
    from otp_ai.ingest.images import original_image
    VO_OCR = ROOT / "samples" / "valset_ocr"
    raw = (VO_OCR / "text_with_figure.pdf").read_bytes()
    assert original_image(raw, "a.pdf", 1)[:4] == b"\x89PNG" and original_image(raw, "a.pdf", 1, 1)[:4] == b"\x89PNG"
    assert original_image(raw, "a.pdf", 9) is None
    assert original_image((VO / "pitch.pptx").read_bytes(), "pitch.pptx", 4, 1)[:4] == b"\x89PNG"
    assert original_image((VO / "pitch.pptx").read_bytes(), "pitch.pptx", 1, None) is None
    assert original_image((VO / "guide.docx").read_bytes(), "guide.docx", None, 1)[:4] == b"\x89PNG"


def test_scrub_leaks():
    """답안 점검 댓글의 정답 보호: 답에만 있는 내용·학생 글에 없는 예시 문장을 뺀다."""
    from otp_ai.grading import _answer_grams, scrub_leaks
    rub = {"points": [{"text": "SE = σ/√n 관계를 쓴다", "category": "concept"},
                      {"text": "n이 4배가 되면 표준오차가 절반이 됨을 보인다", "category": "steps"}]}
    ag = _answer_grams(rub, "표준오차를 정의하고 표본 크기가 4배가 되면 어떻게 되는지 설명하시오.", "표준오차는 오차다.")
    assert scrub_leaks("SE = σ/√n 공식이 언급되지 않음. 정의를 다시 보세요.", ag, "표준오차는 오차다.", "FB") == "정의를 다시 보세요."
    assert scrub_leaks("표준오차가 절반이 됨을 보이지 않음.", ag, "x", "FB") == "FB"
    assert "[예시 생략]" in scrub_leaks("예시(예: 'Last week I stayed up until 2 a.m. watching videos')가 없다.", set(), "I like it.", "FB")
    assert scrub_leaks("'I want to sleep early'로 밝혔다.", set(), "I want to sleep early. However", "FB") == "'I want to sleep early'로 밝혔다."
