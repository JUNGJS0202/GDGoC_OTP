"""v2-0-3: 새 입력 형식 → 원문 줄.

- .csv .tsv .xlsx: **데이터 문서**. 모델에는 요약(열 이름·형식·결측·기본 통계)과 앞 20행만 보여 준다. 전체 값은
  원본 파일에 남아 있고, 수치 계산(B단계)은 우리 코드가 원본에서 다시 읽어 한다. xlsx는 시트마다 문서 하나.
- .docx: 글 문서. 제목 스타일 → `## 제목`(문제 분할이 잡도록), 표 → ` | ` 줄, 목록 번호는 글 앞에 붙인다.
- .pptx: 글 문서. 슬라이드마다 머리줄 `[s.N]`, 제목 → 본문(위→아래, 왼→오), 표, 발표자 노트는 `(발표자 노트)` 뒤에.
- docx·pptx 속 그림은 v1 그림 받아쓰기(ocr)로: images.office_figures가 꺼내고, 받아쓴 글은 `[그림 k]`(docx) /
  `[그림 s.N-k]`(pptx) 머리줄로 문서 끝·슬라이드 끝에 붙는다.
- .tex: 글 문서. `\\section{…}`·`\\subsection{…}` → `## …`.
라이브러리: openpyxl, python-docx, python-pptx (모두 MIT). 매크로·외부 링크는 읽지 않는다.
"""
from __future__ import annotations

import csv
import io
import re
import statistics
from dataclasses import dataclass, field

MAX_DATA_ROWS = 100_000
MAX_DATA_COLS = 200
MAX_SHEETS = 10
HEAD_ROWS = 20
CELL_CHARS = 40          # 앞 행 미리보기에서 칸 하나의 최대 글자


class OfficeError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


# ------------------------------------------------------------------ 데이터 (csv · tsv · xlsx)

@dataclass
class Table:
    name: str                     # 파일 이름 또는 "파일#시트"
    header: list[str]
    rows: list[list[str]]
    note: dict = field(default_factory=dict)


def _num(v: str) -> float | None:
    s = v.strip().replace(",", "")
    if not s:
        return None
    try:
        x = float(s)
    except ValueError:
        return None
    return x if x == x and abs(x) != float("inf") else None


def _fmt(x: float) -> str:
    if x == int(x) and abs(x) < 1e12:
        return str(int(x))
    return f"{x:.4g}" if abs(x) < 1e-3 or abs(x) >= 1e5 else f"{x:.4f}".rstrip("0").rstrip(".")


def _check_shape(name: str, header: list[str], rows: list[list[str]]) -> None:
    if not header:
        raise OfficeError("E_DATA_INVALID", f"'{name}'에 열 이름 줄이 없습니다.")
    if len(header) > MAX_DATA_COLS:
        raise OfficeError("E_DATA_TOO_LARGE", f"'{name}'의 열이 너무 많습니다 ({len(header)}열 > {MAX_DATA_COLS}열).")
    if len(rows) > MAX_DATA_ROWS:
        raise OfficeError("E_DATA_TOO_LARGE", f"'{name}'의 행이 너무 많습니다 ({len(rows):,}행 > {MAX_DATA_ROWS:,}행).")


