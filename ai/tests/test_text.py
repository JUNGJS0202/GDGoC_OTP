"""2단계: 지시문(글) 문서 · 여러 문서 입력 · 글 문제(kind=question). LLM 불필요 (가짜 LLM)."""
import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ingest.source import IngestError, ingest, ingest_many, split_problems  # noqa: E402
from otp_ai.ingest.todos import find_questions, find_todos  # noqa: E402

VAL = ROOT / "samples" / "valset"
VT = ROOT / "samples" / "valset_text"


@pytest.fixture()
def fake_llm(monkeypatch):
    from otp_ai import config
    from otp_ai.llm import LLM
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    calls: list[dict] = []
    return LLM(log_hook=lambda rec: calls.append(rec) or len(calls)), calls


def _run(llm, raw, name, **kw):
    from otp_ai.runner import run_job
    return asyncio.run(run_job(llm, raw, name, **kw))


def test_single_file_without_instructions_is_unchanged():
    raw = (VAL / "03_text_stats.py").read_bytes()
    a, b = ingest(raw, "03_text_stats.py"), ingest_many([("03_text_stats.py", raw, False)])
    assert a.lines == b.lines and a.kind == b.kind == "py" and [c.__dict__ for c in a.chunks] == [c.__dict__ for c in b.chunks]


def test_split_problems_families():
    assert [x[2] for x in split_problems(["안내", "1. 첫째", "설명", "2. 둘째"])] == ["안내", "문제 1", "문제 2"]
    assert [x[2] for x in split_problems(["## 문제 1", "a", "## 문제 2", "b"])] == ["문제 1", "문제 2"]
    assert [x[2] for x in split_problems(["(1) a", "(2) b", "(3) c"])] == ["문제 1", "문제 2", "문제 3"]
    assert [x[2] for x in split_problems(["그냥 글", "번호 없음"])] == ["본문"]
    assert [x[2] for x in split_problems(["3. 셋째부터", "4. 넷째"])] == ["본문"]


def test_text_documents_and_problem_sites():
    for f, n in [("ds_essay.txt", 3), ("prob_calc.md", 4), ("db_mixed.txt", 3), ("os_unnumbered.txt", 0)]:
        src = ingest_many([(f, (VT / f).read_bytes(), False)])
        assert src.kind == "text" and src.documents[0].kind == "text" and src.documents[0].lang is None
        assert len(find_questions(src)) == n and find_todos(src) == []
        assert ingest((VT / f).read_bytes(), f).lines == src.lines   # ingest()도 글 문서를 받는다


def test_instructions_become_a_document():
    raw = (VAL / "03_text_stats.py").read_bytes()
    instr = (VT / "03_text_stats_instructions.txt").read_text()
    src = ingest_many([("03_text_stats.py", raw, False)], instr)
    assert src.kind == "multi" and [d.kind for d in src.documents] == ["text", "code"]
    assert src.lines[0].startswith("# === 문서 1: 과제 안내문")
    code = src.documents[1]
    single = find_todos(ingest(raw, "03_text_stats.py"))
    multi = find_todos(src)
    assert [t.where for t in multi] == [t.where for t in single]
    assert [t.start - code.start for t in multi] == [t.start for t in single]


def test_unsupported_and_empty_text():
    with pytest.raises(IngestError) as e:
        ingest_many([("notes.rtf", b"hi", False)])
    assert e.value.code == "E_UNSUPPORTED_TYPE"
    with pytest.raises(IngestError) as e:
        ingest_many([("a.txt", b"   \n\n", False)])
    assert e.value.code == "E_EMPTY"


def test_question_bundle_validation():
    from otp_ai.fake import _question_bundle
    from otp_ai.validate import validate_bundle
    c = {"id": "c1", "name": "문제 1", "summary": "s", "kind": "question", "role": "task", "ranges": [(5, 6)]}
    v = validate_bundle(_question_bundle(c), c, 21, "normal", mode="task")
    assert v.ok, v.reasons
    pts = v.bundle["rubric"]["points"]
    assert {p["category"] for p in pts} == {"requirement", "concept", "steps", "caution"}
    assert [p["basis"] for p in pts] == ["source", "general", "source", "general"] and pts[1]["lines"] == [5, 6]
    b = _question_bundle(c)
    for p in b["rubric"]["points"]:
        p["basis"] = "general"
        p.pop("lines", None)
    v = validate_bundle(b, c, 21, "normal", mode="task")
    assert not v.ok and any("source 포인트" in r for r in v.reasons)
    b = _question_bundle(c)
    b["rubric"]["points"][2]["text"] = "두 눈의 합이 7이 되는 경우는 여섯 가지이고 전체 36가지로 나눈다"
    b["lesson"]["blocks"][2]["steps"].append("두 눈의 합이 7이 되는 경우는 여섯 가지이고 전체 36가지로 나눈다")
    v = validate_bundle(b, c, 21, "normal", mode="task")
    assert not v.ok and any("채점 포인트와 거의 같은 문장" in r for r in v.reasons)


