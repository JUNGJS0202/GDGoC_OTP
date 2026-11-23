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
    path: str | None = None    # v3-2: 폴더·압축 안 상대 경로 (낱개 파일이면 None)

    def as_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind, "lang": self.lang, "start": self.start,
                "end": self.end, "segments": [s.as_dict() for s in self.segments], "path": self.path}

    @property
    def shown(self) -> str:
        return self.path or self.name

    @classmethod
    def from_dict(cls, d: dict) -> "Document":
        return cls(d["id"], d["name"], d["kind"], d.get("lang"), d["start"], d["end"],
                   [Segment.from_dict(s) for s in d.get("segments") or []], d.get("path"))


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


SUPPORTED_NOTE = ".py, .ipynb, .java, .c, .h, .cpp, .js, .ts, .go, .rs, .txt, .md, .tex, .pdf, .png, .jpg, .csv, .xlsx, .docx, .pptx 등"
TEXT_EXTS = (".txt", ".md")
DATA_EXTS = (".csv", ".tsv", ".xlsx")          # v2-0-3: 데이터 문서
OFFICE_EXTS = (".docx", ".pptx")              # v2-0-3: 글 문서 (그림은 받아쓰기)
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
MULTI_PATH_EXTS = TEXT_EXTS + (".tex", ".pdf") + IMAGE_EXTS + DATA_EXTS + OFFICE_EXTS   # ingest_many의 문서 경로로 가는 형식


def detect_kind(filename: str | None, raw: bytes) -> str:
    if filename:
        ext = PurePath(filename).suffix.lower()
        if ext == ".py":
            return "py"
        if ext == ".ipynb":
            return "ipynb"
        if ext in LG.EXT_LANG:
            return "code"
        if ext in TEXT_EXTS:   # 2단계: 지시문(글) 문서
            return "text"
        if ext == ".tex":      # v2-0-3: LaTeX 원문 (글 문서, 절 명령 → ##)
            return "tex"
        if ext in (".csv", ".tsv"):
            return "csv"
        if ext in (".xlsx", ".docx", ".pptx"):
            return ext[1:]
        if ext == ".xls":
            raise IngestError("E_UNSUPPORTED_TYPE", "옛 엑셀 형식(.xls)은 받지 않습니다. .xlsx나 .csv로 저장해서 올려 주세요.")
        if ext == ".pdf":      # 3단계: PDF (텍스트 레이어)
            return "pdf"
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):   # 4단계: 이미지 (받아쓰기)
            return "image"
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
    if kind in ("pdf", "image", "xlsx", "docx", "pptx"):   # 바이너리라 글자 검사·디코딩은 하지 않음 (pdf.py · images.py · office.py가 연다)
        limit = {"pdf": settings.max_pdf_bytes, "image": settings.max_image_bytes,
                 "xlsx": settings.max_data_bytes}.get(kind, settings.max_office_bytes)
        if len(raw) > limit:
            raise IngestError("E_TOO_LARGE", f"파일이 너무 큽니다 ({len(raw) / 1e6:.1f} MB > {limit / 1e6:.0f} MB).")
        if not raw.strip():
            raise IngestError("E_EMPTY", "내용이 비어 있습니다.")
        return kind, ""
    limit = settings.max_ipynb_bytes if kind == "ipynb" else settings.max_py_bytes
    if kind in ("text", "tex"):
        limit = settings.max_py_bytes
    if kind == "csv":
        limit = settings.max_data_bytes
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
        if body_s > body_e or seg.subtype == "doc_head":   # 문서 머리줄(여러 문서)은 청크가 아님
            continue
        if seg.type == "text" and not seg.head:            # 2단계: 지시문 문서의 구역 (문제 1, 안내 …)
            raw.append(Chunk("text", (seg.label or "text")[:80], seg.start, body_e))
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
    if kind in ("text", "pdf", "image", "tex", "csv", "xlsx", "docx", "pptx"):   # 글·PDF·이미지·데이터·오피스 문서 (ingest_many)
        return ingest_many([(filename, raw, pasted)])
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



