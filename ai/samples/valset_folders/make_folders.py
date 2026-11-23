"""v3-2 여러 파일 과제 세트 (직접 작성). 프로젝트 10개(6~40파일) → 각각 zip 한 개 + labels.json.

라벨: instructions(지시문 경로), todos[{path, find, related}] — find는 그 파일 안 TODO 줄을 찾는 글자,
related는 그 TODO를 풀 때 근거가 될 수 있는 다른 파일(정의가 있는 곳). 평가: eval/folder_eval.py
"""
import io
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).parent


def zbytes(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d if isinstance(d, bytes) else d.encode())
    return buf.getvalue()


P = {}

# 1. 파이썬 패키지 (7)
P["py_bank"] = ({
    "bank/README.md": "# 과제 3: 은행 계좌 모듈\n\n`bank/ops.py`의 `transfer`와 `bank/interest.py`의 `compound`를 구현하세요.\n"
                      "- transfer: 잔액이 모자라면 InsufficientFunds를 던지고, 두 계좌를 함께 바꿉니다.\n"
                      "- compound: rates.py의 RATE_TABLE에서 등급별 연이율을 찾아 n년 복리를 계산합니다.\n\n제출: 두 파일만 제출. 마감 금요일.\n",
    "bank/bank/__init__.py": "from .account import Account, InsufficientFunds\n",
    "bank/bank/account.py": "class InsufficientFunds(Exception):\n    pass\n\n\nclass Account:\n    def __init__(self, owner, balance=0, grade='basic'):\n"
                            "        self.owner = owner\n        self.balance = balance\n        self.grade = grade\n\n"
                            "    def withdraw(self, amount):\n        if amount > self.balance:\n            raise InsufficientFunds(self.owner)\n"
                            "        self.balance -= amount\n\n    def deposit(self, amount):\n        self.balance += amount\n",
    "bank/bank/ops.py": "from .account import Account, InsufficientFunds\n\n\ndef transfer(src: Account, dst: Account, amount: int) -> None:\n"
                        "    \"\"\"src에서 dst로 amount를 옮긴다.\"\"\"\n    # TODO: 잔액 확인 후 두 계좌를 바꾸기\n    raise NotImplementedError\n",
    "bank/bank/interest.py": "from .rates import RATE_TABLE\n\n\ndef compound(principal: float, grade: str, years: int) -> float:\n"
                             "    # TODO: 등급별 연이율로 복리 계산\n    raise NotImplementedError\n",
    "bank/bank/rates.py": "RATE_TABLE = {'basic': 0.02, 'silver': 0.03, 'gold': 0.045}\n",
    "bank/tests/test_ops.py": "from bank.ops import transfer\nfrom bank import Account\n\n\ndef test_transfer():\n    a, b = Account('a', 10), Account('b')\n"
                              "    transfer(a, b, 4)\n    assert (a.balance, b.balance) == (6, 4)\n",
}, {"instructions": ["bank/README.md"], "todos": [
    {"path": "bank/bank/ops.py", "find": "# TODO", "related": ["bank/bank/account.py"]},
    {"path": "bank/bank/interest.py", "find": "# TODO", "related": ["bank/bank/rates.py"]}]})

# 2. C 큐 (8)
P["c_queue"] = ({
    "queue/assignment.txt": "Assignment 2: circular queue in C\n\nImplement queue_push and queue_pop in src/queue.c.\n"
                            "Use the capacity macro QCAP from include/queue.h and report errors with util_err() from src/util.c.\n"
                            "Submit src/queue.c. Due: Sunday 23:59.\n",
    "queue/include/queue.h": "#ifndef QUEUE_H\n#define QUEUE_H\n#define QCAP 16\ntypedef struct {\n  int buf[QCAP];\n  int head, tail, size;\n} queue_t;\n"
                             "int queue_push(queue_t *q, int v);\nint queue_pop(queue_t *q, int *out);\n#endif\n",
    "queue/src/queue.c": "#include \"queue.h\"\n#include \"util.h\"\n\nint queue_push(queue_t *q, int v) {\n  /* TODO: push v at tail, wrap around with QCAP */\n"
                         "  return -1;\n}\n\nint queue_pop(queue_t *q, int *out) {\n  /* TODO: pop from head, call util_err on empty */\n  return -1;\n}\n",
    "queue/include/util.h": "#ifndef UTIL_H\n#define UTIL_H\nvoid util_err(const char *msg);\n#endif\n",
    "queue/src/util.c": "#include <stdio.h>\n#include \"util.h\"\n\nvoid util_err(const char *msg) {\n  fprintf(stderr, \"queue: %s\\n\", msg);\n}\n",
    "queue/src/main.c": "#include <stdio.h>\n#include \"queue.h\"\n\nint main(void) {\n  queue_t q = {0};\n  int x;\n  queue_push(&q, 3);\n"
                        "  queue_pop(&q, &x);\n  printf(\"%d\\n\", x);\n  return 0;\n}\n",
    "queue/Makefile": "CFLAGS=-Iinclude -Wall\nall: main\nmain: src/main.c src/queue.c src/util.c\n\tcc $(CFLAGS) -o main $^\n",
    "queue/tests/run.sh": "#!/bin/sh\nmake && ./main | grep -q 3 && echo ok\n",
}, {"instructions": ["queue/assignment.txt"], "todos": [
    {"path": "queue/src/queue.c", "find": "TODO: push", "related": ["queue/include/queue.h"]},
    {"path": "queue/src/queue.c", "find": "TODO: pop", "related": ["queue/include/queue.h", "queue/src/util.c", "queue/include/util.h"]}]})

