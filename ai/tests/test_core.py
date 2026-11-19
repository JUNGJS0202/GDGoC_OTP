"""LLM 없이 도는 테스트: 입력 처리, JSON 복구, 검증, 가짜 LLM으로 전체 흐름(run_job → 채점·힌트·구현 점검)."""
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.jsonfix import JSONExtractError, extract_json  # noqa: E402
from otp_ai.validate import normalize_concepts, normalize_grade, parse_range, parse_ranges, validate_bundle  # noqa: E402
from otp_ai.ingest.source import IngestError, ingest  # noqa: E402

EDGE = ROOT / "samples" / "edge"
VAL = ROOT / "samples" / "valset"


@pytest.fixture(scope="session", autouse=True)
def _samples():
    if not (EDGE / "long_file.py").exists():
        import subprocess
        subprocess.run([sys.executable, str(ROOT / "samples" / "make_samples.py")], check=True)


# ------------------------------------------------------------------ ingest

@pytest.mark.parametrize("name,code", [
    ("empty.py", "E_EMPTY"), ("whitespace.py", "E_EMPTY"), ("binary.py", "E_BINARY"), ("image.ipynb", "E_BINARY"),
    ("broken.ipynb", "E_IPYNB_INVALID"), ("not_notebook.ipynb", "E_IPYNB_INVALID"), ("empty_cells.ipynb", "E_EMPTY"),
    ("wrong_ext.txt", "E_UNSUPPORTED_TYPE"), ("too_large.py", "E_TOO_LARGE"),
])
def test_ingest_failures(name, code):
    with pytest.raises(IngestError) as e:
        ingest((EDGE / name).read_bytes(), name)
    assert e.value.code == code


@pytest.mark.parametrize("name", ["cp949.py", "crlf_tabs.py", "syntax_error.py", "injection.py", "only_comments.py",
                                  "long_line.py", "nbformat3.ipynb", "big_outputs.ipynb", "long_file.py"])
def test_ingest_edge_ok(name):
    src = ingest((EDGE / name).read_bytes(), name)
    assert src.n_lines > 0 and src.chunks
    for c in src.chunks:
        assert 1 <= c.start <= c.end <= src.n_lines
    assert all("\t" not in ln and "\r" not in ln for ln in src.lines)


def test_ingest_details():
    src = ingest((EDGE / "cp949.py").read_bytes(), "cp949.py")
    assert "한글" in src.lines[0]
    src = ingest((EDGE / "syntax_error.py").read_bytes(), "syntax_error.py")
    assert src.meta["syntax_error"] and {c.name for c in src.chunks} >= {"sigmoid", "sigmoid_grad", "Model"}
    src = ingest((EDGE / "long_line.py").read_bytes(), "long_line.py")
    assert not src.meta.get("syntax_error") and len(src.lines[0]) < 2100
    src = ingest((EDGE / "big_outputs.ipynb").read_bytes(), "big_outputs.ipynb")
    assert src.n_lines < 20 and src.cells  # 출력(이미지)은 버림
    src = ingest((VAL / "04_kmeans.ipynb").read_bytes(), None, pasted=True)  # 붙여넣은 ipynb JSON
    assert src.kind == "ipynb" and src.lines[0].startswith("# %% [cell 1: markdown]")


def test_paste_and_numbering():
    src = ingest(b"x = 1\ny = 2\n", None, pasted=True)
    assert src.filename == "pasted.py" and src.numbered().splitlines()[1] == "L0002| y = 2"


def test_all_valset_ingest():
    for p in VAL.iterdir():
        if p.suffix in (".py", ".ipynb"):
            assert ingest(p.read_bytes(), p.name).chunks


# ------------------------------------------------------------------ jsonfix

@pytest.mark.parametrize("text", [
    '{"a": 1}',
    'Here you go:\n```json\n{"a": 1}\n```\nbye',
    '<think>hmm {"x": 2}</think>{"a": 1}',
    'reasoning...</think>\n{"a": 1}',
    '{"a": 1,}',
    '{"a": 1, "b": [1, 2,],}',
    '{"a": 1, "m": "\\frac{1}{2} \\alpha"}',
    '{"a": 1, "blocks": [{"type": "explain", "text": "abc',  # 잘림
])
def test_extract_json_variants(text):
    obj, _ = extract_json(text)
    assert obj["a"] == 1


def test_extract_json_latex_kept():
    obj, _ = extract_json('{"a": 1, "m": "\\frac{a}{b} + \\nabla f + \\theta"}')
    assert obj["m"] == "\\frac{a}{b} + \\nabla f + \\theta"


@pytest.mark.parametrize("text", ["", "   ", "no json here", "[1, 2, 3]"])
def test_extract_json_fail(text):
    with pytest.raises(JSONExtractError):
        extract_json(text)


# ------------------------------------------------------------------ validate

def test_parse_range_forms():
    assert parse_range([30, 12]) == (12, 30)
    assert parse_range("L12-L30") == (12, 30)
    assert parse_range("12~30") == (12, 30)
    assert parse_range(7) == (7, 7)
    assert parse_range({"start": 3, "end": 5}) == (3, 5)
    assert parse_range(["L3", "L5"]) == (3, 5)
    assert parse_range(None) is None and parse_range("abc") is None and parse_range(True) is None
    assert parse_ranges([[1, 2], [5, 9]]) == [(1, 2), (5, 9)]
    assert parse_ranges("L1-L2, L5-L9") == [(1, 2), (5, 9)]