# ---------------------------------------------------------------- 2단계: 지시문(글) 문서 · 여러 문서

TEXT_WRAP = 120          # 붙여 넣은 문단은 한 줄이 아주 길 수 있어 인용 단위를 맞추려고 문장 경계에서 나눔
_SENT_END = re.compile(r"(?<=[.!?。])\s+|(?<=다\.)\s*|(?<=요\.)\s*")
DOC_HEAD = "# === 문서 {n}: {name} ==="


def _wrap_text_line(line: str, width: int = TEXT_WRAP) -> list[str]:
    """긴 줄을 문장 경계(없으면 공백)에서 width 근처로 나눈다. 들여쓰기는 이어지는 줄에도 유지."""
    if len(line) <= width + width // 3:
        return [line]
    ind = line[:len(line) - len(line.lstrip())]
    out, rest = [], line.strip()
    while len(rest) > width + width // 3:
        cut = -1
        for m in _SENT_END.finditer(rest, 0, width + 1):
            if m.end() >= width // 3:
                cut = m.end()
        if cut <= 0:
            cut = rest.rfind(" ", width // 2, width + 1)
        if cut <= 0:
            cut = width
        out.append(ind + rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:
        out.append(ind + rest)
    return out


# 문제 번호 머리: "문제 1", "Q1", "Problem 2", "Task 1-1", "1.", "1)", "(1)", 마크다운 제목 "## 1." 등
_PROB = [
    # 번호 바로 뒤에 한글·영문이 붙으면("문제 3의 그래프") 제목이 아니라 본문 속 언급이다
    ("문제", re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?\s*(?:문제|문항)\s*(\d+(?:[-.]\d+)?)(?![\d가-힣A-Za-z])")),
    ("Q", re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?\s*(?:Q|Question|Problem|Exercise|Task)\s*\.?\s*(\d+(?:[-.]\d+)?)(?![\d가-힣A-Za-z])", re.I)),
    ("n.", re.compile(r"^\s*(?:#{1,6}\s*)?(?:\*\*)?(\d{1,2})\s*[.)]\s+\S")),
    ("(n)", re.compile(r"^\s*(?:#{1,6}\s*)?\((\d{1,2})\)\s*\S")),
]


_TOC_ITEM = re.compile(r"(?:^|\s)(?:문제\s*)?\d{1,2}[.)]\s+\S")


def split_problems(lines: list[str], offset: int = 1) -> list[tuple[int, int, str]]:
    """글 문서의 문제 경계 (규칙). 같은 형식의 번호가 2개 이상, 첫 번호가 1(또는 1-1)이면 그 형식으로 나눈다.
    → [(시작, 끝, 라벨)] (전역 번호). 첫 문제 앞의 글은 "안내", 문제가 안 잡히면 [(전체, "본문")]."""
    n = len(lines)
    for fam, rx in _PROB:
        # 한 줄에 번호 항목이 3개 이상이면 목차("1. 시작  2. 순서  3. …")이지 제목이 아니다 (실제 README PDF)
        hits = [(i, m.group(1)) for i, ln in enumerate(lines) if (m := rx.match(ln)) and len(_TOC_ITEM.findall(ln)) < 3]
        # 번호가 앞 번호보다 작거나 같으면 본문 속 언급으로 보고 버린다 (예: 문제 4 아래의 "문제 3. …을 다시 보면")
        mono_hits: list[tuple[int, str]] = []
        for i, num in hits:
            key = tuple(int(x) for x in re.split(r"[-.]", num) if x)
            if not mono_hits or key > tuple(int(x) for x in re.split(r"[-.]", mono_hits[-1][1]) if x):
                mono_hits.append((i, num))
        hits = mono_hits
        if len(hits) < 2 or hits[0][1].split("-")[0].split(".")[0] != "1":
            continue
        out: list[tuple[int, int, str]] = []
        if hits[0][0] > 0 and any(x.strip() for x in lines[:hits[0][0]]):
            out.append((offset, offset + hits[0][0] - 1, "안내"))
        for k, (i, num) in enumerate(hits):
            j = hits[k + 1][0] - 1 if k + 1 < len(hits) else n - 1
            while j > i and not lines[j].strip():
                j -= 1
            out.append((offset + i, offset + j, f"문제 {num}"))
        return out
    return [(offset, offset + n - 1, "본문")] if n else []


def text_lines(raw_text: str) -> tuple[list[str], int]:
    """글을 줄로: 정규화 + 긴 줄 나누기. → (줄, 나눠서 늘어난 줄 수)"""
    base = _trim_trailing_blank(_split_lines(raw_text))
    while base and not base[0].strip():
        base.pop(0)
    out: list[str] = []
    for ln in base:
        out.extend(_wrap_text_line(ln))
    return out, len(out) - len(base)


@dataclass
class _Part:
    name: str
    kind: str                     # code | text
    lang: str | None
    lines: list[str]
    segments: list[Segment]       # 이 문서 안의 상대 번호(1부터)
    meta: dict
    path: str | None = None       # v3-2: 폴더·압축 안 상대 경로


def _text_part(name: str, text: str) -> _Part:
    lines, wrapped = text_lines(text)
    if not any(x.strip() for x in lines):
        raise IngestError("E_EMPTY", f"'{name}' 내용이 비어 있습니다.")
    segs = [Segment("text", a, b, label, subtype="problem" if label.startswith("문제") else "")
            for a, b, label in split_problems(lines, 1)]
    return _Part(name, "text", None, lines, segs, {"wrapped": wrapped})


def _plain_part(name: str, text: str) -> _Part:
    """v3-2: 폴더 안의 모르는 형식 텍스트(Makefile, .S, .ld, .pl, 확장자 없는 스크립트 …) → 줄을 그대로 둔 글 문서 (줄 나눔·문제 분할 없음)."""
    lines = _trim_trailing_blank(_split_lines(text))
    return _Part(name, "text", None, lines, [Segment("text", 1, max(1, len(lines)), "")], {"plain": True})


def _ocr_part(name: str, doc) -> _Part:
    """4단계: 받아쓴 페이지(스캔 PDF·이미지) → 글 문서. 페이지 머리줄 [p.N], 긴 줄 나누기, 문제 분할은 글 문서와 같음."""
    lines: list[str] = []
    page_map: list[tuple[int, int, int]] = []
    for no, page in enumerate(doc.pages, 1):
        start = len(lines) + 1
        lines.append(f"[p.{no}]")
        for ln in page:
            lines.extend(_wrap_text_line(_clean_line(ln)))
        page_map.append((no, start, len(lines)))
    segs = [Segment("text", a, b, label, subtype="problem" if label.startswith("문제") else "")
            for a, b, label in split_problems(lines, 1)]
    return _Part(name, "text", None, lines, segs, {"source": "ocr", "pages": len(doc.pages), "page_lines": page_map,
                                                   "running_lines_removed": 0, "hyphen_joined": 0,
                                                   "ocr_calls": doc.calls, "ocr_failed": doc.failed, "ocr_duplicates": doc.duplicates,
                                                   # v2-1: 돌린 각도, 교차 확인 일치율·다시 받아쓴 쪽·확인 필요 쪽
                                                   "ocr_rotations": getattr(doc, "rotations", []),
                                                   "ocr_agreement": getattr(doc, "agreement", []),
                                                   "ocr_retried": getattr(doc, "retried", 0),
                                                   "ocr_suspect": getattr(doc, "suspect", [])})


def _with_figures(lines: list[str], pages: list[tuple[int, int, int]], figures: dict) -> tuple[list[str], list[tuple[int, int, int]], int]:
    """텍스트 PDF의 각 쪽 끝에 그 쪽 그림의 받아쓰기를 붙인다: 머리줄 `[그림 p.N-k]` + 옮긴 줄."""
    out: list[str] = []
    new_pages: list[tuple[int, int, int]] = []
    n = 0
    for no, a, b in pages:
        start = len(out) + 1
        out.extend(lines[a - 1:b])
        for idx, fl in figures.get(no, []):
            out.extend(["", f"[그림 p.{no}-{idx}]"])
            out.extend(_clean_line(x) for x in fl)
            n += 1
        new_pages.append((no, start, len(out)))
    return out, new_pages, n


def _pdf_part(name: str, raw: bytes, ocr=None) -> _Part:
    """3단계: PDF → 글 문서. 줄은 pdf.pdf_lines (페이지 머리줄 [p.N] 포함), 구역은 글 문서처럼 문제 분할.
    4단계: 텍스트 레이어가 없으면(스캔본) 받아쓰기 결과로, 텍스트 PDF 속 그림의 받아쓰기는 그 쪽 끝에 붙인다."""
    from .pdf import PdfError, pdf_lines
    try:
        lines, pages, meta = pdf_lines(raw, settings.max_pdf_pages)
    except PdfError as e:
        if e.code == "E_PDF_NO_TEXT" and ocr is not None and ocr.kind == "scan":
            return _ocr_part(name, ocr)
        raise IngestError(e.code, e.message) from e
    if ocr is not None and ocr.kind == "figures" and ocr.figures:
        lines, pages, nf = _with_figures(lines, pages, ocr.figures)
        meta = {**meta, "figures": nf, "ocr_calls": ocr.calls, "ocr_failed": ocr.failed, "ocr_duplicates": ocr.duplicates}
    lines = [_clean_line(x) for x in lines]
    segs = [Segment("text", a, b, label, subtype="problem" if label.startswith("문제") else "")
            for a, b, label in split_problems(lines, 1)]
    return _Part(name, "text", None, lines, segs, {**meta, "page_lines": pages})


def _office_part(name: str, kind: str, raw: bytes, text: str, ocr=None) -> list[_Part]:
    """v2-0-3: csv·xlsx → 데이터 문서(시트마다), docx·pptx·tex → 글 문서."""
    from . import office as OF
    try:
        if kind == "csv":
            tables = [OF.read_csv(name, text, "\t" if name.lower().endswith(".tsv") else None)]
        elif kind == "xlsx":
            tables = OF.read_xlsx(name, raw)
        elif kind == "tex":
            return [_text_part(name, OF.tex_text(text))]
        elif kind == "docx":
            lines, meta = OF.docx_lines(name, raw)
            figs = {idx: [_clean_line(x) for x in fl]
                    for idx, fl in (ocr.figures.get(1, []) if ocr is not None and ocr.kind == "figures" else [])}
            lines, nf = OF.place_figures(lines, figs)   # 그림 받아쓰기를 본문의 그 자리에
            lines = [y for x in lines for y in _wrap_text_line(_clean_line(x))]
            while lines and not lines[-1].strip():
                lines.pop()
            segs = [Segment("text", a, b, label, subtype="problem" if label.startswith("문제") else "")
                    for a, b, label in split_problems(lines, 1)]
            return [_Part(name, "text", None, lines, segs, {**meta, "figures": nf, **_ocr_meta(ocr)})]
        else:   # pptx
            slides = OF.pptx_slides(name, raw)
            lines, pages, nf = [], [], 0
            figs = ocr.figures if ocr is not None and ocr.kind == "figures" else {}
            for no, sl in enumerate(slides, 1):
                start = len(lines) + 1
                lines.append(OF.SLIDE_HEAD.format(n=no))
                lines.extend(y for x in sl for y in _wrap_text_line(_clean_line(x)))
                for idx, fl in figs.get(no, []):
                    lines += ["", f"[그림 s.{no}-{idx}]"] + [_clean_line(x) for x in fl]
                    nf += 1
                pages.append((no, start, len(lines)))
            segs = [Segment("text", a, b, label, subtype="problem" if label.startswith("문제") else "")
                    for a, b, label in split_problems(lines, 1)]
            return [_Part(name, "text", None, lines, segs, {"source": "pptx", "slides": len(slides), "page_lines": pages,
                                                            "page_unit": "slide", "figures": nf, **_ocr_meta(ocr)})]
    except OF.OfficeError as e:
        raise IngestError(e.code, e.message) from e
    parts = []
    for tb in tables:
        lines, meta = OF.table_lines(tb)
        meta["_table"] = (tb.header, tb.rows)   # B단계: 계산용 원본 표 (Source.tables로만, 저장·직렬화 안 함)
        parts.append(_Part(tb.name, "data", None, lines, [Segment("text", 1, len(lines), "데이터")], meta))
    return parts


def _ocr_meta(ocr) -> dict:
    return {"ocr_calls": ocr.calls, "ocr_failed": ocr.failed, "ocr_duplicates": ocr.duplicates} if ocr is not None else {}


def _parts_of(raw: bytes, filename: str | None, pasted: bool, ocr: dict | None = None) -> list[_Part]:
    kind, text = validate(raw, filename, pasted)
    name = PurePath(filename or "upload").name
    if kind == "text":
        return [_text_part(PurePath(filename or "pasted.txt").name, text)]
    if kind in ("tex", "csv", "xlsx", "docx", "pptx"):
        return _office_part(name, kind, raw, text, (ocr or {}).get(filename))
    if kind == "pdf":
        return [_pdf_part(name, raw, (ocr or {}).get(filename))]
    if kind == "image":
        doc = (ocr or {}).get(filename)
        if doc is None or not doc.pages:
            raise IngestError("E_OCR_REQUIRED", "이미지는 받아쓰기(OCR)를 거쳐야 읽을 수 있습니다.")
        return [_ocr_part(name, doc)]
    src = ingest(raw, filename, pasted)
    d = src.documents[0]
    return [_Part(src.filename, "code", d.lang, src.lines, d.segments, dict(src.meta))]


def _order_instructions(parts: list[_Part], pinned: int = 0, prefer: str | None = None) -> tuple[list[_Part], dict | None]:
    """v3-2: 폴더·압축 입력에서 지시문(과제 설명) 후보를 정해 맨 앞에 둔다 (붙여 넣은 안내문 pinned개 뒤).
    점수 = archive.instruction_score (이름·위치·내용). 4점 이상인 글 문서(최대 3개, 명세 + 안내 PDF처럼 여럿일 수 있음)를 지시문으로 보고
    점수 순으로 앞에 둔다. 4점 이상이 없으면(3점 후보만) '확실하지 않음'으로 후보를 돌려줘 화면에서 학생이 고르게 한다."""
    from .archive import instruction_score
    head, rest = parts[:pinned], parts[pinned:]
    scored = sorted(((instruction_score(p.path or p.name, "\n".join(p.lines)), i) for i, p in enumerate(rest)
                     if p.kind == "text"), key=lambda x: (-x[0], x[1]))
    cands = [{"path": rest[j].path or rest[j].name, "score": sc} for sc, j in scored[:5] if sc >= 3]
    chosen = [j for sc, j in scored if sc >= 4][:3]
    pick = next((j for j, p in enumerate(rest) if prefer and prefer in (p.path, p.name)), None)
    if pick is not None:   # 학생이 업로드 화면에서 고른 지시문
        chosen = [pick] + [j for j in chosen if j != pick][:2]
    meta = {"paths": [rest[j].path or rest[j].name for j in chosen], "confident": bool(chosen), "candidates": cands,
            **({"chosen_by": "student"} if pick is not None else {})}
    if not chosen:
        return parts, (meta if not pinned else None)
    return head + [rest[j] for j in chosen] + [p for j, p in enumerate(rest) if j not in chosen], meta


def ingest_many(items: list[tuple[str | None, bytes, bool]], instructions: str | None = None, ocr: dict | None = None,
                skipped_in: list[dict] | None = None, prefer_instructions: str | None = None) -> Source:
    """여러 문서 (2단계): 지시문(붙여 넣은 글) + 업로드 파일들 → 문서 리스트 하나.

    items: [(파일 이름, 원본 바이트, 붙여넣기 여부)]. 파일 하나에 지시문이 없으면 ingest()와 완전히 같다
    (0단계와 같은 이유: 지시문 없는 과제의 LLM 요청이 바뀌면 안 됨).
    문서가 둘 이상이면 문서마다 머리줄 `# === 문서 N: 이름 ===`을 넣고 줄 번호를 이어 붙인다.
    """
    from .archive import expand_inputs
    items = [it for it in items if it[1] is not None]
    items, skipped, expanded = expand_inputs(items)   # v3-2: 압축은 풀고 폴더 경로는 거름 (낱개 파일은 그대로)
    skipped = list(skipped_in or []) + skipped
    if len(items) == 1 and not (instructions and instructions.strip()) and not expanded:
        name, raw, pasted = items[0]
        if not (name and PurePath(name).suffix.lower() in MULTI_PATH_EXTS):
            return ingest(raw, name, pasted)
    parts: list[_Part] = []
    if instructions and instructions.strip():
        parts.append(_text_part("과제 안내문", instructions))
    for name, raw, pasted in items:
        is_path = bool(name and "/" in name)
        if not expanded:
            parts.extend(_parts_of(raw, name, pasted, ocr))
            continue
        try:   # 폴더·압축 안 파일 하나가 깨졌거나 모르는 형식이어도 과제 전체를 실패시키지 않음
            got = _parts_of(raw, name, pasted, ocr)
        except IngestError as e:
            text = None if e.code != "E_UNSUPPORTED_TYPE" or _looks_binary(raw) else _decode(raw)
            if text is None or not text.strip() or len(raw) > settings.max_py_bytes:
                skipped.append({"path": name, "reason": e.code.lower().removeprefix("e_")})
                continue
            got = [_plain_part(PurePath(name).name, text)]
        for g in got:
            if is_path:
                g.path = name if len(got) == 1 else f"{name}#{g.name}"   # 엑셀 시트 여러 개는 경로#시트
        parts.extend(got)
    if not parts:
        raise IngestError("E_EMPTY", "내용이 비어 있습니다." + (f" (건너뛴 파일 {len(skipped)}개)" if skipped else ""))
    instr_meta = None
    if expanded and len(parts) > 1:   # v3-2: 지시문 후보를 맨 앞으로 (붙여 넣은 안내문이 있으면 그것이 맨 앞)
        parts, instr_meta = _order_instructions(parts, pinned=1 if instructions and instructions.strip() else 0, prefer=prefer_instructions)
    if len(parts) == 1:   # 글 문서 하나 (.txt / .md 또는 지시문만)
        p = parts[0]
        doc = Document("d1", p.name, p.kind if p.kind == "data" else "text", None, 1, len(p.lines), p.segments, p.path)
        src = Source(filename=p.name, kind="text", lines=p.lines, documents=[doc])
    else:
        lines: list[str] = []
        docs: list[Document] = []
        for i, p in enumerate(parts, 1):
            start = len(lines) + 1
            lines.append(DOC_HEAD.format(n=i, name=p.path or p.name))
            off = start   # 문서 안 상대 줄 k → 전역 start + k
            segs = [Segment("text", start, start, f"문서 {i}", subtype="doc_head")]
            for sg in p.segments:
                segs.append(Segment(sg.type, sg.start + off, sg.end + off, sg.label, sg.index, sg.head, sg.subtype))
            lines.extend(p.lines)
            docs.append(Document(f"d{i}", p.name, p.kind, p.lang, start, len(lines), segs, p.path))
        code_names = [p.name for p in parts if p.kind == "code"]
        src = Source(filename=code_names[0] if code_names else parts[0].name, kind="multi", lines=lines, documents=docs)
        if any(p.meta.get("syntax_error") for p in parts):
            src.meta["syntax_error"] = True
    src.meta["documents"] = [{"name": p.name, "kind": p.kind, "lang": p.lang, **({"path": p.path} if p.path else {}),
                              **({"wrapped": p.meta["wrapped"]} if "wrapped" in p.meta else {}),
                              **({"source": p.meta["source"], "pages": p.meta["pages"], "running_lines_removed": p.meta["running_lines_removed"],
                                  "hyphen_joined": p.meta["hyphen_joined"],
                                  **{k: p.meta[k] for k in ("figures", "ocr_calls", "ocr_failed", "ocr_duplicates", "ocr_rotations", "ocr_agreement", "ocr_retried", "ocr_suspect") if k in p.meta}}
                                 if p.meta.get("source") in ("pdf", "ocr") else {}),
                              # v2-0-3: 데이터·오피스 문서
                              **({k: p.meta[k] for k in ("source", "rows", "cols", "columns", "sheet", "delimiter", "tables", "slides",
                                                         "figures", "ocr_calls", "ocr_failed", "ocr_duplicates") if k in p.meta}
                                 if p.meta.get("source") in ("data", "docx", "pptx") else {})}
                             for p in parts]
    # 3단계: PDF 페이지 → 전역 줄 범위 [{doc, page, start, end}] (원문 뷰어의 페이지 경계·인용 위치)
    pages = []
    for d, p in zip(src.documents, parts):
        off = d.start if len(parts) > 1 else 0   # 여러 문서면 문서 머리줄 다음부터
        for no, a, b in p.meta.get("page_lines") or []:
            pages.append({"doc": d.id, "page": no, "start": a + off, "end": b + off,
                          **({"unit": "slide"} if p.meta.get("page_unit") == "slide" else {})})
    if pages:
        src.meta["pages"] = pages
    if expanded:   # v3-2: 건너뛴 파일(이유) · 지시문 후보
        src.meta["skipped"] = skipped[:500]
        src.meta["n_skipped"] = len(skipped)
        if instr_meta:
            src.meta["instructions_doc"] = instr_meta
    src.chunks = chunk(src)
    src.meta["n_lines"] = len(src.lines)
    src.meta["n_chunks"] = len(src.chunks)
    src.tables = {p.name: p.meta["_table"] for p in parts if "_table" in p.meta}   # B단계 (dataclass 필드가 아님 → 저장 안 됨)
    return src


def data_tables(items: list[tuple[str | None, bytes, bool]]) -> dict[str, tuple[list[str], list[list[str]]]]:
    """B단계: 업로드 파일 중 데이터 파일(.csv .tsv .xlsx)의 원본 표 {문서 이름: (열 이름, 행)}.
    저장된 원문을 다시 불러온 뒤(서버 재시작 등) 계산 표를 만들 때 쓴다."""
    from .archive import expand_inputs
    out: dict = {}
    try:
        items, _, _ = expand_inputs([it for it in items if it[1] is not None])   # v3-2: 압축·폴더 안 데이터 파일도
    except IngestError:
        return out
    for name, raw, pasted in items:
        if raw is None or not name or PurePath(name).suffix.lower() not in (".csv", ".tsv", ".xlsx"):
            continue
        try:
            for p in _parts_of(raw, name, pasted):
                if "_table" in p.meta:
                    out[p.name] = p.meta["_table"]
        except IngestError:
            continue
    return out