# 3. JS (7)
P["js_todo"] = ({
    "todo-app/README.md": "# Lab 4 — To-do store\n\nFill in the two TODOs:\n1. `addItem` in `src/store.js` must reject invalid titles using `validateTitle` from `src/validate.js`.\n"
                          "2. `renderList` in `src/render.js` must output one `<li>` per item, done items with class `done`.\n\nSubmit by pushing to your repo.\n",
    "todo-app/src/store.js": "import { validateTitle } from './validate.js';\n\nexport const items = [];\n\nexport function addItem(title) {\n"
                             "  // TODO: validate and push {title, done:false}\n  throw new Error('not implemented');\n}\n",
    "todo-app/src/validate.js": "export function validateTitle(t) {\n  return typeof t === 'string' && t.trim().length > 0 && t.length <= 80;\n}\n",
    "todo-app/src/render.js": "export function renderList(items) {\n  // TODO: return HTML string of <li> elements\n  return '';\n}\n",
    "todo-app/src/index.js": "import { addItem, items } from './store.js';\nimport { renderList } from './render.js';\naddItem('milk');\n"
                             "document.body.innerHTML = renderList(items);\n",
    "todo-app/package.json": "{\n  \"name\": \"todo-app\",\n  \"type\": \"module\",\n  \"scripts\": {\"test\": \"node --test\"}\n}\n",
    "todo-app/test/store.test.js": "import { addItem, items } from '../src/store.js';\nimport assert from 'node:assert';\naddItem('a');\n"
                                   "assert.equal(items.length, 1);\n",
}, {"instructions": ["todo-app/README.md"], "todos": [
    {"path": "todo-app/src/store.js", "find": "// TODO", "related": ["todo-app/src/validate.js"]},
    {"path": "todo-app/src/render.js", "find": "// TODO", "related": []}]})

# 4. 데이터 폴더 (6)
P["data_sales"] = ({
    "sales/과제.md": "# 데이터 분석 과제 1\n\n`analysis.py`의 TODO를 채워 다음을 구하세요.\n\n## 문제 1\n지역별 매출 합계를 구하고 가장 큰 지역을 쓰시오.\n\n"
                     "## 문제 2\n월별 평균 매출의 변화를 설명하시오.\n\n제출: analysis.py와 답안 한 쪽.\n",
    "sales/data/sales.csv": "month,region_id,amount\n1,1,120\n1,2,90\n2,1,130\n2,2,70\n3,1,110\n3,2,95\n",
    "sales/data/regions.csv": "region_id,name\n1,서울\n2,부산\n",
    "sales/analysis.py": "import csv\nfrom utils.io import read_rows\n\n\ndef total_by_region(sales, regions):\n"
                         "    # TODO: region_id로 이름을 붙여 지역별 합계 dict 만들기\n    raise NotImplementedError\n\n\n"
                         "def monthly_mean(sales):\n    # TODO: 월별 평균\n    raise NotImplementedError\n",
    "sales/utils/io.py": "import csv\n\n\ndef read_rows(path):\n    with open(path, encoding='utf-8') as f:\n        return list(csv.DictReader(f))\n",
    "sales/utils/__init__.py": "",
}, {"instructions": ["sales/과제.md"], "todos": [
    {"path": "sales/analysis.py", "find": "# TODO: region_id", "related": ["sales/data/sales.csv", "sales/data/regions.csv", "sales/utils/io.py"]},
    {"path": "sales/analysis.py", "find": "# TODO: 월별", "related": ["sales/data/sales.csv"]}]})