def test_normalize_concepts_absorb():
    obj = {"title": "t", "concepts": [
        {"name": "A", "summary": "s", "kind": "TODO 구현", "ranges": [[5, 10]]},
        {"name": "a", "ranges": [[8, 12]]},                    # 이름 중복 → 병합
        {"name": "B", "ranges": "L200-L300"},                  # 원문 밖 → 버림
        {"name": "C", "lines": [40, 60]},                      # 끝이 밖 → 자름
        {"name": "", "ranges": [[1, 2]]},                      # 이름 없음 → 버림
        "garbage",
    ]}
    cs, title, notes = normalize_concepts(obj, 50, 30)
    assert [c["name"] for c in cs] == ["A", "C"]
    assert cs[0]["kind"] == "todo" and cs[0]["ranges"] == [(5, 12)]
    assert cs[1]["ranges"] == [(40, 50)]
    assert normalize_concepts("nope", 10, 5)[0] == []
    assert normalize_concepts([{"name": "X", "ranges": [1, 3]}], 10, 5)[0][0]["name"] == "X"  # 최상위 리스트


CONCEPT = {"id": "c1", "name": "f", "summary": "s", "kind": "todo", "ranges": [[10, 20]]}


def _bundle(points=None, blocks=None):
    return {"lesson": {"title": "t", "blocks": blocks if blocks is not None else [
        {"type": "explain", "text": "설명"}, {"type": "code_ref", "lines": [10, 15], "note": "n"},
        {"type": "weird", "text": "모르는 블록"}, {"type": "pitfall", "text": ""}, {"type": "math", "latex": "$x^2$"}]},
        "rubric": {"task": "설명해 보세요", "points": points if points is not None else [
            {"text": "p1", "lines": [10, 12]}, {"text": "p2", "lines": "L14-L15"}, {"text": "p3", "lines": [18, 25]}],
            "misconceptions": "오해"}, "hints": ["h1", "h2"]}


def test_validate_bundle_ok_and_absorb():
    v = validate_bundle(_bundle(), CONCEPT, 22, "normal")
    assert v.ok, v.reasons
    types = [b["type"] for b in v.bundle["lesson"]["blocks"]]
    assert types == ["explain", "code_ref", "explain", "math"]       # weird→explain, 빈 pitfall 생략
    assert v.bundle["lesson"]["blocks"][3]["latex"] == "x^2"
    assert v.bundle["rubric"]["points"][2]["lines"] == [18, 22]       # 자름
    assert [p["id"] for p in v.bundle["rubric"]["points"]] == ["p1", "p2", "p3"]
    assert v.bundle["rubric"]["misconceptions"] == ["오해"]


def test_validate_bundle_rejects():
    assert not validate_bundle("x", CONCEPT, 22, "normal").ok
    v = validate_bundle(_bundle(blocks=[{"type": "code_ref", "lines": [10, 12]}]), CONCEPT, 22, "normal")
    assert not v.ok and "lesson" in v.failed_parts                   # explain 없음
    v = validate_bundle(_bundle(points=[{"text": "a", "lines": [1, 2]}, {"text": "b", "lines": [10, 11]},
                                        {"text": "c", "lines": [12, 13]}]), CONCEPT, 22, "normal")
    assert not v.ok and v.failed_parts == {"rubric"}                  # 레슨/개념 범위와 안 겹침
    v = validate_bundle(_bundle(points=[{"text": "a", "lines": [10, 11]}]), CONCEPT, 22, "normal")
    assert not v.ok                                                   # 포인트 1개
    v = validate_bundle(_bundle(), CONCEPT, 22, "strict")
    assert not v.ok                                                   # strict: 범위 밖은 자르지 않고 반려
    v = validate_bundle(_bundle(points=[{"text": "a", "lines": [1, 2]}, {"text": "b", "lines": [10, 11]},
                                        {"text": "c", "lines": [12, 13]}]), CONCEPT, 22, "lenient")
    assert v.ok and len(v.bundle["rubric"]["points"]) == 2            # lenient: 범위 밖 포인트만 버림


def test_validate_bundle_duplicate_and_lang():
    first = validate_bundle(_bundle(), CONCEPT, 22, "normal").bundle
    v = validate_bundle(_bundle(), {**CONCEPT, "id": "c2"}, 22, "normal", ok_bundles=[first])
    assert not v.ok and any("거의 같습니다" in r for r in v.reasons)
    b = _bundle()
    b["rubric"]["points"][0]["text"] = "연속出现함을 의미"
    v = validate_bundle(b, CONCEPT, 22, "normal")
    assert not v.ok and any("한자" in r for r in v.reasons)
    assert validate_bundle(b, CONCEPT, 22, "normal", source_chars={"出", "现"}).ok


def test_normalize_grade():
    rubric = {"points": [{"id": "p1", "text": "a", "lines": [1, 1]}, {"id": "p2", "text": "b", "lines": [1, 1]},
                         {"id": "p3", "text": "c", "lines": [1, 1]}]}
    pts, notes, _ = normalize_grade({"points": [{"id": "p1", "result": "충족"}, {"id": "2", "result": "PARTIAL"},
                                                {"id": "p3", "result": "missing", "reason": "x"}]}, rubric)
    assert [p["result"] for p in pts] == ["met", "partial", "missing"]
    pts, notes, _ = normalize_grade({"points": [{"id": "p1", "result": "met"}, {"id": "p2", "result": "met"}]}, rubric)
    assert pts[2]["result"] == "missing" and "default_missing:p3" in notes
    assert normalize_grade({"points": [{"id": "p1", "result": "met"}]}, rubric)[0] is None   # 절반 넘게 빠짐
    assert normalize_grade("x", rubric)[0] is None


# ------------------------------------------------------------------ 가짜 LLM 파이프라인 (run_job + 학습 화면 함수)

