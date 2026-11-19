"""[1] 검증 · [2] 파싱 · [3] 청크 — 입력은 .py / .ipynb와 다른 코드 언어 파일 (운영.md §2.2, §2.3, 1단계: langs.py).

어떤 바이트열이 들어와도 예외 없이 `Source`를 돌려주거나 `IngestError(code)`를 던진다.
"""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import PurePath

from ..config import settings
from . import langs as LG

MAX_LINE_CHARS = 2000
TRUNC_MARK = " …[줄이 너무 길어 잘림]"
MAX_CHUNK_LINES = 200
WINDOW_LINES = 150
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class IngestError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Chunk:
    kind: str      # function | class | method | module | markdown | window
    name: str
    start: int     # 1-based, inclusive
    end: int


@dataclass
class Segment:
    """문서 안의 한 구역. 줄 번호는 Source 전체의 전역 번호(1부터, 양 끝 포함)."""
    type: str                  # code | text
    start: int                 # 머리줄이 있으면 머리줄 포함 (ipynb `# %% [cell N: ...]`)
    end: int
    label: str = ""            # "cell 3", "p.4", "문제 1" …
    index: int | None = None   # ipynb 셀 번호
    head: bool = False         # start 줄이 머리줄인지 (내용은 start+1부터)
    subtype: str = ""          # 원래 형식의 구역 종류 (ipynb: code | markdown | raw)

    @property
    def body_start(self) -> int:
        return self.start + 1 if self.head else self.start

    def as_dict(self) -> dict:
        return {"type": self.type, "start": self.start, "end": self.end, "label": self.label, "index": self.index,
                "head": self.head, "subtype": self.subtype}

    @classmethod
    def from_dict(cls, d: dict) -> "Segment":
        return cls(d["type"], d["start"], d["end"], d.get("label", ""), d.get("index"), bool(d.get("head")),
                   d.get("subtype", ""))


@dataclass
class Document:
    """입력 파일 하나(또는 붙여넣은 글 하나). kind: code(코드 파일 · 노트북) | text(지시문 · PDF)."""
    id: str
    name: str
    kind: str
    lang: str | None           # python, java … (text면 None)
    start: int
    end: int
    segments: list[Segment] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind, "lang": self.lang, "start": self.start,
                "end": self.end, "segments": [s.as_dict() for s in self.segments]}

    @classmethod
    def from_dict(cls, d: dict) -> "Document":
        return cls(d["id"], d["name"], d["kind"], d.get("lang"), d["start"], d["end"],
                   [Segment.from_dict(s) for s in d.get("segments") or []])


def build_documents(filename: str, kind: str, cells: list[dict] | None, n_lines: int) -> list[Document]:
    """지금 입력(코드 파일 · .ipynb 한 개)을 문서 리스트로. 코드 파일은 코드 구역 1개, .ipynb는 셀마다 구역 1개.
    kind: py | ipynb | code(파이썬 밖의 언어. 언어는 파일 이름의 확장자로 정함)"""
    if kind == "ipynb" and cells:
        segs = [Segment("code" if c["type"] == "code" else "text", c["start"], c["end"], f"cell {c['index']}",
                        c["index"], True, c["type"]) for c in cells]
    else:
        segs = [Segment("code", 1, n_lines, "", None, False, "code")]
    lang = "python" if kind in ("py", "ipynb") else (LG.lang_of_filename(filename) or "python")
    return [Document("d1", filename, "code", lang, 1, n_lines, segs)]


