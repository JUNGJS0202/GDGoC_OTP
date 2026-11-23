"""입력 길이 제한: 70쪽·예상 120k토큰을 넘으면 거부. 모든 공급자 같음 (v2: 로컬 전환 없앰)."""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.config import settings  # noqa: E402
from otp_ai.ingest.source import ingest  # noqa: E402
from otp_ai.limits import check_limits, count_pages, source_tokens  # noqa: E402

EP = ROOT / "samples" / "edge_pdf"
VP = ROOT / "samples" / "valset_pdf"


def test_check_limits_matrix():
    assert check_limits(10, 5_000) is None
    assert check_limits(35, 50_000) is None                      # 예전엔 API면 로컬 전환, 이제 그대로 처리
    assert "71쪽" in check_limits(71, None)
    from otp_ai.limits import max_input_tokens
    assert "토큰" in check_limits(10, max_input_tokens() + 1)   # v3-3: 검색이 켜져 있으면 300k, 끄면 120k (test_retrieve)
    assert check_limits(10, settings.max_input_tokens + 1) is None


def test_count_pages_and_tokens():
    items = [("long_35p.pdf", (EP / "long_35p.pdf").read_bytes(), False), ("a.png", b"x", False), ("a.py", b"x=1", False)]
    assert count_pages(items) == 36
    src = ingest((VP / "hw_graph.pdf").read_bytes(), "hw_graph.pdf")
    assert 300 < source_tokens(src) < 5_000


def test_context_budget_per_provider():
    from otp_ai.generate import context_budget
    assert context_budget("local") == settings.context_tokens == 131072
    assert context_budget("gpt") == context_budget("fake") == settings.api_context_tokens == 32768


def test_long_pdf_keeps_provider(monkeypatch):
    """긴 PDF도 고른 공급자 그대로 처리하고(로컬로 바꾸지 않음), 70쪽을 넘으면 거부."""
    from otp_ai import runner
    from otp_ai.llm import LLM
    monkeypatch.setattr(settings, "llm_provider", "fake")
    run = lambda name: asyncio.run(runner.run_job(LLM(), (EP / name).read_bytes(), name))
    job = run("long_35p.pdf")
    assert job.status == "ready" and job.provider == "fake" and job.input_note is None
    job = run("long_75p.pdf")
    assert job.status == "failed" and job.error_code == "E_TOO_LARGE"