@pytest.fixture()
def fake_llm(monkeypatch):
    from otp_ai import config
    from otp_ai.llm import LLM
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    calls: list[dict] = []
    return LLM(log_hook=lambda rec: calls.append(rec) or len(calls)), calls


def _run(llm, name, folder=None, **kw):
    import asyncio
    from otp_ai.runner import run_job
    path = (folder or VAL) / name
    return asyncio.run(run_job(llm, path.read_bytes(), name, **kw))


def test_run_job_flow_fake(fake_llm):
    import asyncio
    from otp_ai import grading as G
    llm, calls = fake_llm
    stages, seen = [], []

    async def on_stage(job):
        stages.append(job.status)

    async def on_bundle(job, b):
        seen.append((b.concept_id, b.status))
    from otp_ai.runner import run_job
    job = asyncio.run(run_job(llm, (VAL / "01_fc_layer.py").read_bytes(), "01_fc_layer.py", goal="exam",
                         on_stage=on_stage, on_bundle=on_bundle))
    assert job.status == "ready" and len(job.concepts) >= 3
    assert stages == ["validating", "parsing", "chunking", "extracting", "generating", "ready"]
    assert all(b.status == "ok" for b in job.bundles.values())
    c1, c2 = job.concepts[0], job.concepts[1]
    assert job.bundles[c2["id"]].attempts == 2                       # 가짜 LLM은 c2 첫 시도를 일부러 반려
    assert (c2["id"], "regenerating") in seen
    assert calls and all(r["job_id"] == job.job_id for r in calls)   # 모든 호출이 log_hook으로 기록됨
    b = job.bundles[c1["id"]]
    assert b.lesson["blocks"] and b.rubric["points"]
    # 1차 채점 → 추가 질문 → 2차 채점
    pts, _, _ = asyncio.run(G.grade(llm, job.source, c1, b.rubric, "exam", "모르겠어요", job_id=job.job_id))
    s1 = G.compute_score(pts, 0)
    fp = G.pick_followup_point(pts)
    assert s1 < 50 and fp
    q = asyncio.run(G.make_followup(llm, c1, b.rubric, fp, "모르겠어요", job_id=job.job_id))
    pts2, _, _ = asyncio.run(G.grade(llm, job.source, c1, b.rubric, "exam", "모르겠어요", job_id=job.job_id,
                                     followup={"question": q}, answer="입력과 출력, 핵심 계산 과정, 경계 조건"))
    assert G.compute_score(G.merge_rounds(pts, pts2), 0) >= s1
    assert G.next_hint(c1, {"hints": b.hints, "rubric": b.rubric}, 0)
    assert asyncio.run(G.ask(llm, job.source, c1, b.lesson, "왜요?", job_id=job.job_id))


@pytest.mark.parametrize("name,code", [("binary.py", "E_BINARY"), ("wrong_ext.txt", "E_UNSUPPORTED_TYPE"),
                                       ("broken.ipynb", "E_IPYNB_INVALID")])
def test_run_job_failures_fake(fake_llm, name, code):
    job = _run(fake_llm[0], name, EDGE)
    assert job.status == "failed" and job.error_code == code


def test_run_job_edge_inputs_fake(fake_llm):
    for name in ["syntax_error.py", "long_file.py", "nbformat3.ipynb", "only_comments.py", "injection.py"]:
        job = _run(fake_llm[0], name, EDGE)
        assert job.status == "ready", (name, job.error_code, job.error_message)


def test_run_job_resume_skips_done_bundles(fake_llm):
    """재시작 복구: 개념 목록과 이미 끝난 번들을 넘기면 남은 것만 만든다."""
    import asyncio
    from otp_ai.runner import run_job
    llm, calls = fake_llm
    first = _run(llm, "03_text_stats.py")
    done = {first.concepts[0]["id"]: first.bundles[first.concepts[0]["id"]]}
    n = len(calls)
    again = asyncio.run(run_job(llm, b"", None, source=first.source, concepts=first.concepts, done=done))
    assert again.status == "ready"
    assert not any(r["concept_id"] == first.concepts[0]["id"] for r in calls[n:])
    assert not any(r["purpose"].startswith("extract") for r in calls[n:])


def test_extract_json_inner_quotes():
    t = '{"lesson": {"blocks": [{"type": "explain", "text": "이 "통과/차단" 정보가 "열쇠"예요."}]}, "rubric": {"task": "t"}}'
    obj, fixes = extract_json(t)
    assert obj["lesson"]["blocks"][0]["text"] == '이 "통과/차단" 정보가 "열쇠"예요.' and "inner_quotes" in fixes
    assert "rubric" in obj  # 안쪽 블록이 아니라 바깥 객체를 돌려줌


def test_rubric_may_cite_preceding_markdown_cell():
    from otp_ai.generate import context_ranges
    src = ingest((VAL / "04_kmeans.ipynb").read_bytes(), "04_kmeans.ipynb")
    fn = next(c for c in src.chunks if c.name == "init_centroids")
    concept = {"id": "c1", "name": "init", "summary": "", "kind": "todo", "ranges": [[fn.start, fn.end]]}
    md = context_ranges(src, concept)
    assert md and md[0][1] < fn.start
    b = _bundle(points=[{"text": "중복 없이 고름", "lines": list(md[0])}, {"text": "b", "lines": [fn.start, fn.end]},
                        {"text": "c", "lines": [fn.start, fn.end]}],
                blocks=[{"type": "explain", "text": "x"}, {"type": "code_ref", "lines": [fn.start, fn.end]}])
    assert not validate_bundle(b, concept, src.n_lines, "normal").ok
    assert validate_bundle(b, concept, src.n_lines, "normal", extra_allowed=md).ok


