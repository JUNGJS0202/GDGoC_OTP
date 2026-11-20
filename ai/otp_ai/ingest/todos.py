"""규칙 기반 TODO 탐지 (과제 해결 모드).

LLM이 TODO를 놓쳐도 여기서 찾은 위치는 반드시 개념으로 덮는다. 코드 줄(코드 셀)만 본다 — 마크다운 안내문 속
"TODO"라는 단어는 세지 않는다.

찾는 것:
- `START OF YOUR CODE` ~ `END OF YOUR CODE` 구역 (수업 과제 노트북에서 흔한 형식)
- `# TODO`, `YOUR CODE HERE`, `Your implementation here`, `Complete the code`, `# 구현하세요` 같은 주석
- `raise NotImplementedError`
- 본문이 docstring/주석 + `pass` / `...` 뿐인 함수

다른 코드 언어(1단계, langs.py): 같은 표시를 주석(`//`, `/* */`) 안에서 찾고, 미구현 표시
(`throw new UnsupportedOperationException`, `throw new Error("Not implemented")`, `todo!()`, `panic("TODO")`,
`assert(0 && "not implemented")` 등)와 빈 본문 함수를 tree-sitter 노드로 찾는다. 파이썬 경로는 그대로다.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from . import langs as LG
from .source import Chunk, Source

_REGION_START = re.compile(r"START\s+OF\s+YOUR\s+CODE|BEGIN\s+YOUR\s+CODE|YOUR\s+CODE\s+STARTS?\s+HERE", re.I)
_REGION_END = re.compile(r"END\s+OF\s+YOUR\s+CODE|END\s+YOUR\s+CODE|YOUR\s+CODE\s+ENDS?\s+HERE", re.I)
_MARK = re.compile(
    r"#.*(\bTODO\b|\bFIXME\b|YOUR\s+CODE\s+HERE|YOUR\s+IMPLEMENTATION\s+HERE|IMPLEMENT\s+HERE"
    r"|COMPLETE\s+THE\s+CODE|WRITE\s+YOUR\s+CODE|FILL\s+(IN\s+)?THE\s+BLANKS?"
    r"|구현\s*하세요|작성\s*하세요|채우세요|채워\s*넣)", re.I)
_NIE = re.compile(r"raise\s+NotImplementedError")
# 추상 메서드 docstring ("Subclasses will override this.") / docstring 안의 과제 표시
_ABSTRACT_DOC = re.compile(r"subclass(?:es)?\s+(?:will|should|must|can)\s+override|override\s+(?:this|it)\b|\babstract\b"
                           r"|하위\s*클래스에서\s*(?:재정의|오버라이드)", re.I)
# 다른 언어: 같은 과제 표시 단어를 주석 줄에서 (주석 노드가 없으면 `//`, `/*`, ` *` 로 시작하는 부분에서) 찾는다
_MARK_WORDS = (r"(\bTODO\b|\bFIXME\b|YOUR\s+CODE\s+HERE|YOUR\s+IMPLEMENTATION\s+HERE|IMPLEMENT\s+HERE"
               r"|COMPLETE\s+THE\s+CODE|WRITE\s+YOUR\s+CODE|FILL\s+(IN\s+)?THE\s+BLANKS?"
               r"|구현\s*하세요|작성\s*하세요|채우세요|채워\s*넣)")
_MARK_WORD = re.compile(_MARK_WORDS, re.I)
_MARK_C = re.compile(r"(//|/\*|^\s*\*).*" + _MARK_WORDS, re.I)
_NIE_C = re.compile(r"\bUnsupportedOperationException\b|\btodo!\s*\(|\bunimplemented!\s*\("
                    r"|\b(throw|panic|assert)\b.*(not\s+(yet\s+)?implemented|unimplemented|\bTODO\b|구현)", re.I)
_DOC_MARK = re.compile(r"\bTODO\b|\bFIXME\b|YOUR\s+CODE|YOUR\s+IMPLEMENTATION|구현\s*하세요|작성\s*하세요|채우세요", re.I)


@dataclass
class TodoSite:
    start: int
    end: int
    kind: str          # region | marker | stub
    where: str         # 감싸는 함수/클래스 이름 (없으면 "module code")

    def as_dict(self) -> dict:
        return {"start": self.start, "end": self.end, "kind": self.kind, "where": self.where}


def _code_lines(src: Source) -> set[int]:
    """코드로 볼 줄 번호: 코드 구역의 내용 줄 (ipynb면 코드 셀 본문만)."""
    return src.code_lines()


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


_DEF_LINE = re.compile(r"^(\s*)(?:async\s+def|def|class)\s+([A-Za-z_]\w*)")


def _indent_def_spans(lines: list[str], s: int, e: int) -> list[tuple[int, int, str]]:
    """문법 오류 블록용(과제 뼈대의 `elif ...:` 아래가 주석뿐인 경우 등): def/class 줄부터
    그보다 깊게 들여쓴 줄(빈 줄·주석 포함)이 이어지는 데까지를 범위로 본다."""
    out: list[tuple[int, int, str]] = []
    stack: list[tuple[int, str]] = []   # (들여쓰기, 한정 이름) — 중첩 이름용
    for ln in range(s, e + 1):
        m = _DEF_LINE.match(lines[ln - 1])
        if not m:
            continue
        ind = len(m.group(1).expandtabs())
        while stack and stack[-1][0] >= ind:
            stack.pop()
        name = (stack[-1][1] + "." if stack else "") + m.group(2)
        end, j = ln, ln + 1
        while j <= e:
            t = lines[j - 1]
            if t.strip():
                if len(t.expandtabs()) - len(t.expandtabs().lstrip()) <= ind:
                    break
                end = j
            j += 1
        out.append((ln, end, name))
        stack.append((ind, name))
    return out


def _lang_blocks(src: Source) -> list[tuple[int, int, str]]:
    return [(s, e, src.lang_at(s)) for s, e in src.code_blocks()]


def _other_defs(src: Source, s: int, e: int, lang: str) -> tuple[list[LG.DefNode], set[int] | None]:
    """다른 언어 블록의 정의 노드와 주석 줄 (파서가 없거나 깨졌으면 중괄호 대체, 주석 줄은 None)."""
    tree = LG.parse(lang, "\n".join(src.lines[s - 1:e]))
    if tree is None or LG.error_ratio(tree, e - s + 1) > 0.3:
        return [LG.DefNode(a, b, nm, "class" if k == "class" else "function") for a, b, nm, k, _ in LG.brace_spans(src.lines, s, e)], None
    return LG.def_nodes(lang, tree, s), LG.comment_lines(tree, s)


def _def_spans(src: Source) -> list[tuple[int, int, str]]:
    """모든 함수·클래스의 (시작, 끝, 한정 이름). 셀/파일 단위로 ast를 돌리고, 문법 오류 블록은 들여쓰기로 찾음."""
    out: list[tuple[int, int, str]] = []
    for s, e, lang in _lang_blocks(src):
        if lang != "python":
            out.extend((d.start, d.end, d.name) for d in _other_defs(src, s, e, lang)[0])
            continue
        try:
            tree = ast.parse("\n".join(src.lines[s - 1:e]))
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            out.extend(_indent_def_spans(src.lines, s, e))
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


def _is_ctor(d: LG.DefNode) -> bool:
    short = d.short.split("::")[-1].split(".")[-1]
    return short in ("constructor", "__init__") or short.startswith("~") or (bool(d.owner) and short == d.owner.split("::")[-1])


def _other_stubs(src: Source, s: int, e: int, lang: str) -> list[tuple[int, int, str]]:
    """다른 언어의 빈 함수: 본문이 비었거나(주석만 있어도) 미구현 표시(throw/panic/todo!)뿐인 함수.
    생성자·소멸자는 빈 본문이 정상이라 제외. C/C++의 완전히 빈 `{}`는 주석이 있을 때만 (빈 콜백이 흔함)."""
    defs, _ = _other_defs(src, s, e, lang)
    out: list[tuple[int, int, str]] = []
    for d in defs:
        if d.kind not in ("function", "method") or d.body is None:
            continue
        kids = [c for c in d.body.named_children if c.type not in LG.COMMENT_TYPES]
        has_comment = any(c.type in LG.COMMENT_TYPES for c in d.body.named_children)
        if kids:
            if all(_NIE_C.search(LG._text(c)) for c in kids):
                out.append((d.start, d.end, d.name))
            continue
        if _is_ctor(d):
            continue
        if lang in ("c", "cpp") and not has_comment:
            continue
        out.append((d.start, d.end, d.name))
    return out


def _stub_functions(src: Source, code: set[int]) -> list[tuple[int, int, str]]:
    """본문이 비어 있는(pass/.../docstring/NotImplementedError) 함수. ast로 찾되, 실패한 영역은 건너뜀."""
    out: list[tuple[int, int, str]] = []
    for s, e, lang in _lang_blocks(src):
        if lang != "python":
            out.extend(_other_stubs(src, s, e, lang))
            continue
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
            # 하위 클래스가 재정의할 추상 메서드는 과제가 아니다 (CAS3201_assn1_skeleton `LinearClassifier.loss`:
            # docstring "Subclasses will override this." + pass). docstring에 TODO 표시가 있으면 과제로 본다.
            doc = node.body[0].value.value if has_doc else ""
            abstract = any(isinstance(d, ast.Name) and d.id == "abstractmethod"
                           or isinstance(d, ast.Attribute) and d.attr == "abstractmethod" for d in node.decorator_list) \
                or (bool(_ABSTRACT_DOC.search(doc)) and not _DOC_MARK.search(doc))
            # 본문이 비었거나(pass/.../NotImplementedError) docstring뿐인 함수
            if abstract:
                continue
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

    # 다른 언어: 주석 줄(표시는 주석 안에서만)과 정의 시작 줄
    other: dict[int, tuple[set[int] | None, dict[int, tuple[int, int, str]]]] = {}
    skip_comment: set[int] = set()   # 클래스 위·파일 머리 주석 (과제 안내문: 실제 TODO는 안쪽 메서드에서 따로 잡힘)
    for s, e, lang in _lang_blocks(src):
        if lang != "python":
            defs, cl = _other_defs(src, s, e, lang)
            starts = {d.start: (d.start, d.end, d.name) for d in defs if d.kind in ("function", "method")}
            cstarts = {d.start for d in defs if d.kind == "class"}
            for ln in range(s, e + 1):
                other[ln] = (cl, starts)
            run: list[int] = []      # 이어진 주석 줄 묶음
            seen_code = False
            for ln in range(s, e + 1):
                t = lines[ln - 1].strip()
                is_c = (cl is not None and ln in cl) or t.startswith(("//", "/*", "*", "#[", "@"))
                if is_c or (not t and run):
                    if is_c:
                        run.append(ln)
                    continue
                if not t:
                    continue
                if run and (not seen_code or ln in cstarts):
                    skip_comment.update(run)
                run, seen_code = [], True

    # 1) START/END 구역
    i = 1
    while i <= src.n_lines:
        # 다른 언어: 파일 머리·클래스 위 안내문 속 "START OF YOUR CODE" 문구는 구역이 아님
        if i in code and i not in skip_comment and _REGION_START.search(lines[i - 1]):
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

    def is_mark(ln: int) -> bool:
        t = lines[ln - 1]
        if ln not in other:
            return bool(_MARK.search(t) or _NIE.search(t))
        cl = other[ln][0]
        word = _MARK_WORD.search(t) if cl is not None and ln in cl else _MARK_C.search(t)
        return bool(word or _NIE_C.search(t))

    def def_below(ln: int) -> tuple[int, int, str] | None:
        """주석 줄 ln 바로 아래(주석·빈 줄·어노테이션 건너뜀)에서 시작하는 함수 (다른 언어만)."""
        if ln not in other:
            return None
        cl, starts = other[ln]
        j = ln
        while j <= src.n_lines and j in other:
            if j in starts and j != ln:
                return starts[j]
            t = lines[j - 1].strip()
            if j != ln and t and not (cl is not None and j in cl) and not t.startswith(("//", "/*", "*", "@", "#[")):
                return starts.get(j)
            j += 1
        return None

    # 3) 주석 표시 / NotImplementedError — 감싸는 청크(함수) 단위로 묶음
    for ln in sorted(code):
        if ln in taken:
            continue
        if not is_mark(ln):
            continue
        below = def_below(ln)
        if ln in skip_comment and not below and not _NIE_C.search(lines[ln - 1]):
            continue
        ch = _enclosing(src.chunks, ln)
        fn = _innermost_span(spans, ln)
        if below and not (fn and fn[0] <= ln and fn[2] == below[2]):
            # 다른 언어: 함수 위 주석의 표시 (`// TODO: 평균을 구하세요` + 다음 줄 메서드) → 그 함수
            s, e, where = ln, below[1], below[2]
        elif ch and ch.kind in ("function", "method") and ch.end - ch.start < 120:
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


def find_questions(src: Source) -> list[TodoSite]:
    """2단계: 글 문서(지시문)의 문제 하나하나를 과제 위치로 (kind="question", where="문제 N").
    코드 문서에 TODO가 있으면 쓰지 않는다 — 그때 지시문의 번호 목록은 보통 코드 TODO를 설명하는 글이다 (extract_concepts)."""
    out: list[TodoSite] = []
    for d in src.documents:
        if d.kind != "text":
            continue
        for sg in d.segments:
            if sg.type == "text" and sg.subtype == "problem":
                out.append(TodoSite(sg.start, sg.end, "question", sg.label))
    return out

