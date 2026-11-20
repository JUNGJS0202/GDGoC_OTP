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
    assert not any("배포 금지" in ln or "2026 가을 학기" in ln for ln in src.lines)          # 꼬리말·머리말 지움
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


@pytest.mark.parametrize("name,code", [("scanned.pdf", "E_PDF_NO_TEXT"), ("broken.pdf", "E_PDF_INVALID"), ("long_35p.pdf", "E_TOO_LARGE")])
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
    bad = asyncio.run(run_job(LLM(), (EP / "scanned.pdf").read_bytes(), "scanned.pdf"))
    assert bad.status == "failed" and bad.error_code == "E_PDF_NO_TEXT"