def test_language_repair_fake():
    import asyncio
    from otp_ai import config
    from otp_ai.generate import repair_language
    from otp_ai.llm import LLM
    config.settings.llm_provider = "fake"
    try:
        b = validate_bundle(_bundle(), CONCEPT, 22, "lenient").bundle
        b["rubric"]["points"][0]["text"] = "값이 凭空 생긴다"
        b["hints"] = ["힌트 凭空"]
        out = asyncio.run(repair_language(LLM(None), b, set(), job_id="j", concept_id="c1", attempt=1))
        assert out["rubric"]["points"][0]["text"] == "값이 갑자기 생긴다" and out["hints"] == ["힌트 갑자기"]
        assert validate_bundle(out, CONCEPT, 22, "normal").ok
    finally:
        config.settings.llm_provider = os.environ.get("OTP_LLM_PROVIDER", "openai")


# ------------------------------------------------------------------ 과제 해결 모드 (scope=solve)

def test_find_todos_valset():
    from otp_ai.ingest.todos import find_todos
    want = {"01_fc_layer.py": 7, "03_text_stats.py": 4, "04_kmeans.ipynb": 5, "07_linear_regression.py": 5,
            "02_linked_list.py": 0, "05_bank_oop.py": 0, "06_recursion.ipynb": 0, "08_tiny.py": 0}
    for name, n in want.items():
        assert len(find_todos(ingest((VAL / name).read_bytes(), name))) == n, name
    src = ingest(b"def f(x):\n    # *****START OF YOUR CODE*****\n    pass\n    # *****END OF YOUR CODE*****\n\nprint(1)\n", "a.py")
    sites = find_todos(src)
    assert len(sites) == 1 and sites[0].kind == "region" and sites[0].where == "f"
    md = ingest(json.dumps({"cells": [{"cell_type": "markdown", "source": "TODO: 아래를 구현하세요"},
                                      {"cell_type": "code", "source": "x = 1"}]}).encode(), "n.ipynb")
    assert find_todos(md) == []   # 마크다운 안내문 속 TODO는 세지 않음


def test_finalize_solve_coverage_and_order():
    from otp_ai.generate import finalize_solve
    from otp_ai.ingest.todos import find_todos
    src = ingest((VAL / "01_fc_layer.py").read_bytes(), "01_fc_layer.py")
    sites = [t.as_dict() for t in find_todos(src)]
    cs = [{"name": "FCLayer.forward", "summary": "", "kind": "todo", "role": "task", "ranges": [(22, 26)], "needs": ["TwoLayerNet 구조"]},
          {"name": "TwoLayerNet 구조", "summary": "", "kind": "done", "role": "prereq", "ranges": [(58, 76)], "needs": []},
          {"name": "make_data", "summary": "", "kind": "done", "role": "prereq", "ranges": [(84, 89)], "needs": []}]
    out, added = finalize_solve(cs, sites, src, 30)
    tasks = [c for c in out if c["role"] == "task"]
    assert added == 6 and len(tasks) == 7                         # 놓친 TODO 6곳을 규칙으로 보충
    assert [c["name"] for c in out][:2] == ["TwoLayerNet 구조", "FCLayer.forward"]   # 선행 개념이 바로 앞
    assert "make_data" not in [c["name"] for c in out]            # 아무도 안 쓰는 선행 개념은 버림
    assert out[1]["needs"] == [out[0]["id"]] and out[0]["used_by"] == [out[1]["id"]]
    rule = next(c for c in out if c.get("origin") == "rule" and "softmax" in c["name"])
    assert rule["ranges"][0][0] == 48                             # 감싸는 함수 전체가 범위


def test_validate_task_bundle():
    from otp_ai.fake import _task_bundle
    c = {**CONCEPT, "role": "task"}
    v = validate_bundle(_task_bundle(c), c, 22, "normal", mode="task")
    assert v.ok, v.reasons
    assert [b["type"] for b in v.bundle["lesson"]["blocks"]][:5] == ["requirement", "io", "tools", "approach", "pitfall"]
    assert {p["category"] for p in v.bundle["rubric"]["points"]} == {"requirement", "io", "steps", "caution"}
    b = _task_bundle(c)
    b["lesson"]["blocks"] = [x for x in b["lesson"]["blocks"] if x["type"] != "io"]
    b["rubric"]["points"] = b["rubric"]["points"][:3]
    v = validate_bundle(b, c, 22, "normal", mode="task")
    assert not v.ok and any("io" in r for r in v.reasons) and any("주의점" in r for r in v.reasons)
    b = _task_bundle(c)
    b["hints"][2] = "다음처럼 쓰면 돼요\n```python\nout = np.maximum(0, x)\nself.mask = x > 0\nreturn out\n```"
    v = validate_bundle(b, c, 22, "normal", mode="task")
    assert not v.ok and any("코드 블록" in r for r in v.reasons)   # 정답 유출 반려
    b = _task_bundle(c)
    for p in b["rubric"]["points"]:
        p.pop("category")
    v = validate_bundle(b, c, 22, "normal", mode="task")
    assert v.ok and "category_by_order" in v.absorbed


def test_syntax_check():
    from otp_ai.grading import syntax_check
    assert syntax_check("def f(x):\n    return x")[0]
    assert syntax_check("    s = x.max(axis=1)\n    return s")[0]          # 함수 본문만 붙여 넣은 경우
    ok, note = syntax_check("def f(x)\n    return x")
    assert not ok and "1번째 줄" in note