def read_csv(name: str, text: str, delimiter: str | None = None) -> Table:
    """csv·tsv → Table. 구분자는 .tsv면 탭, 아니면 추측(, ; 탭 |). 첫 줄을 열 이름으로 본다."""
    text = text.lstrip("﻿")
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    rd = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    rd = [r for r in rd if any(c.strip() for c in r)]
    if not rd:
        raise OfficeError("E_DATA_INVALID", f"'{name}'에 데이터가 없습니다.")
    header, rows = [h.strip() or f"열{i + 1}" for i, h in enumerate(rd[0])], rd[1:]
    _check_shape(name, header, rows)
    bad = sum(1 for r in rows if len(r) != len(header))
    if bad > max(2, len(rows) // 10):
        raise OfficeError("E_DATA_INVALID", f"'{name}'의 행마다 칸 수가 다릅니다 ({bad}행이 열 이름 {len(header)}칸과 다름).")
    rows = [(r + [""] * len(header))[:len(header)] for r in rows]
    return Table(name, header, rows, {"delimiter": {"\t": "tab"}.get(delimiter, delimiter), "ragged_rows": bad})


def read_xlsx(name: str, raw: bytes) -> list[Table]:
    """xlsx → 시트마다 Table. 수식은 저장된 계산 값(data_only), 빈 시트는 건너뜀. 첫 번째로 값이 있는 행을 열 이름으로."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as e:
        raise OfficeError("E_OFFICE_INVALID", f"'{name}'을(를) 엑셀 파일로 열 수 없습니다 ({type(e).__name__}).") from e
    out: list[Table] = []
    try:
        sheets = wb.worksheets
        if len(sheets) > MAX_SHEETS:
            raise OfficeError("E_DATA_TOO_LARGE", f"'{name}'의 시트가 너무 많습니다 ({len(sheets)}개 > {MAX_SHEETS}개).")
        for ws in sheets:
            rows: list[list[str]] = []
            for r in ws.iter_rows(values_only=True):
                cells = ["" if v is None else (_fmt(v) if isinstance(v, float) else str(v)) for v in r]
                if any(c.strip() for c in cells):
                    rows.append(cells)
                if len(rows) > MAX_DATA_ROWS + 1:
                    break
            if not rows:
                continue
            width = max(len(r) for r in rows)
            while width and not any(len(r) >= width and r[width - 1].strip() for r in rows):
                width -= 1   # 오른쪽 빈 열 제거
            rows = [(r + [""] * width)[:width] for r in rows]
            header = [h.strip() or f"열{i + 1}" for i, h in enumerate(rows[0])]
            _check_shape(f"{name}#{ws.title}", header, rows[1:])
            out.append(Table(f"{name}#{ws.title}" if len(sheets) > 1 else name, header, rows[1:], {"sheet": ws.title}))
    finally:
        wb.close()
    if not out:
        raise OfficeError("E_DATA_INVALID", f"'{name}'에 값이 있는 시트가 없습니다.")
    return out


def table_lines(t: Table) -> tuple[list[str], dict]:
    """Table → 데이터 문서의 줄 (요약 + 앞 행) 과 meta."""
    n = len(t.rows)
    L = [f"[데이터] {t.name}: {n:,}행 × {len(t.header)}열"
         + (f" (구분자 {t.note['delimiter']})" if t.note.get("delimiter") else "")
         + (f" (시트 {t.note['sheet']})" if t.note.get("sheet") and "#" in t.name else ""),
         "", "열 | 형식 | 결측 | 요약"]
    cols = []
    for j, h in enumerate(t.header):
        vals = [r[j] for r in t.rows]
        filled = [v for v in vals if v.strip()]
        nums = [x for v in filled if (x := _num(v)) is not None]
        missing = n - len(filled)
        if filled and len(nums) >= 0.9 * len(filled):
            sd = statistics.pstdev(nums) if len(nums) > 1 else 0.0
            summ = (f"평균 {_fmt(statistics.fmean(nums))}, 표준편차 {_fmt(sd)}, 최소 {_fmt(min(nums))}, "
                    f"중앙값 {_fmt(statistics.median(nums))}, 최대 {_fmt(max(nums))}")
            typ = "수"
        else:
            cnt: dict[str, int] = {}
            for v in filled:
                cnt[v.strip()] = cnt.get(v.strip(), 0) + 1
            top = sorted(cnt.items(), key=lambda kv: -kv[1])[:3]
            summ = (f"서로 다른 값 {len(cnt)}개" + (", 많은 값: " + ", ".join(f"{k[:20]}({c})" for k, c in top) if top else "")) \
                if filled else "값 없음 (엑셀 수식이면 계산 값이 저장되지 않은 파일)"
            typ = "글" if filled else "-"
        cols.append({"name": h, "type": typ, "missing": missing})
        L.append(f"{h} | {typ} | {missing} | {summ}")
    L += ["", f"앞 {min(HEAD_ROWS, n)}행:", " | ".join(t.header)]
    for r in t.rows[:HEAD_ROWS]:
        L.append(" | ".join((c if len(c) <= CELL_CHARS else c[:CELL_CHARS - 1] + "…") for c in r))
    if n > HEAD_ROWS:
        L.append(f"… (나머지 {n - HEAD_ROWS:,}행은 원본 파일에 있음)")
    return L, {"source": "data", "rows": n, "cols": len(t.header), "columns": cols, **t.note}


# ------------------------------------------------------------------ docx

_HEADING = re.compile(r"^(Heading|제목|Title)\s*(\d*)$", re.I)
_WP_INLINE = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline"
FIG_MARK = "\x00FIG{k}"        # docx 본문의 그림 자리 (k = 본문 순서, images.docx_figures의 index와 같음)
_FIG_MARK_RE = re.compile(r"^\x00FIG(\d+)$")


def place_figures(lines: list[str], figs: dict[int, list[str]]) -> tuple[list[str], int]:
    """그림 자리 줄을 `[그림 k]` + 받아쓴 줄로 바꾼다. 받아쓰지 않은 그림(작은 그림·받아쓰기 꺼짐)의 자리는 지운다."""
    out, n = [], 0
    for ln in lines:
        m = _FIG_MARK_RE.match(ln)
        if not m:
            out.append(ln)
            continue
        k = int(m.group(1))
        if k in figs:
            out += ["", f"[그림 {k}]"] + figs[k] + [""]
            n += 1
    return out, n


def docx_lines(name: str, raw: bytes) -> tuple[list[str], dict]:
    """docx 본문 → 줄. 문단과 표를 문서 순서대로. 제목 스타일은 `## `, 목록 문단은 `- `."""
    try:
        import docx
        d = docx.Document(io.BytesIO(raw))
    except Exception as e:
        raise OfficeError("E_OFFICE_INVALID", f"'{name}'을(를) Word 파일로 열 수 없습니다 ({type(e).__name__}).") from e
    from docx.table import Table as DTable
    from docx.text.paragraph import Paragraph
    L: list[str] = []
    n_tables = n_fig = 0
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(el, d)
            text = p.text.strip()
            n_pics = len(el.findall(".//" + _WP_INLINE))
            if not text:
                if L and L[-1] and not n_pics:
                    L.append("")
                for _ in range(n_pics):   # 그림 자리 (받아쓴 글이 여기 들어감, 없으면 지움)
                    n_fig += 1
                    L.append(FIG_MARK.format(k=n_fig))
                continue
            style = (p.style.name if p.style is not None else "") or ""
            m = _HEADING.match(style.strip())
            if m:
                L.append("#" * min(4, 1 + int(m.group(2) or 1)) + " " + text)
            elif "List" in style or "목록" in style:
                L.append("- " + text)
            else:
                L.append(text)
            for _ in range(n_pics):
                n_fig += 1
                L.append(FIG_MARK.format(k=n_fig))
        elif tag == "tbl":
            n_tables += 1
            t = DTable(el, d)
            if L and L[-1]:
                L.append("")
            for row in t.rows:
                cells, prev = [], None
                for c in row.cells:   # 병합 셀은 같은 객체가 반복되므로 한 번만
                    if c._tc is not prev:
                        cells.append(" ".join(c.text.split()))
                    prev = c._tc
                L.append(" | ".join(cells))
            L.append("")
    while L and not L[-1]:
        L.pop()
    if not any(x.strip() for x in L):
        raise OfficeError("E_EMPTY", f"'{name}'에 글이 없습니다.")
    return L, {"source": "docx", "tables": n_tables}


# ------------------------------------------------------------------ pptx

SLIDE_HEAD = "[s.{n}]"
_SLIDE_HEAD_RE = re.compile(r"^\[s\.(\d+)\]$")


def pptx_slides(name: str, raw: bytes) -> list[list[str]]:
    """슬라이드마다 줄 목록 (머리줄 제외). 제목 → 나머지 도형(위→아래, 왼→오) → 표 → 발표자 노트."""
    try:
        from pptx import Presentation
        prs = Presentation(io.BytesIO(raw))
    except Exception as e:
        raise OfficeError("E_OFFICE_INVALID", f"'{name}'을(를) PowerPoint 파일로 열 수 없습니다 ({type(e).__name__}).") from e
    out: list[list[str]] = []
    for slide in prs.slides:
        lines: list[str] = []
        title = slide.shapes.title
        if title is not None and title.has_text_frame and title.text_frame.text.strip():
            lines.append("## " + " ".join(title.text_frame.text.split()))

        def walk(shapes):
            for sh in sorted(shapes, key=lambda s: ((s.top or 0) // 20000, s.left or 0)):
                if title is not None and sh.shape_id == title.shape_id:
                    continue
                if sh.shape_type == 6 and hasattr(sh, "shapes"):   # 그룹
                    walk(sh.shapes)
                elif getattr(sh, "has_table", False) and sh.has_table:
                    for row in sh.table.rows:
                        lines.append(" | ".join(" ".join(c.text.split()) for c in row.cells))
                elif getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                    for para in sh.text_frame.paragraphs:
                        t = "".join(r.text for r in para.runs).strip()
                        if t:
                            lines.append(("  " * para.level) + ("- " if para.level or len(sh.text_frame.paragraphs) > 1 else "") + t)
        walk(slide.shapes)
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip() if slide.notes_slide.notes_text_frame else ""
            if notes:
                lines += ["(발표자 노트)"] + [x.strip() for x in notes.splitlines() if x.strip()]
        out.append(lines)
    if not out:
        raise OfficeError("E_EMPTY", f"'{name}'에 슬라이드가 없습니다.")
    return out


def count_slides(raw: bytes) -> int:
    try:
        from pptx import Presentation
        return len(Presentation(io.BytesIO(raw)).slides)
    except Exception:
        return 0


# ------------------------------------------------------------------ tex

_TEX_SECTION = re.compile(r"^\s*\\(section|subsection|subsubsection)\*?\{(.+?)\}\s*$")
_TEX_DROP = re.compile(r"^\s*\\(documentclass|usepackage|begin\{document\}|end\{document\}|maketitle)(?![A-Za-z])")


def tex_text(text: str) -> str:
    """LaTeX 원문 → 글. 절 명령은 `## 제목`, 문서 틀 명령 줄은 뺀다. 수식·나머지 명령은 그대로 둔다(모델이 읽음)."""
    out = []
    for ln in text.splitlines():
        if _TEX_DROP.match(ln):
            continue
        m = _TEX_SECTION.match(ln)
        out.append(("##" if m.group(1) == "section" else "###") + " " + m.group(2) if m else ln)
    return "\n".join(out)
