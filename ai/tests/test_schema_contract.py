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


@pytest.mark.parametrize("folder,name", [("valset_proof", "proofs.md"), ("valset_language", "english.md")])
def test_genre_a_job_matches_contract(llm_and_calls, folder, name):
    """ai-0.10.0: 증명(strategy·goals 블록, setup·completeness·conclusion 범주)·외국어 프로파일의 번들이 규약에 맞음."""
    llm, _ = llm_and_calls
    job = _run(llm, ROOT / "samples" / folder / name, "solve")
    d = dataclasses.asdict(job)
    S.JobResult.model_validate(d)
    assert job.status == "ready"
    want = "proof" if folder == "valset_proof" else "language"
    tasks = [c for c in d["extract"]["concepts"] if c.get("role") == "task"]
    assert tasks and any(c["genre"] == want for c in tasks)   # 가짜 LLM은 규칙만 ("Write a paragraph"는 question으로 남음)
    for b in job.bundles.values():
        S.BundleState.model_validate(dataclasses.asdict(b))
        if b.status == "ok":
            S.Bundle.model_validate({"lesson": b.lesson, "rubric": b.rubric, "hints": b.hints})
    if want == "proof":
        b = next(b for b in job.bundles.values() if b.status == "ok")
        assert {"strategy", "goals"} <= {x["type"] for x in b.lesson["blocks"]}
        assert {p["category"] for p in b.rubric["points"]} == {"setup", "steps", "completeness", "conclusion"}


def test_proof_submission_check_matches_contract(llm_and_calls):
    """ai-0.10.0: 증명 답안 점검의 steps(문제 있는 단계)와 증명 모양 결정적 점검, 외국어 이슈 type."""
    from otp_ai import check_submission
    from otp_ai.ingest.source import ingest
    llm, _ = llm_and_calls
    src = ingest((ROOT / "samples" / "valset_proof" / "proofs.md").read_bytes(), "proofs.md")
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문제 1")
    c = {"id": "c1", "name": "합 공식", "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 1]], "genre": "proof"}
    rub = {"task": "t", "points": [{"id": "p1", "text": "기저 사례를 확인한다", "lines": [i, i + 1], "category": "completeness"}]}
    r = asyncio.run(check_submission(llm, src, c, rub, "k에서 성립하면 k+1에서도 성립한다.", job_id="j"))
    m = S.SubmissionCheck.model_validate(r)
    assert m.steps and m.verdict != "looks_correct" and m.issues[0].type == "logic"
    assert any(x.id.startswith("proof_") and x.ok is False for x in m.deterministic)   # 귀납 틀이 없음


def test_photo_job_matches_contract(llm_and_calls):
    """ai-0.11.0: 사진 한 장 job — 방향 판별(ocr_orient)·교차 확인 호출 기록과 받아쓰기 정보(ocr_rotations 등)가 규약에 맞음."""
    import io
    from PIL import Image
    from otp_ai.runner import run_job
    llm, calls = llm_and_calls
    buf = io.BytesIO()
    ex = Image.Exif()
    ex[274] = 6   # 휴대폰 사진의 EXIF 회전 태그
    Image.new("RGB", (400, 300), "white").save(buf, "JPEG", exif=ex)
    job = asyncio.run(run_job(llm, buf.getvalue(), "page.jpg", scope="full"))
    S.JobResult.model_validate(dataclasses.asdict(job))
    S.Source.model_validate(dataclasses.asdict(job.source))
    doc = job.source.meta["documents"][0]
    assert doc["ocr_rotations"] == [0] and doc["ocr_suspect"] == [] and doc["ocr_retried"] == 0
    purposes = [rec["purpose"] for rec in calls]
    assert "ocr_orient" in purposes and purposes.count("ocr") == 2   # 받아쓰기 + 교차 확인 띠
    for rec in calls:
        S.LLMCallRecord.model_validate(rec)


@pytest.mark.parametrize("folder,md,data,label", [
    ("valset_data", "tasks_penguins.md", "penguins.csv", "## 문항 1"),
    ("valset_lab", "guide_pendulum.md", "pendulum.csv", "## 보고서 과제"),
])
def test_data_lab_bundle_and_check_match_contract(llm_and_calls, folder, md, data, label):
    """ai-0.12.0: 데이터 분석·실험 보고서 — Concept.ops, Rubric.calc(우리 코드가 계산), 새 범주, data_numbers·lab_* 점검."""
    import json
    from otp_ai import check_submission
    from otp_ai.generate import generate_bundle
    from otp_ai.ingest.source import ingest_many
    llm, _ = llm_and_calls
    d = ROOT / "samples" / folder
    src = ingest_many([(md, (d / md).read_bytes(), False), (data, (d / data).read_bytes(), False)])
    spec = json.loads((ROOT / "eval" / "sets" / f"{folder}.json").read_text())
    lab = next(x for a in spec["assignments"] if a["md"] == md for x in a["labels"] if x["find"] == label)
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == label)
    c = {"id": "c1", "order": 1, "name": lab["name"], "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 1]],
         "genre": lab["genre"], "ops": lab["ops"], "needs": [], "used_by": []}
    S.Concept.model_validate(c)
    b, _, _ = asyncio.run(generate_bundle(llm, src, c, [c], "explain", None, [], "j"))
    m = S.Bundle.model_validate({"lesson": b["lesson"], "rubric": b["rubric"], "hints": b["hints"]})
    assert m.rubric.calc and m.rubric.calc[0].values and not m.rubric.calc[0].error
    answers = json.loads((d / "answers.json").read_text())[lab["answers"]]
    wrong = next(v["text"] for k, v in answers.items() if k in ("numbers", "wrong_value", "sigfig"))
    r = S.SubmissionCheck.model_validate(asyncio.run(check_submission(llm, src, c, b["rubric"], wrong, job_id="j")))
    assert any(x.ok is False for x in r.deterministic) and r.verdict != "looks_correct"