def test_import_check():
    """구현 점검의 import·이름 검사: 원문 파일의 import는 이미 있는 것으로 보고, 어디에도 없는 이름만 낸다."""
    from otp_ai.grading import import_check
    src = ingest((VAL / "03_text_stats.py").read_bytes(), "03_text_stats.py")
    ok = import_check(src, "def word_freq(words):\n    return dict(Counter(words))\n")
    assert ok["checked"] and ok["undefined"] == [] and ok["used_imports"] == ["from collections import Counter"]
    body = import_check(src, "    c = Counter()\n    for w in words:\n        c[w] += 1\n    return dict(c)\n")   # 본문만
    assert body["checked"] and body["undefined"] == []
    bad = import_check(src, "def word_freq(words):\n    return dict(defaultdict(int, Counter(words)))\n")
    assert bad["undefined"] == ["defaultdict"]
    own = import_check(src, "from collections import defaultdict\ndef f(w):\n    d = defaultdict(int)\n    return d\n")
    assert own["undefined"] == [] and own["used_imports"] == []
    assert not import_check(src, "def f(:\n")["checked"]


def test_run_job_solve_flow_fake(fake_llm):
    import asyncio
    from otp_ai import grading as G
    llm, _ = fake_llm
    job = _run(llm, "01_fc_layer.py", scope="solve")
    assert job.status == "ready" and job.extract.scope == "solve" and len(job.extract.todo_sites) == 7
    roles = [c["role"] for c in job.concepts]
    assert roles.count("task") >= 5 and all(b.status == "ok" for b in job.bundles.values())
    task = next(c for c in job.concepts if c["role"] == "task")
    b = job.bundles[task["id"]]
    assert b.lesson["blocks"][0]["type"] == "requirement"
    assert G.next_hint(task, {"hints": b.hints, "rubric": b.rubric}, 0).startswith("[방향]")
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "def forward(self, x)\n    pass", job_id=job.job_id))
    assert chk["syntax_ok"] is False and chk["verdict"] == "needs_work" and len(chk["items"]) == 4
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "    self.x = x\n    return x @ self.W + self.b",
                                             job_id=job.job_id))
    assert chk["syntax_ok"] and chk["verdict"] == "looks_correct"
    # TODO 없는 파일은 자동으로 전체 범위
    job2 = _run(llm, "02_linked_list.py", scope="solve")
    assert job2.status == "ready" and job2.extract.scope == "full" and job2.extract.note


def test_is_code_only():
    import json as _j
    from otp_ai.grading import is_code_only
    gold = _j.loads((ROOT / "eval" / "sets" / "grading_gold_solve.json").read_text())["items"]
    for it in gold:
        assert is_code_only(it["text"]) == (it["kind"] == "code_dump"), it["kind"]
    old = _j.loads((ROOT / "eval" / "sets" / "grading_gold.json").read_text())["items"]
    assert [it["kind"] for it in old if is_code_only(it["text"])] == ["code_copy"]


def test_finalize_solve_splits_merged_functions():
    from otp_ai.generate import finalize_solve
    from otp_ai.ingest.todos import find_todos
    src = ingest((VAL / "01_fc_layer.py").read_bytes(), "01_fc_layer.py")
    sites = [t.as_dict() for t in find_todos(src)]
    cs = [{"name": "FCLayer forward/backward", "summary": "s", "kind": "todo", "role": "task", "ranges": [(22, 32)], "needs": []},
          {"name": "ReLU forward/backward", "summary": "s", "kind": "todo", "role": "task", "ranges": [(39, 45)], "needs": []},
          {"name": "softmax", "summary": "s", "kind": "todo", "role": "task", "ranges": [(48, 55)], "needs": []},
          {"name": "sgd", "summary": "s", "kind": "todo", "role": "task", "ranges": [(79, 81)], "needs": []},
          {"name": "train", "summary": "s", "kind": "todo", "role": "task", "ranges": [(92, 105)], "needs": []}]
    out, added = finalize_solve(cs, sites, src, 30)
    names = [c["name"] for c in out]
    assert added == 0 and len(out) == 7
    assert names[:4] == ["FCLayer.forward 구현", "FCLayer.backward 구현", "ReLU.forward 구현", "ReLU.backward 구현"]
    assert out[1]["ranges"] == [(28, 32)] and out[1]["origin"] == "split"
    assert names[4] == "softmax"   # 함수 하나짜리는 그대로


# ------------------------------------------------------------------ 프론트 경계: order, 피드백 문장

def test_concepts_have_order(fake_llm):
    for scope in ("full", "solve"):
        job = _run(fake_llm[0], "01_fc_layer.py", scope=scope)
        assert [c["order"] for c in job.concepts] == list(range(1, len(job.concepts) + 1)), scope


def test_make_feedback():
    from otp_ai.grading import make_feedback
    rubric = {"points": [{"id": "p1", "category": "requirement", "text": "요구사항을 파악한다."},
                         {"id": "p2", "category": "io", "text": "입출력"},
                         {"id": "p3", "category": "caution", "text": "주의점"}]}
    pts = lambda *rs: [{"id": f"p{i}", "result": r, "reason": ""} for i, r in enumerate(rs, 1)]
    assert make_feedback(pts("met", "met", "met"), rubric, True) == "완벽해! 3개 포인트를 전부 설명했어."
    assert make_feedback(pts("met", "partial", "missing"), rubric, True) == "잘 설명했어! 다만 '주의점' 부분이 빠졌어."
    assert make_feedback(pts("met", "partial", "met"), rubric, False) == "2개는 잘 짚었어. 그런데 '입출력' 부분이 조금 부족했어."
    assert "레슨을 다시" in make_feedback(pts("missing", "missing", "missing"), rubric, False)
    assert "말로도" in make_feedback(pts("partial", "partial", "partial"), rubric, False, ["code_only_cap"])
    long = {"points": [{"id": "p1", "text": "a"},
                       {"id": "p2", "text": "단어별 등장 횟수를 담은 딕셔너리를 반환해야 한다는 요구사항을 파악한다."}]}
    fb = make_feedback(pts("met", "missing"), long, False)
    assert "…' 부분이 빠졌어" in fb and len(fb) < 80               # 범주 없는 포인트는 문장 앞부분


