"""입력 길이 제한: 70쪽·예상 120k토큰을 넘으면 거부, 외부 API는 30쪽·30k토큰을 넘으면 로컬로만."""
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
    assert check_limits(10, 5_000, "gpt") == ("ok", "")
    assert check_limits(71, None, "local")[0] == "reject"
    assert check_limits(10, settings.max_input_tokens + 1, "local")[0] == "reject"
    v, msg = check_limits(35, None, "claude")
    assert v == "to_local" and "35쪽" in msg and "로컬" in msg
    assert check_limits(5, settings.api_max_input_tokens + 1, "gpt")[0] == "to_local"
    assert check_limits(35, 50_000, "local") == ("ok", "")       # 로컬은 70쪽·120k까지 그대로


def test_count_pages_and_tokens():
    items = [("long_35p.pdf", (EP / "long_35p.pdf").read_bytes(), False), ("a.png", b"x", False), ("a.py", b"x=1", False)]
    assert count_pages(items) == 36
    src = ingest((VP / "hw_graph.pdf").read_bytes(), "hw_graph.pdf")
    assert 300 < source_tokens(src) < 5_000


def test_context_budget_per_provider():
    from otp_ai.generate import context_budget
    assert context_budget("local") == settings.context_tokens == 131072
    assert context_budget("gpt") == context_budget("fake") == settings.api_context_tokens == 32768


def test_api_job_switches_to_local_for_long_pdf(monkeypatch):
    """외부 API 공급자로 긴 PDF를 올리면 job이 로컬로 바뀌고 안내가 붙는다.
    (테스트는 'fake'를 외부 API처럼 다루고, 실제 로컬을 부르지 않게 공급자 전환만 막는다)"""
    from otp_ai import limits, runner
    from otp_ai.llm import LLM
    monkeypatch.setattr(settings, "llm_provider", "fake")
    monkeypatch.setattr(limits, "API_PROVIDERS", ("fake",))
    monkeypatch.setattr(limits, "provider_configured", lambda p: True)
    monkeypatch.setattr(runner, "set_provider", lambda p: None)
    run = lambda name: asyncio.run(runner.run_job(LLM(), (EP / name).read_bytes(), name))
    job = run("long_35p.pdf")
    assert job.status == "ready" and job.provider == "local" and "로컬 모델로 처리" in (job.input_note or "")
    assert job.input_note in job.notes
    job = run("long_75p.pdf")
    assert job.status == "failed" and job.error_code == "E_TOO_LARGE" and job.provider == "fake"
