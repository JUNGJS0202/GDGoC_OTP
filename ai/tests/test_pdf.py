"""3단계: PDF(텍스트 레이어). 생성한 PDF로 추출 규칙을 확인 (LLM 불필요)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("pdfplumber")

from otp_ai.ingest.source import IngestError, ingest, ingest_many  # noqa: E402
from otp_ai.ingest.todos import find_questions  # noqa: E402

VP = ROOT / "samples" / "valset_pdf"
EP = ROOT / "samples" / "edge_pdf"


def test_pdf_lines_pages_code_and_running_text():
    src = ingest((VP / "hw_graph.pdf").read_bytes(), "hw_graph.pdf")
    assert src.kind == "text" and src.documents[0].kind == "text"
    assert src.lines[0] == "[p.1]" and "[p.2]" in src.lines
    assert [p["page"] for p in src.meta["pages"]] == [1, 2] and src.meta["pages"][1]["start"] == src.lines.index("[p.2]") + 1
    # 꼬리말·머리말: 처음 나온 쪽에만 남기고 반복은 지움 (슬라이드 제목 같은 정보를 잃지 않게)
    assert sum("배포 금지" in ln for ln in src.lines) <= 1 and sum("2026 가을 학기" in ln for ln in src.lines) <= 1
    assert "def bfs_dist(graph, start):" in src.lines and "    dist[start] = 0" in src.lines  # 코드 들여쓰기
    assert any(ln.startswith("    # TODO") for ln in src.lines)
    assert [s.label for s in src.documents[0].segments] == ["안내", "문제 1", "문제 2", "문제 3", "문제 4"]
    assert len(find_questions(src)) == 4


def test_pdf_two_columns_and_hyphens():
    src = ingest((VP / "paper_2col.pdf").read_bytes(), "paper_2col.pdf")
    text = "\n".join(src.lines)
    # 왼쪽 단(Problem 1, 2) 다음에 오른쪽 단(Problem 3, 4)
    order = [text.index(f"Problem {i}") for i in (1, 2, 3, 4)]
    assert order == sorted(order)
    assert "recurrence" in text and "re‐" not in text and "al‐" not in text   # 줄 끝 하이픈 연결
    assert src.meta["documents"][0]["hyphen_joined"] > 0


@pytest.mark.parametrize("name,code", [("scanned.pdf", "E_PDF_NO_TEXT"), ("broken.pdf", "E_PDF_INVALID"), ("long_75p.pdf", "E_TOO_LARGE")])
def test_pdf_failures(name, code):
    with pytest.raises(IngestError) as e:
        ingest((EP / name).read_bytes(), name)
    assert e.value.code == code


def test_pdf_with_code_file_multi_doc():
    src = ingest_many([("bfs.py", b"def bfs(g, s):\n    pass\n", False), ("hw_graph.pdf", (VP / "hw_graph.pdf").read_bytes(), False)])
    assert [d.kind for d in src.documents] == ["code", "text"]
    p1 = src.meta["pages"][0]
    assert src.lines[p1["start"] - 1] == "[p.1]" and p1["doc"] == "d2"


def test_run_job_pdf_question_flow_fake(monkeypatch):
    import asyncio
    from otp_ai import config
    from otp_ai.llm import LLM
    from otp_ai.runner import run_job
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    job = asyncio.run(run_job(LLM(), (VP / "hw_graph.pdf").read_bytes(), "hw_graph.pdf", scope="solve"))
    assert job.status == "ready" and len(job.extract.todo_sites) == 4
    assert all(c["kind"] == "question" for c in job.concepts if c["role"] == "task")
    # 스캔 PDF는 4단계부터 받아쓰기로 처리 (tests/test_ocr.py). ingest만 부르면 여전히 E_PDF_NO_TEXT


def test_pdf_35_pages_is_accepted_now():
    """쪽 제한 70쪽 (예전 30쪽). 35쪽은 받되, 외부 API면 로컬로만 처리 (tests/test_limits.py)."""
    src = ingest((EP / "long_35p.pdf").read_bytes(), "long_35p.pdf")
    assert [p["page"] for p in src.meta["pages"]][-1] == 35


def test_mono_line_spacing_with_proportional_korean():
    """코드 줄(Menlo) 속 한글은 대체 글꼴(AppleGothic, 비례폭)이라 한글 단어로 칸 폭을 재면
    공백이 두 배가 된다 → 고정폭 ASCII 단어로 칸 폭을 재고, 반 칸보다 좁은 간격은 붙인다."""
    from otp_ai.ingest.pdf import _group_lines, _mono_cell
    W = lambda x0, x1, t, f: {"x0": x0, "x1": x1, "top": 100.0, "bottom": 108.0, "text": t, "fontname": f, "size": 8.0}
    words = [W(100.0, 128.8, "raise", "Menlo-Regular"), W(134.56, 146.08, "<-", "Menlo-Regular"),
             W(150.88, 158.48, "쓸", "AppleGothic"), W(165.28, 192.08, "상수와", "AppleGothic"), W(194.08, 199.84, ".", "Menlo-Regular")]
    cw = _mono_cell(words)
    assert 4.5 < cw < 6.5
    assert _group_lines(words, cw)[0].text == "raise <- 쓸 상수와."


def test_words_split_by_font_subset_are_joined():
    """실제 README PDF: 같은 글꼴의 부분 집합(AAAAAA+ / AAAAAB+)이 글자마다 바뀌어 pdfplumber가 단어를 나눔
    ("대|역", 간격 2.0pt). 공백 글자가 없고 간격이 x_tolerance(3pt) 이하면 붙이고, 진짜 띄어쓰기(6.8pt)는 둔다.
    공백 글자가 사이에 있으면 간격이 좁아도 띄운다."""
    from otp_ai.ingest.pdf import _group_lines
    W = lambda x0, x1, t, f: {"x0": x0, "x1": x1, "top": 100.0, "bottom": 108.0, "text": t, "fontname": f, "size": 7.6}
    words = [W(131.2, 158.0, "주소는", "AAAAAA+AppleGothic"), W(164.8, 172.4, "대", "AAAAAA+AppleGothic"),
             W(174.4, 182.0, "역", "AAAAAB+AppleGothic"), W(188.8, 206.0, "전체", "AAAAAB+AppleGothic"),
             W(208.0, 225.2, "에서", "AAAAAA+AppleGothic")]
    assert _group_lines(words)[0].text == "주소는 대역 전체에서"
    assert _group_lines(words, spaces=[(100.0, 172.5, 174.3)])[0].text == "주소는 대 역 전체에서"


def _w(text, x0, x1, top=100.0, font="F1", size=10.0, tight=False):
    w = {"text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + size, "fontname": font, "size": size}
    if tight:
        w["tight"] = True
    return w


def test_v2_tight_split_words_keep_spaces_latin_only():
    """v2-D: 논문처럼 띄어쓰기 글자가 없는 쪽은 글자 크기 비례로 단어를 다시 나눈다(tight). 같은 글꼴의 라틴 단어는
    좁은 간격도 띄우고, 한글 음절은 예전처럼 붙인다."""
    from otp_ai.ingest.pdf import _group_lines
    latin = [_w("Attention", 10, 50, tight=True), _w("is", 52, 60, tight=True), _w("all", 62, 75, tight=True)]
    assert _group_lines(latin)[0].text == "Attention is all"
    ko = [_w("제출", 10, 30, tight=True), _w("방법", 32, 52, tight=True)]
    assert _group_lines(ko)[0].text == "제출방법"
    # tight가 아니면 기존 규칙: 공백 글자가 없고 간격이 X_TOL 이하면 붙임 (글꼴 부분집합으로 나뉜 한 단어)
    assert _group_lines([_w("Atten", 10, 30), _w("tion", 32, 50, font="F2")])[0].text == "Attention"


def test_v2_cid_garbage_page_and_narrow_center_gap():
    from otp_ai.ingest.pdf import _cid_garbage, _columns
    assert _cid_garbage(["(cid:12)(cid:7)(cid:44) ab"]) and not _cid_garbage(["보통 글이 대부분인 쪽입니다 (cid:3)"]) and not _cid_garbage([])
    # 가운데를 가로지르는 줄인데 단어 경계가 가운데에 걸림(간격 2pt < GUTTER_MIN) → 2단으로 나누지 않음
    words = []
    for i in range(30):
        words += [_w("left", 40, 290, top=100 + 14 * i), _w("right", 292, 560, top=100 + 14 * i)]
    assert len(_columns(words, 600)) == 1
    # 진짜 2단 (가운데 여백 20pt)
    words = []
    for i in range(30):
        words += [_w("left", 40, 290, top=100 + 14 * i), _w("right", 310, 560, top=100 + 14 * i)]
    assert len(_columns(words, 600)) == 4