@pytest.mark.parametrize("genre", ["reading", "case"])
def test_reading_case_bundle_and_check_match_contract(llm_and_calls, genre):
    """ai-0.13.0: 읽기(claim·evidence·accuracy·evaluation, grounding_*)·사례 분석(issue·rule·application·conclusion, case_facts)."""
    from otp_ai import check_submission
    from otp_ai.generate import generate_bundle
    from otp_ai.ingest.source import ingest_many
    sys.path.insert(0, str(ROOT / "tests"))
    from test_genre_c import ARTICLE, CASE
    llm, _ = llm_and_calls
    src = ingest_many([("a.md", (ARTICLE if genre == "reading" else CASE).encode(), False)])
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문항 1")
    c = {"id": "c1", "order": 1, "name": "문항", "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 1]],
         "genre": genre, "needs": [], "used_by": []}
    b, _, _ = asyncio.run(generate_bundle(llm, src, c, [c], "explain", None, [], "j"))
    S.Bundle.model_validate({"lesson": b["lesson"], "rubric": b["rubric"], "hints": b["hints"]})
    r = S.SubmissionCheck.model_validate(asyncio.run(check_submission(llm, src, c, b["rubric"], "참여 기업의 95%가 제도를 유지했다.", job_id="j")))
    assert any(x.id.startswith(("grounding_", "case_facts")) for x in r.deterministic)


@pytest.mark.parametrize("genre", ["design", "proposal"])
def test_design_proposal_bundle_and_check_match_contract(llm_and_calls, genre):
    """ai-0.14.0: 설계(requirement·structure·constraint·rationale, ddl_*·logic_expr)·기획서(coverage·evidence·feasibility·clarity, outline_items)."""
    from otp_ai import check_submission
    from otp_ai.generate import generate_bundle
    from otp_ai.ingest.source import ingest_many
    sys.path.insert(0, str(ROOT / "tests"))
    from test_genre_d import DDL_OK
    llm, _ = llm_and_calls
    task = ("# DB 과제\n\n## 문항 1\n도서관 대출 스키마를 설계하시오.\n" if genre == "design"
            else "# 발표\n\n## 문항 1\n슬라이드 개요를 쓰시오. 포함할 항목: 문제 제기, 정책 제안, 결론.\n")
    src = ingest_many([("a.md", task.encode(), False)])
    i = next(k for k, ln in enumerate(src.lines, 1) if ln == "## 문항 1")
    c = {"id": "c1", "order": 1, "name": "문항", "summary": "s", "kind": "question", "role": "task", "ranges": [[i, i + 1]],
         "genre": genre, "needs": [], "used_by": []}
    b, _, _ = asyncio.run(generate_bundle(llm, src, c, [c], "explain", None, [], "j"))
    S.Bundle.model_validate({"lesson": b["lesson"], "rubric": b["rubric"], "hints": b["hints"]})
    ans = DDL_OK.replace("book(isbn))", "books(isbn))") if genre == "design" else "슬라이드 1. 문제 제기\n내용\n슬라이드 2. 결론\n내용"
    r = S.SubmissionCheck.model_validate(asyncio.run(check_submission(llm, src, c, b["rubric"], ans, job_id="j")))
    want = "ddl_fk" if genre == "design" else "outline_items"
    assert any(x.id == want and x.ok is False for x in r.deterministic)


def test_folder_job_matches_contract(llm_and_calls):
    """ai-1.3.0·1.4.0: 압축 파일 하나로 낸 폴더 과제 → Document.path, meta.skipped·instructions_doc, 번들 context, 폴더 제출 점검."""
    import io
    import zipfile
    from otp_ai import grading as G
    from otp_ai.runner import run_job
    llm, calls = llm_and_calls
    files = {"hw/README.md": "# HW\n\nImplement total() in src/calc.py using helpers.add.\n제출: calc.py\n",
             "hw/src/calc.py": "from helpers import add\n\n\ndef total(xs):\n    # TODO: add로 합 구하기\n    pass\n",
             "hw/src/helpers.py": "def add(a, b):\n    return a + b\n",
             **{f"hw/src/m{i}.py": f"def f{i}(x):\n    return x + {i}\n" for i in range(5)},
             "hw/.env": "KEY=1\n", "hw/.git/HEAD": "ref\n"}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    job = asyncio.run(run_job(llm, buf.getvalue(), "hw.zip", scope="solve"))
    assert job.status == "ready", (job.error_code, job.error_message)
    d = dataclasses.asdict(job)
    S.JobResult.model_validate(d)
    assert job.source.documents[0].path == "hw/README.md" and {s["reason"] for s in job.source.meta["skipped"]} == {"hidden", "skipped_dir"}
    assert any(b.context for b in job.bundles.values())
    for b in job.bundles.values():
        S.BundleState.model_validate(dataclasses.asdict(b))
    task = next(c for c in job.concepts if c["role"] == "task")
    b = job.bundles[task["id"]]
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "", job_id=job.job_id,
                                             files=[("src/calc.py", "def total(xs):\n    return add2(xs)\n"), ("src/extra.py", "def add2(xs):\n    return sum(xs)\n")]))
    S.ImplCheck.model_validate(chk)
    assert [f["status"] for f in chk["files"]] == ["todo", "new"] and chk["imports"]["undefined"] == []
    for rec in calls:
        S.LLMCallRecord.model_validate(rec)
