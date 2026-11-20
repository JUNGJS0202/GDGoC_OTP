"""AI 출력이 schemas/ai_backend.py 규약과 맞는지 (가짜 LLM, LLM 서버 불필요).

AI 코드나 규약 한쪽만 바뀌면 여기서 깨진다. pydantic이 없으면 건너뛴다.
"""
import asyncio
import dataclasses
import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("pydantic")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
VAL = ROOT / "samples" / "valset"
EDGE = ROOT / "samples" / "edge"
VL = ROOT / "samples" / "valset_lang"

_spec = importlib.util.spec_from_file_location("ai_backend", ROOT.parent / "schemas" / "ai_backend.py")
S = importlib.util.module_from_spec(_spec)
sys.modules["ai_backend"] = S
_spec.loader.exec_module(S)


@pytest.fixture()
def llm_and_calls(monkeypatch):
    from otp_ai import config
    from otp_ai.llm import LLM
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    calls: list[dict] = []
    return LLM(log_hook=lambda rec: calls.append(rec) or len(calls)), calls


def _run(llm, path: Path, scope: str):
    from otp_ai.runner import run_job
    return asyncio.run(run_job(llm, path.read_bytes(), path.name, scope=scope))


@pytest.mark.parametrize("scope", ["full", "solve"])
@pytest.mark.parametrize("name", ["01_fc_layer.py", "03_text_stats.py", "04_kmeans.ipynb", "06_recursion.ipynb"])
def test_job_and_bundles_match_contract(llm_and_calls, name, scope):
    llm, calls = llm_and_calls
    job = _run(llm, VAL / name, scope)
    assert job.status == "ready"
    S.JobResult.model_validate(dataclasses.asdict(job))
    S.ExtractResult.model_validate(dataclasses.asdict(job.extract))
    for b in job.bundles.values():
        S.BundleState.model_validate(dataclasses.asdict(b))
        if b.status == "ok":
            S.Bundle.model_validate({"lesson": b.lesson, "rubric": b.rubric, "hints": b.hints})
    for rec in job.attempt_log:
        S.AttemptRecord.model_validate(rec)
    for rec in calls:
        S.LLMCallRecord.model_validate(rec)


@pytest.mark.parametrize("name", ["binary.py", "wrong_ext.rtf", "broken.ipynb"])
def test_failed_job_matches_contract(llm_and_calls, name):
    if not (EDGE / name).exists():
        import subprocess
        subprocess.run([sys.executable, str(ROOT / "samples" / "make_samples.py")], check=True)
    job = _run(llm_and_calls[0], EDGE / name, "full")
    assert job.status == "failed"
    S.JobResult.model_validate(dataclasses.asdict(job))


def test_grade_and_impl_check_match_contract(llm_and_calls):
    from otp_ai import grading as G
    llm, calls = llm_and_calls
    job = _run(llm, VAL / "01_fc_layer.py", "solve")
    task = next(c for c in job.concepts if c["role"] == "task")
    b = job.bundles[task["id"]]
    pts, absorbed, mis = asyncio.run(G.grade(llm, job.source, task, b.rubric, "explain", "모르겠어요", job_id=job.job_id))
    S.GradeOutput.model_validate({"points": pts, "absorbed": absorbed, "misconceptions": mis})
    assert [p["id"] for p in pts] == [p["id"] for p in b.rubric["points"]]
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "    return x @ self.W + self.b", job_id=job.job_id))
    S.ImplCheck.model_validate(chk)
    for rec in calls:
        S.LLMCallRecord.model_validate(rec)


