"""v2 판정 한 규칙: 이슈·항목·단계마다 모델이 심각도(major|minor)를 매기고, major가 없으면 looks_correct (유형별 예외 규칙 없음)."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import grading as G  # noqa: E402
from otp_ai.ingest.source import ingest_many  # noqa: E402

TASK = "# 과제\n\n## 문항 1\n위 글을 300자 안팎으로 요약하시오.\n"
RUBRIC = {"points": [{"id": "p1", "category": "claim", "text": "핵심 주장", "lines": [3, 4]}, {"id": "p2", "category": "evidence", "text": "근거", "lines": [3, 4]}]}


def _run(monkeypatch, obj, genre="reading", text="요약 답안입니다. " * 30):
    async def fake(*a, **k):
        return SimpleNamespace(obj=obj)
    monkeypatch.setattr(G, "call_json", fake)
    src = ingest_many([("a.md", TASK.encode(), False)])
    c = {"id": "c1", "name": "문항", "summary": "s", "genre": genre, "ranges": [[3, 4]]}
    return asyncio.run(G.check_submission(None, src, c, RUBRIC, text, job_id="j"))


def test_minor_only_is_correct_even_if_model_says_needs_work(monkeypatch):
    r = _run(monkeypatch, {"items": [{"id": "p1", "status": "ok"}, {"id": "p2", "status": "issue", "severity": "minor", "comment": "더 넣으면 좋음"}],
                           "issues": [{"text": "표현을 다듬을 수 있음", "severity": "minor"}], "verdict": "needs_work"})
    assert r["verdict"] == "looks_correct" and r["items"][1]["severity"] == "minor" and r["issues"][0]["severity"] == "minor"


def test_major_issue_or_item_is_needs_work(monkeypatch):
    r = _run(monkeypatch, {"items": [{"id": "p1", "status": "ok"}, {"id": "p2", "status": "ok"}],
                           "issues": [{"text": "원문과 다른 수치", "severity": "major"}], "verdict": "looks_correct"})
    assert r["verdict"] == "needs_work"
    r = _run(monkeypatch, {"items": [{"id": "p1", "status": "issue", "severity": "major"}, {"id": "p2", "status": "ok"}],
                           "issues": [], "verdict": "looks_correct"})
    assert r["verdict"] == "needs_work"


def test_missing_severity_counts_as_major_and_incomplete_kept(monkeypatch):
    r = _run(monkeypatch, {"items": [{"id": "p1", "status": "issue"}, {"id": "p2", "status": "ok"}], "issues": [], "verdict": "looks_correct"})
    assert r["items"][0]["severity"] == "major" and r["verdict"] == "needs_work"
    r = _run(monkeypatch, {"items": [{"id": "p1", "status": "issue", "severity": "major"}, {"id": "p2", "status": "issue"}],
                           "issues": [], "verdict": "incomplete"})
    assert r["verdict"] == "incomplete"


def test_same_rule_for_every_genre_and_deterministic_failure_is_major(monkeypatch):
    obj = {"items": [{"id": "p1", "status": "issue", "severity": "minor"}, {"id": "p2", "status": "ok"}], "issues": [], "verdict": "needs_work"}
    for genre in ("question", "proof", "data", "case", "design"):   # proposal은 지침 항목 점검(outline_items)이 이 답에서 미달
        assert _run(monkeypatch, obj, genre)["verdict"] == "looks_correct", genre
    # 분량 요구(300자 안팎)를 크게 밑돌면 결정적 점검 미달 → major가 없어도 맞음이 될 수 없음
    assert _run(monkeypatch, obj, "reading", text="짧은 요약.")["verdict"] == "needs_work"


def test_length_range_is_min_and_max():
    """'2~3문장', '300-400자'는 최소·최대 두 요구 (전에는 뒤의 수만 '내외'로 읽어 2문장 답을 미달로 봄 — v2 최종 외국어 세트)."""
    from otp_ai.checkers import length_requirements, measure
    assert length_requirements("일본어로 2~3문장으로 요약하시오") == [(2, "sentences", "min"), (3, "sentences", "max")]
    assert length_requirements("300-400자로 쓰시오") == [(300, "chars", "min"), (400, "chars", "max")]
    assert length_requirements("400자 내외, 5문장 이내") == [(400, "chars", "about"), (5, "sentences", "max")]
    assert measure("秋田工場が完成しました。注文から納品までが短くなります。", "sentences") == 2
