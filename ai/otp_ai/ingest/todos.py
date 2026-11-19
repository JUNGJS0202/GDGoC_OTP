"""규칙 기반 TODO 탐지 (과제 해결 모드).

LLM이 TODO를 놓쳐도 여기서 찾은 위치는 반드시 개념으로 덮는다. 코드 줄(코드 셀)만 본다 — 마크다운 안내문 속
"TODO"라는 단어는 세지 않는다.

찾는 것:
- `START OF YOUR CODE` ~ `END OF YOUR CODE` 구역 (수업 과제 노트북에서 흔한 형식)
- `# TODO`, `YOUR CODE HERE`, `Your implementation here`, `Complete the code`, `# 구현하세요` 같은 주석
- `raise NotImplementedError`
- 본문이 docstring/주석 + `pass` / `...` 뿐인 함수
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from .source import Chunk, Source

_REGION_START = re.compile(r"START\s+OF\s+YOUR\s+CODE|BEGIN\s+YOUR\s+CODE|YOUR\s+CODE\s+STARTS?\s+HERE", re.I)
_REGION_END = re.compile(r"END\s+OF\s+YOUR\s+CODE|END\s+YOUR\s+CODE|YOUR\s+CODE\s+ENDS?\s+HERE", re.I)
_MARK = re.compile(
    r"#.*(\bTODO\b|\bFIXME\b|YOUR\s+CODE\s+HERE|YOUR\s+IMPLEMENTATION\s+HERE|IMPLEMENT\s+HERE"
    r"|COMPLETE\s+THE\s+CODE|WRITE\s+YOUR\s+CODE|FILL\s+(IN\s+)?THE\s+BLANKS?"
    r"|구현\s*하세요|작성\s*하세요|채우세요|채워\s*넣)", re.I)
_NIE = re.compile(r"raise\s+NotImplementedError")


@dataclass
class TodoSite:
    start: int
    end: int
    kind: str          # region | marker | stub
    where: str         # 감싸는 함수/클래스 이름 (없으면 "module code")

    def as_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "kind": self.kind, "where": self.where}


def _code_lines(src: Source) -> set[int]:
    """코드로 볼 줄 번호. ipynb면 코드 셀 본문만."""
    if src.kind != "ipynb" or not src.cells:
        return set(range(1, src.n_lines + 1))
    out: set[int] = set()
    for c in src.cells:
        if c["type"] == "code":
            out.update(range(c["start"] + 1, c["end"] + 1))
    return out


def _enclosing(chunks: list[Chunk], ln: int) -> Chunk | None:
    best = None
    for c in chunks:
        if c.start <= ln <= c.end and c.kind != "markdown":
            if best is None or (c.end - c.start) < (best.end - best.start):
                best = c
    return best


def _trailing_end(lines: list[str], fs: int, fe: int, limit: int) -> int:
    """ast의 end_lineno는 마지막 문장까지라 본문 뒤의 주석(`# Complete the code` 등)이 빠진다.
    def 줄보다 깊게 들여쓴 주석·빈 줄이 이어지면 함수 범위에 포함한다(끝의 빈 줄은 제외)."""
    head = lines[fs - 1]
    ind = len(head) - len(head.lstrip())
    end, j = fe, fe + 1
    while j <= limit:
        t = lines[j - 1]
        if not t.strip():
            j += 1
            continue
        if t.lstrip().startswith("#") and len(t) - len(t.lstrip()) > ind and not t.startswith("# %% [cell"):
            end = j
            j += 1
            continue
        break
    return end


def _def_spans(src: Source) -> list[tuple[int, int, str]]:
    """모든 함수·클래스의 (시작, 끝, 한정 이름). 셀/파일 단위로 ast를 돌리고 실패한 블록은 건너뜀."""
    blocks = ([(c["start"] + 1, c["end"]) for c in src.cells if c["type"] == "code" and c["end"] > c["start"]]
              if src.kind == "ipynb" and src.cells else [(1, src.n_lines)])
    out: list[tuple[int, int, str]] = []
    for s, e in blocks:
        try:
            tree = ast.parse("\n".join(src.lines[s - 1:e]))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue

        def walk(node: ast.AST, prefix: str) -> None:
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    name = f"{prefix}{ch.name}"
                    fs = ch.lineno + s - 1
                    out.append((fs, _trailing_end(src.lines, fs, (ch.end_lineno or ch.lineno) + s - 1, e), name))
                    walk(ch, name + ".")
        walk(tree, "")
    return out


def _innermost_span(spans: list[tuple[int, int, str]], ln: int) -> tuple[int, int, str] | None:
    best = None
    for s, e, name in spans:
        if s <= ln <= e and (best is None or e - s < best[1] - best[0]):
            best = (s, e, name)
    return best


def _innermost(spans: list[tuple[int, int, str]], ln: int) -> str | None:
    best = _innermost_span(spans, ln)
    return best[2] if best else None


def _stub_functions(src: Source, code: set[int]) -> list[tuple[int, int, str]]:
    """본문이 비어 있는(pass/.../docstring/NotImplementedError) 함수. ast로 찾되, 실패한 영역은 건너뜀."""
    out: list[tuple[int, int, str]] = []
    blocks: list[tuple[int, int]] = []
    if src.kind == "ipynb" and src.cells:
        blocks = [(c["start"] + 1, c["end"]) for c in src.cells if c["type"] == "code" and c["end"] > c["start"]]
    else:
        blocks = [(1, src.n_lines)]
    for s, e in blocks:
        try:
            tree = ast.parse("\n".join(src.lines[s - 1:e]))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = list(node.body)
            has_doc = bool(body) and isinstance(body[0], ast.Expr) \
                and isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str)
            if has_doc:
                body = body[1:]
            def empty(stmt: ast.stmt) -> bool:
                if isinstance(stmt, ast.Pass):
                    return True
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis:
                    return True
                if isinstance(stmt, ast.Raise) and stmt.exc is not None:
                    exc = stmt.exc.func if isinstance(stmt.exc, ast.Call) else stmt.exc
                    return isinstance(exc, ast.Name) and exc.id == "NotImplementedError"
                return False
            # 본문이 비었거나(pass/.../NotImplementedError) docstring뿐인 함수
            if (body and all(empty(b) for b in body)) or (has_doc and not body):
                fs = node.lineno + s - 1
                fe = _trailing_end(src.lines, fs, (node.end_lineno or node.lineno) + s - 1, e)
                out.append((fs, fe, node.name))
    return [x for x in out if x[0] in code]


def find_todos(src: Source) -> list[TodoSite]:
    code = _code_lines(src)
    lines = src.lines
    sites: list[TodoSite] = []
    taken: set[int] = set()
    spans = _def_spans(src)

    # 1) START/END 구역
    i = 1
    while i <= src.n_lines:
        if i in code and _REGION_START.search(lines[i - 1]):
            j = i + 1
            limit = min(src.n_lines, i + 400)
            while j <= limit and not (_REGION_END.search(lines[j - 1])):
                j += 1
            end = j if j <= limit else i
            ch = _enclosing(src.chunks, i)
            sites.append(TodoSite(i, end, "region", _innermost(spans, i) or (ch.name if ch else "module code")))
            taken.update(range(i, end + 1))
            i = end + 1
            continue
        i += 1

    # 2) 빈 함수 (stub) — 함수 전체가 한 위치
    for fs, fe, name in _stub_functions(src, code):
        if any(ln in taken for ln in range(fs, fe + 1)):
            continue
        sites.append(TodoSite(fs, fe, "stub", _innermost(spans, fs) or name))
        taken.update(range(fs, fe + 1))

    # 3) 주석 표시 / NotImplementedError — 감싸는 청크(함수) 단위로 묶음
    for ln in sorted(code):
        if ln in taken:
            continue
        t = lines[ln - 1]
        if not (_MARK.search(t) or _NIE.search(t)):
            continue
        ch = _enclosing(src.chunks, ln)
        fn = _innermost_span(spans, ln)
        if ch and ch.kind in ("function", "method") and ch.end - ch.start < 120:
            s, e, where = ch.start, ch.end, ch.name
        elif fn and fn[1] - fn[0] < 120 and not (ch and ch.kind in ("function", "method")):
            # 청크가 함수 끝(마지막 문장)에서 끊겨 뒤따르는 주석 표시를 놓친 경우
            s, e, where = fn
        else:  # 모듈 수준·큰 청크 안: 표시 줄부터 다음 빈 줄 전까지
            s, e = ln, ln
            while e + 1 <= src.n_lines and e + 1 in code and lines[e].strip() and e - ln < 15:
                e += 1
            where = _innermost(spans, ln) or (ch.name if ch else "module code")
        if any(x in taken for x in range(s, e + 1)):
            # 이미 잡힌 구역과 겹치면 그 구역을 넓히지 않고 건너뜀
            continue
        sites.append(TodoSite(s, e, "marker", where))
        taken.update(range(s, e + 1))

    sites.sort(key=lambda x: x.start)
    return sites


def covered(site: TodoSite, ranges: list[list[int]] | list[tuple[int, int]]) -> bool:
    """개념 범위가 이 TODO 위치의 핵심 줄을 덮는지. 구역은 절반 이상, 나머지는 한 줄 이상 겹치면 덮음."""
    span = set(range(site.start, site.end + 1))
    got: set[int] = set()
    for s, e in ranges:
        got.update(range(s, e + 1))
    inter = len(span & got)
    return inter >= max(1, len(span) // 2) if site.kind == "region" else inter >= 1
