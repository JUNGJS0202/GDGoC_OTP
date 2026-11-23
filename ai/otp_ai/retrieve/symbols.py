"""v3-3 symbol·호출 관계 (메인 2, 코드 과제).

색인: 정의(함수·메서드·클래스 — Python은 ast, C·C++·Java·JS·TS·Go·Rust는 tree-sitter(langs.def_nodes),
파서가 없으면 정규식) + C 매크로·구조체·typedef·전역, 어셈블리 레이블, Makefile 타깃. 호출·사용은 정규식(`name(` 와 이름 언급).
탐색: 질의·근거 줄 안의 이름 → 그 정의(거리 0) → 정의가 부르는 것·그것을 부르는 것(거리 1~2). 가까운 순.
"""
from __future__ import annotations

import ast
import re
from collections import defaultdict

from ..ingest import langs as LG
from ..ingest.source import Source
from .pieces import Piece

_IDENT = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\b")
_CALL = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "defined", "else", "case", "catch", "elif", "and", "or", "not", "in", "is",
            "print", "printf", "len", "range", "int", "str", "float", "list", "dict", "set", "tuple", "super", "new", "typeof", "assert",
            "void", "char", "struct", "unsigned", "const", "static", "volatile", "self", "this", "true", "false", "null", "None", "True",
            "False", "def", "class", "import", "from", "with", "as", "lambda", "yield", "await", "async", "func", "fn", "let", "var"}
_C_DEFS = [re.compile(r"^\s*#\s*define\s+([A-Za-z_]\w*)"), re.compile(r"^\s*(?:typedef\s+)?(?:struct|union|enum)\s+([A-Za-z_]\w*)\s*\{"),
           re.compile(r"^\s*}\s*([A-Za-z_]\w*)\s*;"), re.compile(r"^\s*typedef\s+[^;{(]*?\b([A-Za-z_]\w*)\s*;"),
           re.compile(r"^(?:static\s+|extern\s+)?[A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*(?:=[^=].*)?;\s*$")]
_C_FUNC = re.compile(r"^(?:static\s+|inline\s+|extern\s+)*[A-Za-z_][\w\s\*]*?\b([A-Za-z_]\w*)\s*\([^;]*\)\s*\{?\s*$")
_ASM_LABEL = re.compile(r"^([A-Za-z_.][\w.]*):")
_MAKE_TARGET = re.compile(r"^([A-Za-z0-9_.%/-]+)\s*:(?!=)")


def _py_defs(text: str, offset: int) -> list[tuple[str, int, int]] | None:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append((n.name, n.lineno + offset - 1, (n.end_lineno or n.lineno) + offset - 1))
    for n in tree.body:   # 모듈 수준 이름 (상수·표)
        if isinstance(n, (ast.Assign, ast.AnnAssign)):
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target]):
                if isinstance(t, ast.Name):
                    out.append((t.id, n.lineno + offset - 1, (n.end_lineno or n.lineno) + offset - 1))
    return out


def _regex_defs(lines: list[str], offset: int, path: str) -> list[tuple[str, int, int]]:
    out = []
    low = path.lower()
    is_make = low.endswith(("makefile", ".mk")) or low.split("/")[-1] == "makefile"
    is_asm = low.endswith((".s", ".asm"))
    for i, ln in enumerate(lines):
        g = i + offset
        if is_make:
            m = _MAKE_TARGET.match(ln)
            if m and not ln.startswith("\t"):
                out.append((m.group(1), g, g))
            continue
        if is_asm:
            m = _ASM_LABEL.match(ln)
            if m:
                out.append((m.group(1), g, g))
            continue
        for rx in _C_DEFS:
            m = rx.match(ln)
            if m and m.group(1) not in KEYWORDS:
                out.append((m.group(1), g, g))
                break
        else:
            m = _C_FUNC.match(ln)
            if m and m.group(1) not in KEYWORDS and not ln.lstrip().startswith(("return", "else", "if", "while", "for")):
                out.append((m.group(1), g, g))
    return out