# ------------------------------------------------------------------ 목업 2026-11-19 검증에서 추가된 테스트 (CAS 형식 TODO, 질문하기, solve 후처리)
def test_find_todos_banner_markers_and_docstring_stub():
    """CAS4401 형식: `#### Your implementation here ####`, `#### Complete the code ####`(함수 끝 주석), docstring뿐인 함수."""
    from otp_ai.ingest.todos import find_todos
    code = (
        "def train(model):\n"
        "    \"\"\"Trains the model.\"\"\"\n"
        "    loss = None  ######### Your implementation here. Compute loss #########\n"
        "    return loss\n"
        "\n"
        "def fit(model):\n"
        "    \"\"\"Fits.\"\"\"\n"
        "    x = 1\n"
        "\n"
        "    ################# Complete the code #################\n"
        "\n"
        "def evaluate(model):\n"
        "    \"\"\"Evaluates.\"\"\"\n"
        "\n"
        "print(1)\n"
    )
    sites = find_todos(ingest(code.encode(), "a.py"))
    assert [(s.where, s.kind) for s in sites] == [("train", "marker"), ("fit", "marker"), ("evaluate", "stub")]
    assert sites[1].end == 10   # 함수 뒤 주석 줄까지 범위에 포함




def test_lesson_plaintext_solve_blocks():
    """과제 해결 모드 레슨(io/tools/approach는 text 필드가 없음)으로 질문하기가 KeyError 없이 동작."""
    from otp_ai.grading import lesson_plaintext
    lesson = {"blocks": [
        {"type": "requirement", "text": "횟수를 센다"},
        {"type": "io", "inputs": [{"name": "words", "type": "list[str]", "shape": "(N,)", "desc": "단어"}],
         "outputs": [{"name": "반환값", "type": "dict"}], "note": "빈 입력이면 빈 dict"},
        {"type": "tools", "items": [{"name": "Counter", "why": "세기"}]},
        {"type": "approach", "steps": ["순회", "증가"]},
        {"type": "code_ref", "lines": [16, 18], "note": None},
        {"type": "math", "latex": "x^2"},
        {"type": "link", "text": "c2에서 쓰임"},
    ]}
    t = lesson_plaintext(lesson)
    for s in ("횟수를 센다", "words list[str] (N,) — 단어", "빈 입력이면", "Counter: 세기", "순회 → 증가", "L16-L18", "x^2", "c2에서"):
        assert s in t, s


def test_ask_code_leak_retry_and_language_fix():
    """질문하기: TODO 개념에서 정답 줄을 나열하면 1회 재생성, 원문에 없는 한자('哈哈')는 교정 호출로 고침."""
    import asyncio
    from otp_ai import grading as G
    from otp_ai.llm import LLMResult

    leaky = "정답은 안 돼요! 1. `v = mu * v - lr * dw` 2. `next_w = w + v` 3. `config['velocity'] = v`"
    clean = "哈哈, 속도를 먼저 갱신하고 그다음 가중치를 움직이는 순서를 생각해 보세요. `config` 저장도 잊지 마세요."

    class Stub:
        def __init__(self, outs):
            self.outs, self.purposes = list(outs), []

        async def chat(self, messages, *, purpose, **kw):
            self.purposes.append(purpose)
            return LLMResult(self.outs.pop(0), "", 1, 1, "stop", 1)

    assert G.code_leak_lines(leaky) == 3 and G.code_leak_lines(clean) == 0
    src = ingest(b"def sgd_momentum(w, dw, config):\n    pass\n", "a.py")
    concept = {"id": "c1", "name": "sgd_momentum", "summary": "", "kind": "todo", "ranges": [[1, 2]]}
    lesson = {"blocks": [{"type": "requirement", "text": "모멘텀"}]}
    llm = Stub([leaky, clean, json.dumps({"fixed": ["하하, 속도를 먼저 갱신하고 그다음 가중치를 움직이는 순서를 생각해 보세요."]})])
    ans = asyncio.run(G.ask(llm, src, concept, lesson, "정답 코드 줘", job_id="j"))
    assert llm.purposes == ["ask", "ask_retry", "lang_fix"]
    assert ans.startswith("하하") and "哈" not in ans
    # 구현된 개념(done)은 코드 인용이 자연스러우므로 재생성하지 않음
    llm = Stub([leaky])
    assert asyncio.run(G.ask(llm, src, {**concept, "kind": "done"}, lesson, "이 코드 뭐예요?", job_id="j")) == leaky
    assert llm.purposes == ["ask"]