# 5. 자바 (9 + .gitignore)
P["java_library"] = ({
    "library/README.md": "# Programming Assignment 5: Library\n\nImplement `borrow` and `returnBook` in `src/lib/Library.java`.\n"
                         "A member may borrow only if `Member.canBorrow()` is true. Due dates come from `DateUtil.dueDate`.\n\nGrading: unit tests in test/.\n",
    "library/src/lib/Book.java": "package lib;\n\npublic class Book {\n  public final String isbn;\n  public boolean out;\n  public Book(String isbn) { this.isbn = isbn; }\n}\n",
    "library/src/lib/Member.java": "package lib;\n\npublic class Member {\n  public int borrowed;\n  public static final int LIMIT = 3;\n"
                                   "  public boolean canBorrow() { return borrowed < LIMIT; }\n}\n",
    "library/src/lib/Library.java": "package lib;\n\nimport java.util.*;\nimport lib.util.DateUtil;\n\npublic class Library {\n"
                                    "  private final Map<String, Book> books = new HashMap<>();\n\n  public long borrow(Member m, String isbn) {\n"
                                    "    // TODO: check member limit, mark book out, return due date\n    throw new UnsupportedOperationException();\n  }\n\n"
                                    "  public void returnBook(Member m, String isbn) {\n    // TODO: mark book in and decrease count\n"
                                    "    throw new UnsupportedOperationException();\n  }\n}\n",
    "library/src/lib/util/DateUtil.java": "package lib.util;\n\npublic class DateUtil {\n  public static long dueDate(long now) { return now + 14L * 86400000L; }\n}\n",
    "library/src/Main.java": "import lib.*;\n\npublic class Main {\n  public static void main(String[] a) { System.out.println(new Library()); }\n}\n",
    "library/test/LibraryTest.java": "import lib.*;\n\npublic class LibraryTest {\n  public static void main(String[] a) { new Library(); }\n}\n",
    "library/build.gradle": "apply plugin: 'java'\nsourceSets { main { java { srcDirs = ['src'] } } }\n",
    "library/.gitignore": "build/\n*.class\n",
    "library/build/classes/Main.class": b"\xca\xfe\xba\xbe\0\0",
}, {"instructions": ["library/README.md"], "todos": [
    {"path": "library/src/lib/Library.java", "find": "// TODO: check member", "related": ["library/src/lib/Member.java", "library/src/lib/Book.java",
                                                                                      "library/src/lib/util/DateUtil.java"]},
    {"path": "library/src/lib/Library.java", "find": "// TODO: mark book in", "related": ["library/src/lib/Member.java", "library/src/lib/Book.java"]}]})

# 6. 압축 속 압축 (스펙 + code.zip)
_inner = {
    "pkg/__init__.py": "",
    "pkg/graph.py": "from collections import deque\nfrom .util import neighbors\n\n\ndef bfs(g, s):\n    # TODO: 너비 우선 탐색으로 방문 순서 반환\n"
                    "    raise NotImplementedError\n\n\ndef shortest(g, s, t):\n    # TODO: bfs를 써서 최단 경로 길이\n    raise NotImplementedError\n",
    "pkg/util.py": "def neighbors(g, v):\n    return sorted(g.get(v, []))\n",
    "pkg/io.py": "def load_edges(lines):\n    g = {}\n    for ln in lines:\n        a, b = ln.split()\n        g.setdefault(a, []).append(b)\n        g.setdefault(b, []).append(a)\n    return g\n",
    "pkg/cli.py": "import sys\nfrom .io import load_edges\nfrom .graph import bfs\nprint(bfs(load_edges(sys.stdin), 'a'))\n",
    "data/edges.txt": "a b\nb c\na d\n",
}
P["nested_zip"] = ({
    "hw6/spec.md": "# HW6 그래프 탐색\n\n`code.zip`을 풀어 `pkg/graph.py`의 bfs와 shortest를 구현하세요. 이웃 순서는 util.neighbors를 따릅니다.\n제출: graph.py\n",
    "hw6/code.zip": zbytes(_inner),
    "hw6/notes.txt": "조교 메모: 테스트는 data/edges.txt로 돌립니다.\n",
}, {"instructions": ["hw6/spec.md"], "todos": [
    {"path": "hw6/code/pkg/graph.py", "find": "# TODO: 너비", "related": ["hw6/code/pkg/util.py"]},
    {"path": "hw6/code/pkg/graph.py", "find": "# TODO: bfs를", "related": []}]})