@dataclass
class Source:
    """원문 = 문서 리스트 + 모든 문서를 이은 전역 줄. 줄 번호(L0001|, 개념·루브릭 [s, e])는 전역 번호.

    kind·cells는 예전 형식(.py | .ipynb 한 파일)과의 호환용이다. 새 코드는 documents와 아래 헬퍼를 쓴다.
    """
    filename: str
    kind: str                      # py | ipynb (호환용)
    lines: list[str]
    cells: list[dict] | None = None   # [{index, type, start, end}] (ipynb, 호환용)
    chunks: list[Chunk] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    documents: list[Document] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.documents:
            self.documents = build_documents(self.filename, self.kind, self.cells, len(self.lines))

    @property
    def n_lines(self) -> int:
        return len(self.lines)

    @property
    def segments(self) -> list[Segment]:
        return [s for d in self.documents for s in d.segments]

    def segment_of(self, ln: int) -> Segment | None:
        """ln을 담은 구역 (머리줄 포함). 셀 사이 빈 줄이면 None."""
        return next((s for s in self.segments if s.start <= ln <= s.end), None)

    def document_of(self, ln: int) -> Document | None:
        return next((d for d in self.documents if d.start <= ln <= d.end), None)

    @property
    def lang(self) -> str:
        """첫 코드 문서의 언어 (프롬프트·문법 검사용). 코드 문서가 없으면 python."""
        return next((d.lang for d in self.documents if d.kind == "code" and d.lang), "python")

    def lang_at(self, ln: int) -> str:
        d = self.document_of(ln)
        return (d.lang if d and d.lang else None) or self.lang

    def code_blocks(self) -> list[tuple[int, int]]:
        """코드 구역의 내용 범위 (머리줄 제외, 빈 구역 제외). ast·TODO 탐지 단위."""
        return [(s.body_start, s.end) for s in self.segments if s.type == "code" and s.body_start <= s.end]

    def code_lines(self) -> set[int]:
        out: set[int] = set()
        for s, e in self.code_blocks():
            out.update(range(s, e + 1))
        return out

    def is_code(self, ln: int) -> bool:
        seg = self.segment_of(ln)
        return bool(seg and seg.type == "code" and ln >= seg.body_start)

    def numbered(self, start: int = 1, end: int | None = None) -> str:
        """LLM 입력용 `L0001| ...` 형식."""
        end = min(end or self.n_lines, self.n_lines)
        width = max(4, len(str(self.n_lines)))
        return "\n".join(f"L{i:0{width}d}| {self.lines[i - 1]}" for i in range(max(1, start), end + 1))

    def text(self, start: int, end: int) -> str:
        return "\n".join(self.lines[max(1, start) - 1:min(end, self.n_lines)])


# ---------------------------------------------------------------- [1] 검증 + 디코딩

