"""v3-2 연결: 압축·폴더 입력이 원문(문서 리스트)이 되는 길. 경로, 거르기, 지시문 찾기, 파일 목록, 파일 경계 나눔, API."""
import io
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import prompts as P  # noqa: E402
from otp_ai.generate import plan_parts  # noqa: E402
from otp_ai.ingest.source import DOC_HEAD, ingest_many  # noqa: E402


def mkzip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return buf.getvalue()


SPEC = "# Project 2: 소켓 서버\n\n## 문제 1\nserver.c의 TODO를 구현하시오. 제출 마감은 금요일.\n"
PROJ = {
    "proj/README.md": SPEC.encode(),
    "proj/src/server.c": b"#include \"util.h\"\nint serve(int fd) {\n  // TODO: accept loop\n  return parse(fd);\n}\n",
    "proj/src/util.c": b"int parse(int fd) {\n  return fd + 1;\n}\n",
    "proj/src/util.h": b"int parse(int fd);\n",
    "proj/Makefile": b"all:\n\tcc -o server src/*.c\n",
    "proj/boot.S": b".globl start\nstart:\n  jmp main\n",
    "proj/.env": b"SECRET=1\n",
    "proj/.git/HEAD": b"ref: refs/heads/main\n",
    "proj/server.o": b"\x7fELF\0\0\0",
    "proj/LICENSE": b"MIT License\n",
}


def test_zip_becomes_documents_with_paths():
    src = ingest_many([("proj.zip", mkzip(PROJ), False)])
    shown = [d.shown for d in src.documents]
    assert shown[0] == "proj/README.md"                                # 지시문을 맨 앞으로
    assert set(shown) == {"proj/README.md", "proj/src/server.c", "proj/src/util.c", "proj/src/util.h", "proj/Makefile", "proj/boot.S",
                          "proj/LICENSE"}
    d = next(d for d in src.documents if d.path == "proj/src/server.c")
    assert d.name == "server.c" and d.lang == "c" and src.lines[d.start - 1] == DOC_HEAD.format(n=int(d.id[1:]), name="proj/src/server.c")
    mk = next(d for d in src.documents if d.path == "proj/Makefile")   # 모르는 형식 텍스트 → 줄 그대로 둔 글 문서
    assert mk.kind == "text" and src.lines[mk.start] == "all:" and src.lines[mk.start + 1].strip() == "cc -o server src/*.c"
    reasons = {s["path"]: s["reason"] for s in src.meta["skipped"]}
    assert reasons == {"proj/.env": "hidden", "proj/.git/HEAD": "skipped_dir", "proj/server.o": "binary"}
    assert src.meta["instructions_doc"]["paths"] == ["proj/README.md"] and src.meta["instructions_doc"]["confident"]
    assert next(x for x in src.meta["documents"] if x["name"] == "util.c")["path"] == "proj/src/util.c"


def test_instruction_clues_late_in_long_doc():
    """v3-2 os_pa2: 그림 설명 줄이 끼어 긴 안내문은 '제출·마감' 단서가 뒤쪽에 있음 — 줄 수(400줄)로 자르면 못 찾았음."""
    body = "\n".join(["[그림 설명] 슬라이드 그림 %d" % i for i in range(450)]) + "\nYou must submit by the due date.\nGrading: 50%\n"
    files = {"pa/CS101_PA2.md": body, "pa/os/README": "xv6 is a re-implementation of Unix.\n"}
    files.update({f"pa/os/f{i}.c": f"int f{i}(void) {{ return {i}; }}\n" for i in range(6)})
    src = ingest_many([(p, b.encode(), False) for p, b in files.items()])
    assert src.meta["instructions_doc"]["paths"] == ["pa/CS101_PA2.md"] and src.documents[0].path == "pa/CS101_PA2.md"


def test_folder_items_and_student_choice():
    items = [(p, b, False) for p, b in PROJ.items()]
    src = ingest_many(items, prefer_instructions="proj/src/util.h")
    assert src.documents[0].path == "proj/src/util.h" and src.meta["instructions_doc"]["chosen_by"] == "student"
    assert {s["reason"] for s in src.meta["skipped"]} == {"hidden", "skipped_dir", "binary"}


def test_loose_files_unchanged():
    """경로 없는 낱개 파일 2~5개: 문서 이름·머리줄·안내가 예전과 같고 path도 없음 (요청 해시 그대로)."""
    items = [("spec.md", SPEC.encode(), False), ("server.c", PROJ["proj/src/server.c"], False), ("util.c", PROJ["proj/src/util.c"], False)]
    src = ingest_many(items)
    assert [d.path for d in src.documents] == [None, None, None] and [d.name for d in src.documents] == ["spec.md", "server.c", "util.c"]
    assert src.lines[0] == DOC_HEAD.format(n=1, name="spec.md") and "skipped" not in src.meta and "instructions_doc" not in src.meta
    assert P.with_docs("SYS", src) == "SYS" + P.DOCS_NOTE


def test_file_list_and_file_boundary_parts():
    src = ingest_many([("proj.zip", mkzip(PROJ), False)])
    note = P.file_list_note(src)
    assert "[파일 목록]" in note and "proj/src/server.c (c, L" in note and "지시문(설명)으로 보이는 문서: proj/README.md" in note
    assert P.with_docs("SYS", src).endswith(note)
    budget = 60   # 작은 예산: 파일 하나는 들어가지만 둘은 안 들어감 → 부분 경계가 파일 경계
    edges = {d.start for d in src.documents} | {d.end + 1 for d in src.documents}
    for s, e in plan_parts(src, budget):
        assert s in edges and e + 1 in edges


def test_broken_member_skipped_not_fatal():
    files = {"hw/spec.md": SPEC.encode(), "hw/a.py": b"print(1)\n", "hw/bad.pdf": b"%PDF-1.4 broken", "hw/blob.xyz": b"\0\1\2\3" * 20}
    src = ingest_many([("hw.zip", mkzip(files), False)])
    assert [d.shown for d in src.documents] == ["hw/spec.md", "hw/a.py"]
    r = {s["path"]: s["reason"] for s in src.meta["skipped"]}
    assert r["hw/blob.xyz"] == "binary" and r["hw/bad.pdf"].startswith("pdf")


def test_match_files_and_new_file_names():
    from otp_ai.grading import import_check, match_files
    src = ingest_many([("spec.md", "# ML\n## 문제 1\nmain.py의 TODO를 채우시오. 파일을 더 만들어도 됨.\n".encode(), False),
                       ("main.py", b"from data import load\n\ndef train(x):\n    # TODO\n    pass\n", False),
                       ("data.py", b"def load():\n    return [1, 2]\n", False)])
    d_main = next(d for d in src.documents if d.name == "main.py")
    c = {"id": "c1", "ranges": [[d_main.start + 3, d_main.end]]}
    m = match_files(src, c, [("sub/main.py", "def train(x):\n    return helper(x)\n"), ("data.py", "def load():\n    return []\n"),
                             ("utils/helper.py", "def helper(x):\n    return x\n")])
    assert m["main"][0] == "sub/main.py" and [p for p, _ in m["changed"]] == ["data.py"] and [p for p, _ in m["new"]] == ["utils/helper.py"]
    assert [f["status"] for f in m["files"]] == ["todo", "changed", "new"]
    assert import_check(src, m["main"][1])["undefined"] == ["helper"]
    assert import_check(src, m["main"][1], [t for _, t in m["new"]])["undefined"] == []