# 7. 큰 파이썬 프로젝트 (36)
_big = {"engine/README.md": "# Final project: rule engine\n\nTwo functions in `engine/core/engine.py` are left for you: `score` and `rank`.\n"
                            "`score` must combine the weights from `engine/modules/m07.py` (WEIGHTS) and the penalty from `engine/modules/m21.py` (penalty).\n"
                            "`rank` sorts by score and breaks ties with `engine/modules/m03.py` (tiebreak).\n\nSubmit core/engine.py. Grading is by hidden tests.\n"}
for i in range(1, 31):
    body = f"\"\"\"helper module {i}\"\"\"\n\n\ndef f{i}(x):\n    return x * {i} + {i % 7}\n\n\ndef g{i}(x, y):\n    return f{i}(x) - y\n"
    if i == 7:
        body += "\n\nWEIGHTS = {'speed': 0.5, 'cost': 0.3, 'risk': 0.2}\n"
    if i == 21:
        body += "\n\ndef penalty(item):\n    return 0.1 * item.get('violations', 0)\n"
    if i == 3:
        body += "\n\ndef tiebreak(a, b):\n    return (a['name'] > b['name']) - (a['name'] < b['name'])\n"
    _big[f"engine/modules/m{i:02d}.py"] = body
_big["engine/modules/__init__.py"] = ""
_big["engine/core/__init__.py"] = ""
_big["engine/core/engine.py"] = ("from engine.modules.m07 import WEIGHTS\nfrom engine.modules.m21 import penalty\nfrom engine.modules.m03 import tiebreak\n\n\n"
                                 "def score(item):\n    # TODO: weighted sum of item features minus penalty\n    raise NotImplementedError\n\n\n"
                                 "def rank(items):\n    # TODO: sort by score desc, tiebreak on equal score\n    raise NotImplementedError\n")
_big["engine/core/types.py"] = "from typing import TypedDict\n\n\nclass Item(TypedDict):\n    name: str\n    speed: float\n    cost: float\n    risk: float\n"
_big["engine/main.py"] = "from engine.core.engine import rank\nprint(rank([]))\n"
P["big_py"] = (_big, {"instructions": ["engine/README.md"], "todos": [
    {"path": "engine/core/engine.py", "find": "# TODO: weighted", "related": ["engine/modules/m07.py", "engine/modules/m21.py", "engine/core/types.py"]},
    {"path": "engine/core/engine.py", "find": "# TODO: sort", "related": ["engine/modules/m03.py"]}]})

# 8. Go (6)
P["go_kv"] = ({
    "kv/README.md": "# Lab: TTL key-value store\n\nImplement `Set` and `Get` in `kv/store.go`. Entries expire after the TTL; use `Clock.Now()` from `kv/clock.go`.\n"
                    "Run `go test ./...` before submitting.\n",
    "kv/go.mod": "module example.com/kv\n\ngo 1.22\n",
    "kv/kv/clock.go": "package kv\n\nimport \"time\"\n\ntype Clock interface{ Now() time.Time }\n\ntype RealClock struct{}\n\nfunc (RealClock) Now() time.Time { return time.Now() }\n",
    "kv/kv/store.go": "package kv\n\nimport \"time\"\n\ntype entry struct {\n\tval string\n\texp time.Time\n}\n\ntype Store struct {\n\tclock Clock\n\tm     map[string]entry\n}\n\n"
                      "func (s *Store) Set(k, v string, ttl time.Duration) {\n\t// TODO: store with expiry clock.Now()+ttl\n}\n\n"
                      "func (s *Store) Get(k string) (string, bool) {\n\t// TODO: return value if not expired\n\treturn \"\", false\n}\n",
    "kv/kv/store_test.go": "package kv\n\nimport \"testing\"\n\nfunc TestEmpty(t *testing.T) {\n\ts := &Store{clock: RealClock{}, m: map[string]entry{}}\n"
                           "\tif _, ok := s.Get(\"x\"); ok {\n\t\tt.Fatal(\"want miss\")\n\t}\n}\n",
    "kv/cmd/main.go": "package main\n\nimport \"fmt\"\n\nfunc main() { fmt.Println(\"kv\") }\n",
}, {"instructions": ["kv/README.md"], "todos": [
    {"path": "kv/kv/store.go", "find": "// TODO: store", "related": ["kv/kv/clock.go"]},
    {"path": "kv/kv/store.go", "find": "// TODO: return", "related": ["kv/kv/clock.go"]}]})