def test_contract_rejects_drift():
    """규약이 실제로 검사하는지: 모르는 필드, 순서 어긋남, ok인데 레슨 없음."""
    from pydantic import ValidationError
    c = {"id": "c1", "order": 1, "name": "x", "summary": "", "kind": "done", "ranges": [[1, 2]]}
    S.Concept.model_validate(c)
    with pytest.raises(ValidationError):
        S.Concept.model_validate({**c, "title": "x"})                    # 정의되지 않은 필드
    with pytest.raises(ValidationError):
        S.ExtractResult.model_validate({"concepts": [{**c, "order": 2}], "scope": "full"})
    with pytest.raises(ValidationError):
        S.BundleState.model_validate({"concept_id": "c1", "status": "ok"})


@pytest.mark.parametrize("scope", ["full", "solve"])
@pytest.mark.parametrize("name", ["GradeBook.java", "matrix.c", "todo_list.js", "bank.go", "stack.rs"])
def test_other_lang_job_matches_contract(llm_and_calls, name, scope):
    """ai-0.4.0: 다른 코드 언어 (Source.kind="code", documents[].lang)."""
    pytest.importorskip("tree_sitter_java")
    llm, _ = llm_and_calls
    job = _run(llm, VL / name, scope)
    assert job.status == "ready" and job.source.kind == "code" and job.source.documents[0].lang != "python"
    S.JobResult.model_validate(dataclasses.asdict(job))


def test_impl_check_other_lang_matches_contract(llm_and_calls):
    pytest.importorskip("tree_sitter_java")
    from otp_ai import grading as G
    llm, _ = llm_and_calls
    job = _run(llm, VL / "GradeBook.java", "solve")
    task = next(c for c in job.concepts if c["role"] == "task")
    b = job.bundles[task["id"]]
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "public double average(String s) {\n  return 1.0\n}",
                                             job_id=job.job_id))
    S.ImplCheck.model_validate(chk)
    assert chk["syntax_ok"] is False and chk["imports"]["file_imports"][0].startswith("import java.util")


@pytest.mark.parametrize("name", ["stem_mix.md", "humanities_mix.txt"])
def test_genre_job_matches_contract(llm_and_calls, name):
    """ai-0.9.0: 글 문제 task에 genre (가짜 LLM은 genre를 내지 않으므로 규칙으로 채워짐)."""
    llm, _ = llm_and_calls
    job = _run(llm, ROOT / "samples" / "valset_genre" / name, "solve")
    d = dataclasses.asdict(job)
    S.JobResult.model_validate(d)
    tasks = [c for c in d["extract"]["concepts"] if c.get("role") == "task"]
    assert tasks and all(c.get("genre") for c in tasks)
    assert {c["genre"] for c in tasks} - {"question"}    # 규칙 힌트로 proof·design·reading 등이 잡힘


@pytest.mark.parametrize("name", ["guide.docx", "pitch.pptx", "survey.csv", "lab_data.xlsx", "hw.tex"])
def test_office_job_matches_contract(llm_and_calls, name):
    llm, _ = llm_and_calls
    job = _run(llm, ROOT / "samples" / "valset_office" / name, "solve")
    S.JobResult.model_validate(dataclasses.asdict(job))
    assert job.status in ("ready", "failed") and job.error_code in (None, "E_NO_CONCEPTS")


def test_submission_check_matches_contract(llm_and_calls):
    from otp_ai import check_submission
    from otp_ai.ingest.source import ingest
    llm, _ = llm_and_calls
    src = ingest((ROOT / "samples" / "valset_genre" / "humanities_mix.txt").read_bytes(), "humanities_mix.txt")
    c = {"id": "c1", "name": "영어 에세이", "summary": "s", "kind": "question", "role": "task", "ranges": [[16, 17]], "genre": "language"}
    rub = {"task": "t", "points": [{"id": "p1", "text": "연결어 두 개", "lines": [16, 17], "category": "requirement"}]}
    r = asyncio.run(check_submission(llm, src, c, rub, "I want to change my habit. However it is hard.", job_id="j"))
    S.SubmissionCheck.model_validate(r)
    assert any(x["id"] == "length_words" and x["ok"] is False for x in r["deterministic"]) and r["verdict"] != "looks_correct"