class SymbolIndex:
    """defs[name] = [(piece id, 정의 줄)], calls[piece] = 부르는 이름, mentions[piece] = 쓰는 이름 전체."""

    def __init__(self) -> None:
        self.defs: dict[str, list[tuple[int, int]]] = defaultdict(list)
        self.piece_defs: dict[int, set[str]] = defaultdict(set)
        self.calls: dict[int, set[str]] = defaultdict(set)
        self.mentions: dict[int, set[str]] = defaultdict(set)
        self.callers: dict[str, set[int]] = defaultdict(set)
        self.method = ""

    @classmethod
    def build(cls, src: Source, pieces: list[Piece]) -> "SymbolIndex":
        idx = cls()
        by_line: dict[int, int] = {}
        for p in pieces:
            for ln in range(p.start, p.end + 1):
                by_line[ln] = p.id
        used = set()
        for d in src.documents:
            lines = src.lines[d.start - 1:d.end]
            path = getattr(d, "shown", None) or d.name
            defs: list[tuple[str, int, int]] | None = None
            if d.kind == "code" and d.lang == "python":
                defs = _py_defs("\n".join(lines), d.start)
                used.add("ast")
            elif d.kind == "code" and d.lang and LG.has_parser(d.lang):
                tree = LG.parse(d.lang, "\n".join(lines))
                if tree is not None:
                    defs = [(n.short or n.name.split(".")[-1].split("::")[-1], n.start, n.end) for n in LG.def_nodes(d.lang, tree, d.start)]
                    used.add("tree-sitter")
            low = path.lower()
            plain_code = d.kind == "text" and (low.endswith((".mk", ".s", ".asm", ".ld")) or low.split("/")[-1] == "makefile")
            # 정규식 정의: C·C++(매크로·구조체·typedef·전역 — tree-sitter 함수 정의를 보탬), 어셈블리 레이블, Makefile 타깃.
            # 글 문서(지시문 PDF 등)와 다른 언어(tree-sitter·ast만)에서는 찾지 않음
            extra = _regex_defs(lines, d.start, path) if (d.kind == "code" and d.lang in ("c", "cpp", None)) or plain_code else []
            if defs is None and extra:
                used.add("regex")
            names_seen = set()
            for name, s, _e in (defs or []) + extra:
                pid = by_line.get(s)
                if pid is None or (name, s) in names_seen:
                    continue
                names_seen.add((name, s))
                idx.defs[name].append((pid, s))
                idx.piece_defs[pid].add(name)
        for p in pieces:
            if p.kind != "code" and not p.path.lower().endswith(("makefile", ".s")):
                continue
            body = src.text(p.start, p.end)
            idx.calls[p.id] = {m for m in _CALL.findall(body) if m not in KEYWORDS} - idx.piece_defs[p.id]
            idx.mentions[p.id] = {m for m in _IDENT.findall(body) if m not in KEYWORDS and m in idx.defs}
            for n in idx.calls[p.id]:
                idx.callers[n].add(p.id)
        idx.method = "+".join(sorted(used)) or "none"
        return idx

    def common(self, name: str) -> bool:
        """너무 흔한 이름(uint·size_t·self 같은 타입·도우미): 조각 10% 넘게(최소 20개)에서 쓰이면 따라가지 않음."""
        n = len(self.callers.get(name, ())) + sum(1 for m in self.mentions.values() if name in m)
        return n > max(20, 0.1 * max(1, len(self.mentions)))

    def names_in(self, text: str) -> list[str]:
        """글 안의 이름 중 정의가 있는 것 (나온 순서, 흔한 이름 제외)."""
        return list(dict.fromkeys(m for m in _IDENT.findall(text or "") if m in self.defs and m not in KEYWORDS and not self.common(m)))

    def search(self, names: list[str], seed_pieces: set[int] | None = None, k: int = 50, hops: int = 2) -> list[tuple[int, float]]:
        """이름들 → 정의 조각(거리 0), 그 정의가 부르는 것의 정의·그 이름을 부르는 조각(거리 1), 한 번 더(거리 2).
        점수 = 1/(1+거리) + 0.01·겹친 이름 수. seed_pieces(근거 줄 조각)는 결과에서 뺀다."""
        seed = seed_pieces or set()
        dist: dict[int, int] = {}
        hits: dict[int, int] = defaultdict(int)
        frontier = set(names)
        seen_names: set[str] = set()
        for h in range(hops + 1):
            nxt: set[str] = set()
            for n in frontier - seen_names:
                seen_names.add(n)
                if self.common(n):
                    continue
                for pid, _ in self.defs.get(n, ()):
                    hits[pid] += 1
                    if pid not in dist:
                        dist[pid] = h
                        if pid not in seed:   # 근거 조각(다른 함수가 같이 묶였을 수 있음)의 호출은 따라가지 않음 — 근거 줄의 이름은 이미 frontier에
                            nxt |= self.calls.get(pid, set())
                callers = self.callers.get(n, ())
                if len(callers) <= 12:   # 부르는 쪽 (거리 h+1): 근거 함수를 부르는 곳(예: trap의 페이지 폴트 분기) 등
                    for pid in callers:
                        hits[pid] += 1
                        dist.setdefault(pid, h + 1)
            frontier = nxt
        ranked = sorted(((pid, 1 / (1 + d) + 0.01 * hits[pid]) for pid, d in dist.items() if pid not in seed), key=lambda x: -x[1])
        return ranked[:k]

    def definition_pieces(self, names: list[str]) -> list[int]:
        """근거 줄 안 이름의 정의 조각 (순위와 상관없이 맨 앞에 넣을 것). 이름당 정의가 너무 많으면(흔한 이름) 뺌."""
        out = []
        for n in names:
            ds = self.defs.get(n, [])
            if 1 <= len(ds) <= 3 and not self.common(n):
                out += [pid for pid, _ in ds]
        return list(dict.fromkeys(out))