def _decode(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    text = raw.decode("utf-8", errors="replace")
    if text.count("�") / max(1, len(text)) < 0.01:
        return text
    raise IngestError("E_DECODE", "파일 인코딩을 해석할 수 없습니다 (UTF-8/CP949 아님).")


def _looks_binary(raw: bytes) -> bool:
    head = raw[:8192]
    if not head:
        return False
    if b"\x00" in head:
        return True
    ctrl = sum(1 for b in head if b < 9 or (13 < b < 32))
    return ctrl / len(head) > 0.05


SUPPORTED_NOTE = ".py, .ipynb, .java, .c, .h, .cpp, .js, .ts, .go, .rs 등"


def detect_kind(filename: str | None, raw: bytes) -> str:
    if filename:
        ext = PurePath(filename).suffix.lower()
        if ext == ".py":
            return "py"
        if ext == ".ipynb":
            return "ipynb"
        if ext in LG.EXT_LANG:
            return "code"
        raise IngestError("E_UNSUPPORTED_TYPE", f"지원하지 않는 형식입니다: '{ext or filename}'. 현재는 {SUPPORTED_NOTE}를 받습니다.")
    # 붙여넣기: ipynb JSON이면 ipynb
    s = raw.lstrip()[:1]
    if s == b"{":
        try:
            obj = json.loads(_decode(raw))
            if isinstance(obj, dict) and ("cells" in obj or "worksheets" in obj):
                return "ipynb"
        except Exception:
            pass
    return "py"


def validate(raw: bytes, filename: str | None, pasted: bool) -> tuple[str, str]:
    """→ (kind, decoded_text). 실패 시 IngestError."""
    kind = detect_kind(filename, raw)
    limit = settings.max_ipynb_bytes if kind == "ipynb" else settings.max_py_bytes
    if len(raw) > limit:
        raise IngestError("E_TOO_LARGE", f"파일이 너무 큽니다 ({len(raw) / 1e6:.1f} MB > {limit / 1e6:.0f} MB).")
    if not raw.strip():
        raise IngestError("E_EMPTY", "내용이 비어 있습니다.")
    if _looks_binary(raw):
        raise IngestError("E_BINARY", "텍스트 파일이 아닙니다.")
    text = _decode(raw)
    if pasted and len(text) > settings.max_paste_chars:
        raise IngestError("E_TOO_LARGE", f"붙여넣은 내용이 너무 깁니다 ({len(text):,}자 > {settings.max_paste_chars:,}자).")
    if not text.strip():
        raise IngestError("E_EMPTY", "내용이 비어 있습니다.")
    return kind, text


# ---------------------------------------------------------------- [2] 파싱

def _clean_line(line: str) -> str:
    line = _CTRL.sub("", line.expandtabs(4)).rstrip()
    if len(line) > MAX_LINE_CHARS:
        line = line[:MAX_LINE_CHARS] + TRUNC_MARK
    return line


def _split_lines(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [_clean_line(x) for x in text.split("\n")]


def _trim_trailing_blank(lines: list[str]) -> list[str]:
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def _cell_source(cell: dict, v3: bool) -> str:
    src = cell.get("input" if v3 and cell.get("cell_type") == "code" else "source", "")
    if src is None:
        return ""
    if isinstance(src, list):
        return "".join(str(s) for s in src)
    return str(src)


def parse_ipynb(text: str) -> tuple[list[str], list[dict]]:
    try:
        nb = json.loads(text)
    except Exception as e:
        raise IngestError("E_IPYNB_INVALID", f"ipynb JSON을 읽을 수 없습니다: {str(e)[:120]}")
    if not isinstance(nb, dict):
        raise IngestError("E_IPYNB_INVALID", "ipynb 최상위가 객체가 아닙니다.")
    v3 = "cells" not in nb and "worksheets" in nb
    if v3:
        ws = nb.get("worksheets") or [{}]
        cells = (ws[0] or {}).get("cells", []) if isinstance(ws, list) and ws else []
    else:
        cells = nb.get("cells", [])
    if not isinstance(cells, list):
        raise IngestError("E_IPYNB_INVALID", "ipynb에 cells 목록이 없습니다.")

    lines: list[str] = []
    cell_map: list[dict] = []
    for i, cell in enumerate(cells):
        if not isinstance(cell, dict):
            continue
        ctype = str(cell.get("cell_type", "code"))
        if ctype == "heading":  # nbformat 3
            ctype = "markdown"
        if ctype not in ("code", "markdown", "raw"):
            ctype = "raw"
        body = _trim_trailing_blank(_split_lines(_cell_source(cell, v3)))
        if not any(x.strip() for x in body):
            continue
        start = len(lines) + 1
        lines.append(f"# %% [cell {i + 1}: {ctype}]")
        lines.extend(body)
        cell_map.append({"index": i + 1, "type": ctype, "start": start, "end": len(lines)})
        lines.append("")  # 셀 사이 빈 줄
    lines = _trim_trailing_blank(lines)
    if not cell_map:
        raise IngestError("E_EMPTY", "노트북에 내용이 있는 셀이 없습니다.")
    return lines, cell_map


# ---------------------------------------------------------------- [3] 청크

_C_COMMENT = ("//", "/*", "*", "#[", "#![", "@")


def _attach_leading_comments_c(lines: list[str], start: int, floor: int) -> int:
    """중괄호 언어: 정의 바로 위의 주석(`//`, `/** ... */`, Rust `#[...]`, Java 어노테이션)을 붙인다."""
    s = start
    while s - 1 > floor and lines[s - 2].lstrip().startswith(_C_COMMENT):
        s -= 1
    return s


def _ts_chunks(lines: list[str], lang: str, offset: int, last: int) -> list[Chunk] | None:
    """lines[offset..last]를 tree-sitter로 나눈다. 파서가 없거나 ERROR 줄이 30%를 넘으면 None."""
    text = "\n".join(lines[offset - 1:last])
    tree = LG.parse(lang, text)
    if tree is None or LG.error_ratio(tree, last - offset + 1) > 0.3:
        return None
    out: list[Chunk] = []
    pending: list[tuple[int, int]] = []

    def flush() -> None:
        if pending:
            s, e = pending[0][0], pending[-1][1]
            if not (out and out[-1].start <= s and e <= out[-1].end):
                out.append(Chunk("module", "module code", s, e))
            pending.clear()

    floor = offset - 1
    for it in LG.top_items(lang, tree, offset):
        if it.kind == "module":
            if pending and it.start - pending[-1][1] > 3:
                flush()
            pending.append((it.start, it.end))
            floor = max(floor, it.end)
            continue
        flush()
        s = _attach_leading_comments_c(lines, it.start, floor)
        if out and s <= out[-1].end:   # 한 줄에 정의가 여러 개(압축된 코드): 앞 청크에 합침
            out[-1] = Chunk("module", "module code", out[-1].start, max(out[-1].end, it.end))
            floor = max(floor, it.end)
            continue
        kind = "class" if it.kind == "class" else "function"
        if kind == "class" and it.end - s + 1 > MAX_CHUNK_LINES:
            out.append(Chunk("class", it.name, s, s))
            fl = s
            for m in LG.class_members(lang, it, offset):
                ss = _attach_leading_comments_c(lines, m.start, fl)
                out.append(Chunk("method", m.name, ss, m.end))
                fl = m.end
        else:
            out.append(Chunk(kind, it.name, s, it.end))
        floor = max(floor, it.end)
    flush()
    return out


def _brace_chunks(lines: list[str], offset: int, last: int) -> list[Chunk]:
    """파서가 없거나 크게 깨진 중괄호 언어: 깊이 0의 중괄호 블록마다 청크, 사이는 모듈 코드."""
    out: list[Chunk] = []
    cur = offset
    for s, e, name, kind, depth in LG.brace_spans(lines, offset, last):
        if depth != 0 or s < cur:
            continue
        s2 = _attach_leading_comments_c(lines, s, cur - 1)
        if s2 > cur and any(x.strip() for x in lines[cur - 1:s2 - 1]):
            out.append(Chunk("module", "module code", cur, s2 - 1))
        out.append(Chunk(kind, name, s2, e))
        cur = e + 1
    if cur <= last and any(x.strip() for x in lines[cur - 1:last]):
        out.append(Chunk("module", "module code", cur, last))
    return out


def _attach_leading_comments(lines: list[str], start: int, floor: int) -> int:
    """def/class 바로 위 주석(# TODO 등)을 청크에 붙인다."""
    s = start
    while s - 1 > floor and lines[s - 2].lstrip().startswith("#") and not lines[s - 2].startswith("# %% [cell"):
        s -= 1
    return s


def _ast_chunks(lines: list[str], offset: int, last: int) -> list[Chunk] | None:
    """lines[offset..last] (1-based) 범위를 ast로 나눈다. 문법 오류면 None."""
    code = "\n".join(lines[offset - 1:last])
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    out: list[Chunk] = []
    pending: list[tuple[int, int]] = []

    def flush() -> None:
        if pending:
            out.append(Chunk("module", "module code", pending[0][0], pending[-1][1]))
            pending.clear()

    floor = offset - 1
    for node in tree.body:
        s = getattr(node, "lineno", 1) + offset - 1
        decos = getattr(node, "decorator_list", [])
        if decos:
            s = min(s, min(d.lineno for d in decos) + offset - 1)
        e = (getattr(node, "end_lineno", None) or getattr(node, "lineno", 1)) + offset - 1
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            flush()
            s = _attach_leading_comments(lines, s, floor)
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            if kind == "class" and e - s + 1 > MAX_CHUNK_LINES:
                out.append(Chunk("class", node.name, s, s))
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        ss = sub.lineno + offset - 1
                        if sub.decorator_list:
                            ss = min(ss, min(d.lineno for d in sub.decorator_list) + offset - 1)
                        ss = _attach_leading_comments(lines, ss, s)
                        out.append(Chunk("method", f"{node.name}.{sub.name}", ss, sub.end_lineno + offset - 1))
            else:
                out.append(Chunk(kind, node.name, s, e))
            floor = e
        else:
            if pending and s - pending[-1][1] > 3:
                flush()
            pending.append((s, e))
            floor = e
    flush()
    return out


_TOP_DEF = re.compile(r"^(async\s+def|def|class)\s+([A-Za-z_]\w*)|^@")


def _indent_chunks(lines: list[str], offset: int, last: int) -> list[Chunk]:
    """문법 오류 코드용: 들여쓰기 0의 def/class/@ 줄에서 끊는다."""
    out: list[Chunk] = []
    cur_start, cur_name, cur_kind = offset, "module code", "module"
    for ln in range(offset, last + 1):
        m = _TOP_DEF.match(lines[ln - 1])
        if not m:
            continue
        prev_is_deco = ln > offset and lines[ln - 2].startswith("@")
        if ln != cur_start and not prev_is_deco:
            if any(x.strip() for x in lines[cur_start - 1:ln - 1]):
                out.append(Chunk(cur_kind, cur_name, cur_start, ln - 1))
            cur_start, cur_name, cur_kind = ln, "module code", "module"
        if m.group(2):
            cur_name = m.group(2)
            cur_kind = "class" if m.group(1) == "class" else "function"
    if any(x.strip() for x in lines[cur_start - 1:last]):
        out.append(Chunk(cur_kind, cur_name, cur_start, last))
    return out


def _split_big(chunks: list[Chunk]) -> list[Chunk]:
    out: list[Chunk] = []
    for c in chunks:
        if c.end - c.start + 1 <= MAX_CHUNK_LINES:
            out.append(c)
            continue
        s, part = c.start, 1
        while s <= c.end:
            e = min(c.end, s + WINDOW_LINES - 1)
            out.append(Chunk("window", f"{c.name} (part {part})", s, e))
            s, part = e + 1, part + 1
    return out


def _trim_chunk(lines: list[str], c: Chunk) -> Chunk | None:
    s, e = c.start, c.end
    while s <= e and not lines[s - 1].strip():
        s += 1
    while e >= s and not lines[e - 1].strip():
        e -= 1
    return Chunk(c.kind, c.name, s, e) if s <= e else None


def chunk(source: Source) -> list[Chunk]:
    lines = source.lines
    raw: list[Chunk] = []
    for seg in source.segments:
        body_s, body_e = seg.body_start, seg.end
        if body_s > body_e:
            continue
        if seg.head:   # 노트북 셀: 셀마다 따로 나누고 첫 청크에 셀 머리줄 포함
            if seg.subtype == "markdown":
                heading = next((x.lstrip("# ").strip() for x in lines[body_s - 1:body_e] if x.strip()), "markdown")
                raw.append(Chunk("markdown", heading[:80], seg.start, body_e))
                continue
            # raw 셀도 코드처럼 나눈다 (예전 동작 유지. TODO 탐지에서는 코드로 보지 않음)
            parts = _ast_chunks(lines, body_s, body_e) or _indent_chunks(lines, body_s, body_e)
            if parts:
                parts[0] = Chunk(parts[0].kind, parts[0].name, seg.start, parts[0].end)
            raw.extend(parts)
        elif (lang := source.lang_at(body_s)) != "python":   # 1단계: 다른 코드 언어
            parts = _ts_chunks(lines, lang, body_s, body_e)
            if parts is None:
                source.meta["syntax_error"] = not any(x.endswith(TRUNC_MARK) for x in lines[body_s - 1:body_e]) \
                    and LG.has_parser(lang)
                parts = _brace_chunks(lines, body_s, body_e)
            raw.extend(parts)
        else:          # 코드 파일 하나
            parts = _ast_chunks(lines, body_s, body_e)
            if parts is None:
                # 긴 줄을 잘라서 생긴 문법 오류는 원본 문법 오류로 보지 않음
                source.meta["syntax_error"] = not any(x.endswith(TRUNC_MARK) for x in lines[body_s - 1:body_e])
                parts = _indent_chunks(lines, body_s, body_e)
            raw.extend(parts)
    out = [c2 for c in _split_big(raw) if (c2 := _trim_chunk(lines, c))]
    if not out and lines:
        out = [Chunk("window", "whole file", 1, len(lines))]
    return out


# ---------------------------------------------------------------- 진입점

def ingest(raw: bytes, filename: str | None, pasted: bool = False) -> Source:
    kind, text = validate(raw, filename, pasted)
    name = filename or ("pasted.ipynb" if kind == "ipynb" else "pasted.py")
    if not filename and kind == "py":   # 붙여넣기: 파이썬으로 파싱되지 않으면 언어를 추측
        g = LG.guess_lang(text)
        if g != "python":
            kind, name = "code", "pasted" + LG.LANGS[g].exts[0]
    cells = None
    if kind == "ipynb":
        lines, cells = parse_ipynb(text)
    else:
        lines = _trim_trailing_blank(_split_lines(text))
    if not any(x.strip() for x in lines):
        raise IngestError("E_EMPTY", "내용이 비어 있습니다.")
    src = Source(filename=PurePath(name).name, kind=kind, lines=lines, cells=cells)
    src.chunks = chunk(src)
    src.meta["n_lines"] = len(lines)
    src.meta["n_chunks"] = len(src.chunks)
    return src