def test_finalize_solve_module_todos_grouped_and_never_truncated():
    """함수 밖(셀 수준) TODO는 셀 단위로 묶고, 데코레이터 함수도 함수로 인식하고, 개념 수 제한으로 task를 자르지 않는다."""
    from otp_ai.generate import finalize_solve
    from otp_ai.ingest.todos import TodoSite, covered, find_todos
    cells = [
        "import torch\n\n@torch.no_grad()\ndef evaluate(m):\n    acc = None  #### Your implementation here. compute accuracy ####\n    return acc\n",
        "for e in range(3):\n    #### Your implementation here. Call train() and get loss ####\n    loss = None\n\n"
        "    #### Your implementation here. Call evaluate() and get acc ####\n    acc = None\n",
    ] + [f"x{i} = None  #### Your implementation here. step {i} ####\n" for i in range(6)]
    nb = {"cells": [{"cell_type": "code", "source": c} for c in cells]}
    src = ingest(json.dumps(nb).encode(), "a.ipynb")
    sites = [t.as_dict() for t in find_todos(src)]
    assert [s["where"] for s in sites[:3]] == ["evaluate", "module code", "module code"]
    # LLM이 함수와 셀 코드를 한 task로 묶은 경우 + prereq가 많은 경우
    task = {"name": "Task 0: 학습 루프", "summary": "", "kind": "todo", "role": "task",
            "ranges": [(sites[0]["start"], sites[2]["end"])], "needs": ["p1", "p2"]}
    others = [{"name": f"step {i}", "summary": "", "kind": "todo", "role": "task", "ranges": [(s["start"], s["end"])], "needs": []}
              for i, s in enumerate(sites[3:])]
    pre = [{"name": f"p{i}", "summary": "", "kind": "done", "role": "prereq", "ranges": [(1, 1)], "needs": []} for i in (1, 2)]
    out, _ = finalize_solve([task] + others + pre, sites, src, maxc=5)
    tasks = [c for c in out if c["role"] == "task"]
    assert all(any(covered(TodoSite(**s), c["ranges"]) for c in tasks) for s in sites)   # 누락 0 (maxc보다 많아도)
    assert not [c for c in out if c["role"] == "prereq"]                                # 제한은 prereq부터 줄임
    names = [c["name"] for c in tasks]
    assert names[:2] == ["evaluate 구현", "Task 0: 학습 루프"]   # 셀 코드 두 TODO는 하나로, 원래 이름 유지
    assert not any(n.startswith("TODO (L") for n in names)


# ------------------------------------------------------------------ solve 후처리 (목업 v0 이후 보강)

def test_def_spans_indent_fallback_keeps_regions_in_one_task():
    """뼈대 코드가 문법 오류(`elif` 아래 주석뿐)여도 함수 범위를 들여쓰기로 찾아, 같은 함수의 두 TODO 구역을 한 task로 묶는다."""
    from otp_ai.generate import finalize_solve
    from otp_ai.ingest.todos import TodoSite, _def_spans, covered, find_todos
    cell = ("def dropout_forward(x, p):\n"
            "    if p['mode'] == 'train':\n"
            "        # *****START OF YOUR CODE*****\n"
            "        pass\n"
            "        # *****END OF YOUR CODE*****\n"
            "    elif p['mode'] == 'test':\n"
            "        # *****START OF YOUR CODE*****\n"
            "        # *****END OF YOUR CODE*****\n"
            "    return x\n")
    nb = {"cells": [{"cell_type": "code", "source": "import numpy as np\n"}, {"cell_type": "code", "source": cell}]}
    src = ingest(json.dumps(nb).encode(), "a.ipynb")
    spans = [sp for sp in _def_spans(src) if sp[2] == "dropout_forward"]
    assert len(spans) == 1 and src.lines[spans[0][1] - 1].strip() == "return x"
    sites = [t.as_dict() for t in find_todos(src)]
    assert len(sites) == 2 and all(s["where"] == "dropout_forward" for s in sites)
    tasks = [{"name": f"part {i}", "summary": "", "kind": "todo", "role": "task",
              "ranges": [(s["start"], s["end"])], "needs": []} for i, s in enumerate(sites)]
    out, _ = finalize_solve(tasks[:1], sites, src, maxc=10)   # LLM이 한 구역만 잡은 경우
    ts = [c for c in out if c["role"] == "task"]
    assert len(ts) == 1 and ts[0]["name"] == "part 0"          # 규칙 task를 따로 만들지 않고 LLM task 범위를 넓힘
    assert all(covered(TodoSite(**s), ts[0]["ranges"]) for s in sites)


def test_finalize_solve_duplicate_task_names_get_line_suffix():
    """서로 다른 셀에 같은 표시 문구가 있으면 나뉜 task 이름이 겹치지 않게 시작 줄을 붙인다."""
    from otp_ai.generate import finalize_solve
    from otp_ai.ingest.todos import find_todos
    cell = "for e in range(3):\n    #### Your implementation here. Call train() and get loss ####\n    loss = None\n"
    nb = {"cells": [{"cell_type": "code", "source": cell}, {"cell_type": "code", "source": cell}]}
    src = ingest(json.dumps(nb).encode(), "a.ipynb")
    sites = [t.as_dict() for t in find_todos(src)]
    assert len(sites) == 2
    task = {"name": "학습 루프", "summary": "", "kind": "todo", "role": "task",
            "ranges": [(sites[0]["start"], sites[1]["end"])], "needs": []}
    out, _ = finalize_solve([task], sites, src, maxc=10)
    names = [c["name"] for c in out]
    assert len(names) == 2 and len(set(names)) == 2
    assert all(n.startswith("학습 루프 — Call train() and get loss (L") for n in names)


# ------------------------------------------------------------------ 문서 리스트 (다음 단계 0단계)