# 9. C++ (8)
P["cpp_matrix"] = ({
    "matrix/HW.md": "# 숙제 2: 행렬 클래스\n\n`src/matrix.cpp`의 `multiply`와 `transpose`를 구현하시오. 크기가 맞지 않으면 `io::fail`로 알리시오(include/io.hpp).\n"
                    "제출: matrix.cpp. 마감: 다음 주 화요일.\n",
    "matrix/include/matrix.hpp": "#pragma once\n#include <vector>\nstruct Matrix {\n  int r, c;\n  std::vector<double> a;\n  Matrix(int r, int c) : r(r), c(c), a(r * c) {}\n"
                                 "  double &at(int i, int j) { return a[i * c + j]; }\n};\nMatrix multiply(Matrix &x, Matrix &y);\nMatrix transpose(Matrix &x);\n",
    "matrix/src/matrix.cpp": "#include \"matrix.hpp\"\n#include \"io.hpp\"\n\nMatrix multiply(Matrix &x, Matrix &y) {\n  // TODO: check x.c == y.r, then triple loop\n"
                             "  return Matrix(0, 0);\n}\n\nMatrix transpose(Matrix &x) {\n  // TODO: swap rows and cols\n  return Matrix(0, 0);\n}\n",
    "matrix/include/io.hpp": "#pragma once\n#include <string>\nnamespace io { void fail(const std::string &m); }\n",
    "matrix/src/io.cpp": "#include \"io.hpp\"\n#include <stdexcept>\nnamespace io { void fail(const std::string &m) { throw std::runtime_error(m); } }\n",
    "matrix/src/main.cpp": "#include \"matrix.hpp\"\n#include <cstdio>\nint main() { Matrix m(2, 2); std::printf(\"%d\\n\", transpose(m).r); }\n",
    "matrix/CMakeLists.txt": "cmake_minimum_required(VERSION 3.10)\nproject(matrix CXX)\nadd_executable(main src/main.cpp src/matrix.cpp src/io.cpp)\n",
    "matrix/data/a.txt": "2 2\n1 2\n3 4\n",
}, {"instructions": ["matrix/HW.md"], "todos": [
    {"path": "matrix/src/matrix.cpp", "find": "// TODO: check", "related": ["matrix/include/matrix.hpp", "matrix/include/io.hpp", "matrix/src/io.cpp"]},
    {"path": "matrix/src/matrix.cpp", "find": "// TODO: swap", "related": ["matrix/include/matrix.hpp"]}]})

# 10. 거를 것이 많은 폴더 (6 + 군더더기)
P["py_junk"] = ({
    "webapp/README.md": "# 과제 4: 메모 API\n\n`app/main.py`의 `create_note`를 완성하세요. 저장은 `app/db.py`의 `insert`를 쓰고, 입력 검사는 `app/models.py`의 Note를 따릅니다.\n",
    "webapp/app/main.py": "from app.db import insert\nfrom app.models import Note\n\n\ndef create_note(payload: dict) -> int:\n"
                          "    # TODO: Note로 검사하고 insert로 저장한 뒤 id 반환\n    raise NotImplementedError\n",
    "webapp/app/db.py": "_rows = []\n\n\ndef insert(row: dict) -> int:\n    _rows.append(row)\n    return len(_rows)\n",
    "webapp/app/models.py": "from dataclasses import dataclass\n\n\n@dataclass\nclass Note:\n    title: str\n    body: str = ''\n\n    def __post_init__(self):\n"
                            "        if not self.title:\n            raise ValueError('title')\n",
    "webapp/requirements.txt": "fastapi==0.110\n",
    "webapp/config.yaml": "db: memory\n",
    "webapp/.gitignore": "*.log\ndata/\n",
    "webapp/run.log": "started\n",
    "webapp/data/big.csv": "a,b\n1,2\n",
    "webapp/.env": "API_KEY=sk-should-not-appear\n",
    "webapp/.DS_Store": b"\0\0\0\1Bud1",
    "webapp/app/__pycache__/main.cpython-312.pyc": b"\x0d\x0d\0\0",
    "webapp/.git/HEAD": "ref: refs/heads/main\n",
    "webapp/.git/config": "[core]\n",
    "webapp/.venv/lib/site.py": "x = 1\n",
    "webapp/node_modules/x/index.js": "module.exports = 1\n",
}, {"instructions": ["webapp/README.md"], "todos": [
    {"path": "webapp/app/main.py", "find": "# TODO", "related": ["webapp/app/db.py", "webapp/app/models.py"]}],
    "must_skip": ["webapp/.env", "webapp/run.log", "webapp/data/big.csv", "webapp/.git/HEAD", "webapp/.venv/lib/site.py"]})


def main():
    labels = {}
    for name, (files, lab) in P.items():
        (HERE / f"{name}.zip").write_bytes(zbytes(files))
        labels[name] = {**lab, "n_files": len(files)}
    (HERE / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=1))
    print({k: v["n_files"] for k, v in labels.items()})


if __name__ == "__main__":
    main()
