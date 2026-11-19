"""1단계: 파이썬 밖의 코드 언어 (ingest/langs.py, 청크, TODO 탐지, 구현 점검 문법 검사, 가짜 LLM 흐름)."""
import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ingest import langs as LG  # noqa: E402
from otp_ai.ingest.source import IngestError, ingest  # noqa: E402
from otp_ai.ingest.todos import covered, find_todos  # noqa: E402

VL = ROOT / "samples" / "valset_lang"
EL = ROOT / "samples" / "edge_lang"
BIG = ROOT / "samples" / "valset_big"
SPEC = json.loads((ROOT / "eval" / "sets" / "valset_lang.json").read_text())
SPEC_BIG = json.loads((ROOT / "eval" / "sets" / "valset_big.json").read_text())

pytestmark = pytest.mark.skipif(not LG.has_parser("java"), reason="tree-sitter 문법 휠 없음 (pip install -e ai)")


def test_lang_detection():
    assert LG.lang_of_filename("A.java") == "java" and LG.lang_of_filename("x.h") == "c"
    assert LG.lang_of_filename("x.tsx") == "tsx" and LG.lang_of_filename("x.txt") is None
    for f, lang in [("ArrayStack.java", "java"), ("matrix.c", "c"), ("shape.cpp", "cpp"), ("todo_list.js", "javascript"),
                    ("inventory.ts", "typescript"), ("bank.go", "go"), ("stack.rs", "rust")]:
        assert ingest((VL / f).read_bytes(), f).lang == lang
        pasted = ingest((VL / f).read_bytes(), None, pasted=True)   # 붙여넣기: 언어 추측
        assert pasted.lang == lang, f
    assert ingest(b"def f(x):\n    return x\n", None, pasted=True).lang == "python"
    with pytest.raises(IngestError) as e:
        ingest(b"hello", "notes.txt")
    assert e.value.code == "E_UNSUPPORTED_TYPE"


@pytest.mark.parametrize("f", [x["file"] for x in SPEC["files"]] + [x["file"] for x in SPEC_BIG["files"]])
def test_rule_todos_cover_labels(f):
    """규칙 TODO가 TODO형 파일의 필수 라벨을 모두 덮고, 완성형 파일에서는 하나도 나오지 않는다."""
    from eval.run_eval import resolve_label
    spec = next(x for x in SPEC["files"] + SPEC_BIG["files"] if x["file"] == f)
    base = VL if (VL / f).exists() else BIG
    src = ingest((base / f).read_bytes(), f)
    sites = find_todos(src)
    for lab in spec["labels"]:
        r = resolve_label(src.lines, lab)
        assert r, lab
        if spec["type"] == "todo" and not lab.get("optional"):
            assert any(covered(s, [r]) for s in sites), (f, lab["name"], [s.as_dict() for s in sites])
    if spec["type"] == "done":
        assert sites == []
    elif base == VL:
        assert len(sites) == len([x for x in spec["labels"] if not x.get("optional")])


def test_chunks_and_names():
    src = ingest((VL / "vector_stats.cpp").read_bytes(), "vector_stats.cpp")
    names = [c.name for c in src.chunks]
    assert "stats::median" in names and "main" in names
    src = ingest((VL / "bank.go").read_bytes(), "bank.go")
    assert "Account.Deposit" in [c.name for c in src.chunks]
    src = ingest((VL / "ArrayStack.java").read_bytes(), "ArrayStack.java")
    cls = next(c for c in src.chunks if c.name == "ArrayStack")
    assert cls.start == 3   # 클래스 위 javadoc 포함
    src = ingest((VL / "stack.rs").read_bytes(), "stack.rs")
    st = next(c for c in src.chunks if c.name == "Stack")
    assert st.start == 1    # /// 주석과 #[derive] 포함
    # 비정상 입력: 예외 없이 청크가 나온다
    for f in ("minified.js", "broken_braces.java", "header_only.h"):
        s = ingest((EL / f).read_bytes(), f)
        assert s.chunks and s.chunks[0].start >= 1


def test_syntax_check_langs():
    ok, _ = LG.syntax_check("java", "public void push(T x) {\n    data[size++] = x;\n}")
    assert ok
    ok, note = LG.syntax_check("java", "public void push(T x) {\n    data[size++] = x\n}")
    assert ok is False and "2번째 줄" in note
    assert LG.syntax_check("rust", "self.items.pop()")[0]            # 본문 조각
    assert LG.syntax_check("go", "func f( {")[0] is False
    assert LG.syntax_check("kotlin", "fun f() {}")[0] is None          # 파서 없는 언어: 검사 안 함


def test_impl_check_other_lang_imports():
    from otp_ai.grading import import_check
    src = ingest((VL / "wordcount.go").read_bytes(), "wordcount.go")
    r = import_check(src, "func CountWords(s string) map[string]int { return nil }")
    assert not r["checked"] and r["file_imports"] and "strings" in r["file_imports"][0]


def test_lang_note_only_for_other_langs():
    from otp_ai import prompts as P
    assert P.with_lang(P.EXTRACT_SYSTEM, "python") == P.EXTRACT_SYSTEM
    assert "원문 언어: Java" in P.with_lang(P.EXTRACT_SYSTEM, "java")


def test_run_job_solve_flow_java_fake(monkeypatch):
    from otp_ai import config
    from otp_ai import grading as G
    from otp_ai.llm import LLM
    from otp_ai.runner import run_job
    monkeypatch.setattr(config.settings, "llm_provider", "fake")
    llm = LLM()
    job = asyncio.run(run_job(llm, (VL / "GradeBook.java").read_bytes(), "GradeBook.java", scope="solve"))
    assert job.status == "ready" and len(job.extract.todo_sites) == 3 and job.source.lang == "java"
    task = next(c for c in job.concepts if c["role"] == "task")
    b = job.bundles[task["id"]]
    chk = asyncio.run(G.check_implementation(llm, job.source, task, b.rubric, "public double average(String s) {\n  return 1.0\n}",
                                             job_id=job.job_id))
    assert chk["syntax_ok"] is False and "번째 줄" in chk["syntax"]