def test_documents_py_and_ipynb():
    src = ingest((VAL / "01_fc_layer.py").read_bytes(), "01_fc_layer.py")
    (d,) = src.documents
    assert (d.kind, d.lang, d.start, d.end) == ("code", "python", 1, src.n_lines)
    assert [s.as_dict()["type"] for s in d.segments] == ["code"] and src.code_blocks() == [(1, src.n_lines)]
    assert src.is_code(1) and src.segment_of(1).index is None

    nb = ingest((VAL / "04_kmeans.ipynb").read_bytes(), "04_kmeans.ipynb")
    segs = nb.segments
    assert len(segs) == len(nb.cells) and all(s.head for s in segs)
    for s, c in zip(segs, nb.cells):
        assert (s.start, s.end, s.index, s.subtype) == (c["start"], c["end"], c["index"], c["type"])
        assert s.type == ("code" if c["type"] == "code" else "text")
    code_cell = next(s for s in segs if s.type == "code")
    md_cell = next(s for s in segs if s.subtype == "markdown")
    assert not nb.is_code(code_cell.start) and nb.is_code(code_cell.start + 1)   # 머리줄은 코드가 아님
    assert not nb.is_code(md_cell.start + 1)
    assert nb.code_blocks() == [(c["start"] + 1, c["end"]) for c in nb.cells if c["type"] == "code" and c["end"] > c["start"]]


def test_documents_roundtrip():
    from otp_ai.ingest.source import Document, Source
    src = ingest((VAL / "04_kmeans.ipynb").read_bytes(), "04_kmeans.ipynb")
    assert [Document.from_dict(d.as_dict()) for d in src.documents] == src.documents
    # documents 없이 저장된 예전 Source도 kind·cells에서 다시 계산한다
    old = Source(**{k: v for k, v in src.__dict__.items() if k != "documents"})
    assert old.documents == src.documents


# ------------------------------------------------------------------ 0.5단계 품질 보강

def test_abstract_method_is_not_todo():
    from otp_ai.ingest.todos import find_todos
    code = (
        "from abc import abstractmethod\n\n"
        "class Base:\n"
        "    def loss(self, X):\n"
        '        """Compute the loss.\n        Subclasses will override this.\n        """\n'
        "        pass\n\n"
        "    @abstractmethod\n"
        "    def step(self):\n"
        "        ...\n\n"
        "class Child(Base):\n"
        "    def loss(self, X):\n"
        '        """TODO: 손실을 구현하세요. Subclasses will override this."""\n'
        "        pass\n"
    )
    sites = find_todos(ingest(code.encode(), "a.py"))
    assert [(s.kind, s.where) for s in sites] == [("stub", "Child.loss")]   # 추상 메서드 2개는 빠지고 TODO 표시가 있는 것만


def test_hint_inline_code_leak():
    from otp_ai.validate import inline_code_statements
    leak = "`probs[np.arange(N), y] -= 1` 한 뒤 `dx = probs / N`으로 작성하세요."
    ok = "`np.maximum`과 `axis=1`을 떠올려 보세요. 먼저 각 행의 최댓값을 빼세요."
    assert inline_code_statements(leak) == 2 and inline_code_statements(ok) == 0
    concept = {**CONCEPT, "kind": "todo"}
    b = _bundle()
    b["hints"] = ["먼저 입력을 저장하세요.", leak]
    v = validate_bundle(b, concept, 22, "normal", hint_leak_limit=2)
    assert not v.ok and any("힌트 2" in r for r in v.reasons) and "rubric" in v.failed_parts
    assert validate_bundle(b, concept, 22, "normal", hint_leak_limit=0).ok          # 0이면 검사 안 함
    b["hints"] = ["먼저 입력을 저장하세요.", ok]
    assert validate_bundle(b, concept, 22, "normal", hint_leak_limit=2).ok


def test_hint_leak_refined_rule():
    """호출 이름 두어 개는 '무엇을 쓸지' 안내라 통과, 대입·제어문이 섞이거나 호출이 3개 이상이면 반려."""
    from otp_ai.validate import hint_leaks, inline_code_kinds
    tools = "도구: `copy.deepcopy(global_model)`로 복사하고 `.argmax(dim=1)`로 예측을 고르세요."
    assign = "`Solver(model, update_rule='adam')`로 만들고 `best_model = solver.train()`을 받으세요."
    three = "`create_loaders(ds, n=4)` → `train_parallel(model, loaders)` → `evaluate(model, test_loader)` 순서입니다."
    ctrl = "`for epoch in range(epochs)` 안에서 `model(x)`를 부르세요."
    assert inline_code_kinds(tools) == (2, 0) and hint_leaks(tools, 2) == 0
    assert inline_code_kinds(assign) == (2, 1) and hint_leaks(assign, 2) == 2
    assert hint_leaks(three, 2) == 3 and hint_leaks(ctrl, 2) == 2
    assert hint_leaks(assign, 0) == 0                                   # 0이면 검사 안 함
    assert hint_leaks("`x = 1`만 쓰면 됩니다.", 2) == 0                 # 하나뿐이면 통과
    concept = {**CONCEPT, "kind": "todo"}
    b = _bundle()
    b["hints"] = ["먼저 입력을 저장하세요.", tools]
    assert validate_bundle(b, concept, 22, "normal", hint_leak_limit=2).ok
    b["hints"] = ["먼저 입력을 저장하세요.", three]
    assert not validate_bundle(b, concept, 22, "normal", hint_leak_limit=2).ok


def test_excerpt_ranges_grounding():
    from otp_ai.generate import excerpt_ranges
    ex = "L0003| a\nL0004| b\nL0005| c\n...\nL0040| x\nL0041| y"
    assert excerpt_ranges(ex) == [(3, 5), (40, 41)]
    # 보여 준 줄(40~41)을 인용한 포인트: 예전 규칙이면 반려, 보여 준 원문을 허용하면 통과
    b = _bundle(points=[{"text": "a", "lines": [10, 11]}, {"text": "옆 함수에서 쓰임", "lines": [40, 41]}])
    assert not validate_bundle(b, CONCEPT, 50, "normal").ok
    assert validate_bundle(b, CONCEPT, 50, "normal", extra_allowed=excerpt_ranges(ex)).ok
