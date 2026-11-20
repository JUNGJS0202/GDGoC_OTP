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


UF_TEXT = """네트워크 묶기 (함수 구현)

문제

아래 코드의 find와 unite 함수를 완성하라. main 함수는 고치지 않는다.

```cpp
int find(int x) {
    // TODO
}

void unite(int a, int b) {
    // TODO
}
```
"""
STAMPS_TEXT = """Minimum Number of Stamps

Return the smallest number of stamps.

Code (Python3):

class Solution:
    def minStamps(self, values: List[int], target: int) -> int:
        # TODO

Code (C++):

class Solution {
public:
    int minStamps(vector<int>& values, int target) {
        // TODO
    }
};
"""
FIND_CPP = "int find(int x) {\n    return parent[x] == x ? x : parent[x] = find(parent[x]);\n}"
STAMPS_PY = "class Solution:\n    def minStamps(self, values, target):\n        return -1\n"
STAMPS_CPP = "class Solution {\npublic:\n    int minStamps(vector<int>& values, int target) { return -1; }\n};"


def _text_src(text: str, name: str = "p.txt"):
    return ingest_many([(name, text.encode(), False)])


def test_impl_check_lang_for_code_fragment_in_text():
    """글 문서 속 함수 틀의 구현 점검: 제약이 없으면 ``` 언어 표시 / Code (C++) 머리로 정하고, 그것도 없으면 추측."""
    from otp_ai.grading import task_lang
    src = _text_src(UF_TEXT)
    s = next(i for i, ln in enumerate(src.lines, 1) if ln.startswith("int find"))
    assert task_lang(src, {"ranges": [(s, s + 2)]}, FIND_CPP) == ("cpp", True, "hint")
    src = _text_src(STAMPS_TEXT)
    c = {"ranges": [(1, len(src.lines))]}
    assert task_lang(src, c, STAMPS_PY) == ("python", True, "hint") and task_lang(src, c, STAMPS_CPP) == ("cpp", True, "hint")
    plain = _text_src("문제\n\n두 수의 합을 출력하라.\n")
    assert task_lang(plain, {"ranges": [(1, 3)]}, "a, b = map(int, input().split())\nprint(a + b)\n") == ("python", True, "guess")
    code_src = ingest((VAL / "03_text_stats.py").read_bytes(), "03_text_stats.py")
    assert task_lang(code_src, {"ranges": [(17, 19)]}, "x = 1") == ("python", False, "file")


def test_impl_check_lang_constraint_in_problem():
    """문제 글에 언어 제약이 있으면 그 언어로만 검사 (다른 언어로는 읽혀도 고르지 않음)."""
    from otp_ai.grading import task_lang
    from otp_ai.ingest.langs import allowed_langs
    assert allowed_langs(["사용 가능한 언어: C, C++, Java"]) == ["c", "cpp", "java"]
    assert allowed_langs(["이 문제는 C++로만 제출할 수 있습니다."]) == ["cpp"]
    assert allowed_langs(["Allowed languages: Java, Kotlin"]) == ["java", "kotlin"]
    assert allowed_langs(["Only C and C++ are allowed."]) == ["c", "cpp"]
    assert allowed_langs(["Code (C++):", "아래 코드의 find와 unite 함수를 완성하라.", "사용 언어: 한국어"]) == []
    # 제약 = Java만: 파이썬으로 읽히는 코드여도 Java 기준으로 문법 오류
    src = _text_src(STAMPS_TEXT.replace("Return the smallest", "Allowed languages: Java\n\nReturn the smallest"))
    lang, in_text, how = task_lang(src, {"ranges": [(1, len(src.lines))]}, STAMPS_PY)
    assert (lang, in_text, how) == ("java", True, "constraint")
    # 제약 = C, C++: C로도 읽히는 코드는 앞의 C, C++에만 있는 문법(class)은 cpp
    src = _text_src("문제\n\n사용 가능한 언어: C, C++\n\nfind를 구현하라.\n")
    assert task_lang(src, {"ranges": [(1, 5)]}, FIND_CPP)[0] == "c"
    assert task_lang(src, {"ranges": [(1, 5)]}, STAMPS_CPP)[0] == "cpp"
    # 제약에 파서 없는 언어(Kotlin)만 있으면 그 언어 (문법 검사 안 함)
    src = _text_src("문제\n\nLanguage: Kotlin\n")
    assert task_lang(src, {"ranges": [(1, 3)]}, "fun main() {}")[0] == "kotlin"


def test_wrong_language_submission_is_named_only_when_certain():
    """C++만 허용하는 문제에 Python으로 내면 '다른 언어' 안내. 여러 언어에 공통인 코드(a = b + c;)는 해당 없음."""
    from otp_ai.grading import other_lang
    py = "def find(x):\n    if parent[x] != x:\n        parent[x] = find(parent[x])\n    return parent[x]\n"
    assert other_lang(py, ["cpp"]) == "python"
    assert other_lang("a = b + c;", ["cpp"]) is None                 # C·Java 등에서도 읽힘 → 단정 안 함
    assert other_lang("x = find(parent[x])", ["cpp"]) is None         # 표시 문법 없음
    go = "func find(x int) int {\n\tif parent[x] != x {\n\t\tparent[x] = find(parent[x])\n\t}\n\treturn parent[x]\n}\n"
    assert other_lang(go, ["cpp", "c"]) == "go"
    java = "public int find(int x) {\n    if (parent[x] != x) parent[x] = find(parent[x]);\n    return parent[x];\n}\n"
    assert other_lang(java, ["python"]) == "java"