def test_finalize_solve_trims_wide_question_ranges():
    """실측(목업 text1_solve, prob_calc.md): LLM이 문제 k 범위를 [안내 시작, 문제 k 끝]으로 넓게 잡음 → 자기 문제로 줄임."""
    from otp_ai.generate import finalize_solve
    src = ingest_many([("prob_calc.md", (VT / "prob_calc.md").read_bytes(), False)])
    sites = [t.as_dict() for t in find_questions(src)]
    cs = [{"name": f"문제 {i}", "summary": "s", "kind": "question", "role": "task", "ranges": [(3, e)], "needs": []}
          for i, e in enumerate([6, 8, 17, 20], 1)]
    out, added = finalize_solve(cs, sites, src, 30)
    assert added == 0 and [c["ranges"] for c in out if c["role"] == "task"] == [[(s["start"], s["end"])] for s in sites]


def test_run_job_text_only_question_flow_fake(fake_llm):
    from otp_ai import grading as G
    llm, _ = fake_llm
    job = _run(llm, None, None, instructions=(VT / "prob_calc.md").read_text(), scope="solve")
    assert job.status == "ready" and job.source.kind == "text" and len(job.extract.todo_sites) == 4
    qs = [c for c in job.concepts if c["role"] == "task"]
    assert len(qs) == 4 and all(c["kind"] == "question" for c in qs) and all(job.bundles[c["id"]].status == "ok" for c in qs)
    b = job.bundles[qs[0]["id"]]
    assert G.hint_levels(qs[0]) == ["방향", "개념", "풀이 단계"]
    assert G.next_hint(qs[0], {"hints": b.hints, "rubric": b.rubric}, 0).startswith("[방향]")


def test_run_job_code_plus_instruction_file_fake(fake_llm):
    llm, calls = fake_llm
    job = _run(llm, (VAL / "03_text_stats.py").read_bytes(), "03_text_stats.py", scope="solve",
               files=[("03_text_stats_instructions.txt", (VT / "03_text_stats_instructions.txt").read_bytes())])
    assert job.status == "ready" and len(job.extract.todo_sites) == 4
    assert [d.kind for d in job.source.documents] == ["code", "text"]
    assert all(c["kind"] != "question" for c in job.concepts)
    reqs = [str(rec.get("request") or rec.get("messages") or rec) for rec in calls]
    assert all("과제 안내문:\n<instructions>" not in r for r in reqs)


def test_run_job_unnumbered_text_asks_llm_fake(fake_llm):
    llm, _ = fake_llm
    job = _run(llm, (VT / "os_unnumbered.txt").read_bytes(), "os_unnumbered.txt", scope="solve")
    assert job.status == "ready" and job.extract.scope == "solve" and job.extract.todo_sites == []
    assert [c["kind"] for c in job.concepts if c["role"] == "task"] == ["question"]


def test_text_job_matches_contract(fake_llm):
    import dataclasses
    import importlib.util
    pytest.importorskip("pydantic")
    spec = importlib.util.spec_from_file_location("ai_backend_t", ROOT.parent / "schemas" / "ai_backend.py")
    S = importlib.util.module_from_spec(spec)
    sys.modules["ai_backend_t"] = S
    spec.loader.exec_module(S)
    llm, _ = fake_llm
    for kw in ({"instructions": (VT / "prob_calc.md").read_text()},
               {"files": [("03_text_stats_instructions.txt", (VT / "03_text_stats_instructions.txt").read_bytes())]}):
        raw, name = ((VAL / "03_text_stats.py").read_bytes(), "03_text_stats.py") if "files" in kw else (None, None)
        for scope in ("solve", "full"):
            job = _run(llm, raw, name, scope=scope, **kw)
            assert job.status == "ready"
            S.JobResult.model_validate(dataclasses.asdict(job))
            for b in job.bundles.values():
                if b.status == "ok":
                    S.Bundle.model_validate({"lesson": b.lesson, "rubric": b.rubric, "hints": b.hints})
