"""3단계: PDF(텍스트 레이어) → 줄. 2단계의 글 문서와 같은 방식(문제 분할·글 문제)으로 이어진다.

추출은 pdfplumber(MIT, pdfminer.six·pypdfium2 기반)로 단어와 그 위치·글꼴을 받아 줄로 다시 묶는다.
pymupdf는 AGPL이라 쓰지 않는다(AI_v1 계획 정정 7).

하는 일
- 페이지마다 머리줄 `[p.N]` (LLM·화면이 페이지를 알 수 있게, 노트북 셀 머리줄과 같은 생각)
- 단어 → 줄: 위치(top)가 가까운 단어끼리. 줄 사이가 넓으면 빈 줄(문단 경계)
- 2단 편집: 페이지 가운데를 가로지르는 줄이 거의 없고 양쪽에 글이 고르게 있으면 왼쪽 단 → 오른쪽 단 순서
- 고정폭 글꼴(코드) 줄은 들여쓰기를 글자 폭으로 되살림
- 머리말·꼬리말: 여러 페이지의 위·아래 끝에 같은 글(숫자 무시)이 반복되면 지움. 쪽 번호만 있는 줄도 지움
- 줄 끝 하이픈 연결: `algo-` + `rithm` → `algorithm` (영문 소문자로 이어질 때만, 코드 줄은 제외)
- 텍스트 레이어 확인: 글자가 거의 없는 페이지가 절반 이상이면 E_PDF_NO_TEXT (스캔본 → 4단계)
  (v2: 글자 층이 '(cid:N)'로만 나오는 쪽 — 글꼴에 문자 대응표가 없는 PDF — 도 글자 없는 쪽으로 셈)
"""
from __future__ import annotations

import io
import logging
import re
from collections import Counter
from dataclasses import dataclass

for _name in ("pdfminer", "pdfplumber"):   # 글꼴 경고("Could not get FontBBox")가 아주 많다
    logging.getLogger(_name).setLevel(logging.ERROR)

MIN_PAGE_CHARS = 25          # 이보다 글자가 적은 페이지는 '빈 페이지'(스캔·그림)로 본다
PAGE_HEAD = "[p.{n}]"
_PAGE_HEAD_RE = re.compile(r"^\[p\.(\d+)\]$")
_PAGE_NO = re.compile(r"^\s*(?:[-–—]\s*)?(?:page|p\.|페이지)?\s*\d{1,4}\s*(?:/\s*\d{1,4}|of\s+\d{1,4}|쪽|페이지)?\s*(?:[-–—])?\s*$", re.I)
_MONO = re.compile(r"mono|courier|consol|menlo|code|typewriter|fixed", re.I)


class PdfError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class _Line:
    top: float
    bottom: float
    x0: float
    text: str
    mono: bool
    size: float


def _mono_cell(words: list[dict]) -> float | None:
    """고정폭 글꼴의 한 칸 폭: 고정폭 글꼴로 찍힌 ASCII 단어(2자 이상)의 글자당 폭 평균.
    코드 줄 속 한글은 대체 글꼴(비례폭)로 찍히는 경우가 많아 한글 단어로는 칸 폭을 재지 않는다."""
    ws = [w for w in words if _MONO.search(w.get("fontname", "")) and len(w["text"]) > 1 and w["text"].isascii()]
    return (sum((w["x1"] - w["x0"]) / len(w["text"]) for w in ws) / len(ws)) if ws else None


X_TOL = 3.0   # pdfplumber extract_words의 기본 x_tolerance: 이 간격 이하는 같은 단어로 본다
X_TOL_RATIO = 0.15   # 단어 경계: 글자 크기 × 이 비율보다 넓으면 띄어 씀 (10pt면 1.5pt)
GUTTER_MIN = 8.0     # 2단 편집의 단 사이 여백 최소 폭(pt). 이보다 좁은 가운데 간격은 한 줄 안의 띄어쓰기


def _space_between(a: dict, b: dict, spaces: list[tuple[float, float, float]]) -> bool:
    return any(abs(top - a["top"]) <= 2 and x0 >= a["x1"] - 0.5 and x1 <= b["x0"] + 0.5 for top, x0, x1 in spaces)


def _group_lines(words: list[dict], mono_cw: float | None = None,
                 spaces: list[tuple[float, float, float]] | None = None) -> list[_Line]:
    """같은 줄(top 차이가 글자 크기의 절반 이내)의 단어를 왼쪽부터 잇는다.
    spaces: 페이지의 공백 글자 위치 (top, x0, x1). 공백 글자가 없고 간격이 X_TOL 이하면 원래 한 단어였는데
    글꼴 이름이 달라서(같은 글꼴의 부분 집합 AAAAAA+ / AAAAAB+, 또는 한글 대체 글꼴) 나뉜 것이므로 붙인다."""
    spaces = spaces or []
    out: list[_Line] = []
    rows: list[list[dict]] = []
    for w in sorted(words, key=lambda w: (round(w["top"], 1), w["x0"])):
        if rows and abs(w["top"] - rows[-1][0]["top"]) <= max(2.0, 0.5 * w.get("size", 10)):
            rows[-1].append(w)
        else:
            rows.append([w])
    for r in rows:
        r.sort(key=lambda w: w["x0"])
        # 고정폭 줄: 첫 단어가 고정폭이거나 절반 넘게 고정폭 (코드 주석의 한글은 대체 글꼴로 찍히는 경우가 많다)
        mono = bool(_MONO.search(r[0].get("fontname", ""))) or sum(bool(_MONO.search(w.get("fontname", ""))) for w in r) > len(r) / 2
        size = sum(w.get("size", 10) for w in r) / len(r)
        parts = [r[0]["text"]]
        for a, b in zip(r, r[1:]):
            gap = b["x0"] - a["x1"]
            if mono:   # 고정폭: 단어 사이 공백 수 = 간격 / 칸 폭 (반 칸보다 좁으면 붙임: "보십시오 ." → "보십시오.")
                cw = mono_cw or max(1.0, (a["x1"] - a["x0"]) / max(1, len(a["text"])))
                parts.append(" " * round(gap / cw) + b["text"])
            else:
                glued = gap <= 0.15 * size or (gap <= X_TOL and not _space_between(a, b, spaces)
                                                and not (a.get("tight") and a.get("fontname") == b.get("fontname")
                                                         and a["text"][-1:].isascii() and b["text"][:1].isascii()))
                # (한글 음절 사이는 예전 규칙: 공백 글자가 있어야 띄움 — 단어를 다시 나눈 쪽에서도 한글은 붙임)
                parts.append(("" if glued else " ") + b["text"])
        text = "".join(parts)
        if not mono:   # 문장 부호 앞 공백 ("입니다 ." → "입니다."): PDF가 마침표를 따로 찍은 경우
            text = re.sub(r"(?<=[가-힣A-Za-z0-9)\]])\s+([.,!?;:)\]])(?=\s|$)", r"\1", text)
        out.append(_Line(min(w["top"] for w in r), max(w["bottom"] for w in r), r[0]["x0"], text, mono, size))
    return out


def _columns(words: list[dict], width: float) -> list[list[dict]]:
    """2단 편집이면 [위쪽 제목(가로지르는 줄), 왼쪽 단, 오른쪽 단, 아래쪽(가로지르는 줄)], 아니면 [전체].
    판정: 가운데를 가로지르는 단어가 있는 줄이 전체 줄의 15% 이하이고, 양쪽 단에 단어가 각각 25% 이상."""
    if len(words) < 40:
        return [words]
    mid = width / 2
    row = lambda w: round(w["top"] / 2)   # 2pt 단위로 같은 줄
    rows = {row(w) for w in words}
    cross_rows = {row(w) for w in words if w["x0"] < mid - 3 and w["x1"] > mid + 3}
    # v2: 가운데 양쪽 단어 사이가 보통 띄어쓰기만큼 좁아도 가로지르는 줄 (단어를 글자 크기 비례로 나누면 가운데에 단어 경계가 생김).
    # 실제 2단 사이 여백은 GUTTER_MIN보다 넓다.
    by_row: dict[int, list[dict]] = {}
    for w in words:
        by_row.setdefault(row(w), []).append(w)
    for r, ws in by_row.items():
        ws = sorted(ws, key=lambda w: w["x0"])
        for a, b in zip(ws, ws[1:]):
            if a["x1"] <= mid + 3 and b["x0"] >= mid - 3 and b["x0"] - a["x1"] < GUTTER_MIN:
                cross_rows.add(r)
                break
    body = [w for w in words if row(w) not in cross_rows]
    left = [w for w in body if w["x1"] <= mid + 3]
    right = [w for w in body if w["x0"] >= mid - 3]
    if (len(cross_rows) > 0.15 * len(rows) or len(left) < 0.25 * len(words) or len(right) < 0.25 * len(words)
            or len(left) + len(right) < len(body)):
        return [words]
    first = min(w["top"] for w in body)
    head = [w for w in words if row(w) in cross_rows and w["top"] < first]
    tail = [w for w in words if row(w) in cross_rows and w["top"] >= first]
    return [head, left, right, tail]


def _line_x1(ln: _Line, words: list[dict]) -> float:
    return max((w["x1"] for w in words if abs(w["top"] - ln.top) <= 2), default=ln.x0)


def _page_lines(page) -> tuple[list[_Line], int]:
    # v2: 세로로 찍힌 글자(arXiv 왼쪽 여백 표식 등)는 본문 줄에 끼어들어 빼고, 단어가 붙은 쪽은 글자 크기에 비례한 간격으로 다시 나눔
    # (기본 x_tolerance 3pt는 글자 간격이 좁은 PDF에서 단어를 붙여 버림: 'Thedominantsequencetransduction…')
    page = page.filter(lambda o: o.get("object_type") != "char" or o.get("upright", True))
    words = page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False, use_text_flow=False)
    glued = [w for w in words if len(re.sub(r"[^A-Za-z]", "", w["text"])) >= 18 and re.fullmatch(r"[A-Za-z.,;:()'-]+", w["text"])]
    if glued:   # 영어 글자 18개 넘게 붙은 단어 = 글자 간격이 좁아 단어가 붙은 쪽 → 그 쪽만 다시 나눔 (다른 PDF는 그대로)
        words = page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False, use_text_flow=False,
                                   x_tolerance_ratio=X_TOL_RATIO)
        for w in words:
            w["tight"] = True   # 이 쪽은 공백 글자 없이 좁은 간격이 단어 경계 → _group_lines가 다시 붙이지 않게
    n_chars = sum(len(w["text"]) for w in words)
    out: list[_Line] = []
    mono_cw = _mono_cell(words)
    spaces = [(float(c["top"]), float(c["x0"]), float(c["x1"])) for c in page.chars if c["text"].isspace()]
    for col in _columns(words, float(page.width)):
        if col:
            out.extend(_group_lines(col, mono_cw, spaces))
    # 고정폭(코드) 줄의 들여쓰기: 그 페이지 코드 줄 중 가장 왼쪽을 0칸으로 보고 글자 폭만큼 공백
    mono = [ln for ln in out if ln.mono]
    if mono:
        left = min(ln.x0 for ln in mono)
        mw = [w for w in words if _MONO.search(w.get("fontname", "")) and len(w["text"]) > 1]
        cw = (sum((w["x1"] - w["x0"]) / len(w["text"]) for w in mw) / len(mw)) if mw else 6.0
        for ln in mono:
            ln.text = " " * max(0, round((ln.x0 - left) / cw)) + ln.text
    return out, n_chars


def _norm(t: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", t)).strip()


def _strip_running(pages: list[list[_Line]]) -> int:
    """여러 페이지의 맨 위 2줄·맨 아래 2줄에 같은 글이 반복되면(숫자는 같게 봄) 지운다. 쪽 번호만 있는 줄도. → 지운 줄 수"""
    if len(pages) < 2:
        cand: Counter = Counter()
    else:
        cand = Counter(_norm(ln.text) for p in pages for ln in (p[:2] + p[-2:]) if ln.text.strip())
    rep = {t for t, c in cand.items() if c >= max(2, (len(pages) + 1) // 2) and len(t) <= 120}
    removed = 0
    seen: set[str] = set()   # 반복되는 글도 처음 나온 쪽에는 남긴다 (슬라이드 제목 "Coding assignment #1" 같은 정보)
    for p in pages:
        keep = []
        for i, ln in enumerate(p):
            edge = i < 2 or i >= len(p) - 2
            key = _norm(ln.text)
            if edge and _PAGE_NO.match(ln.text):
                removed += 1
                continue
            if edge and key in rep:
                if key in seen:
                    removed += 1
                    continue
                seen.add(key)
            keep.append(ln)
        p[:] = keep
    return removed


def _join_hyphen(lines: list[_Line]) -> int:
    n = 0
    i = 0
    while i < len(lines) - 1:
        a, b = lines[i], lines[i + 1]
        if (not a.mono and not b.mono and re.search(r"[A-Za-z][-\u2010\u00ad]$", a.text) and re.match(r"[a-z]", b.text)
                and b.top - a.bottom < 1.2 * a.size):
            head, _, rest = b.text.partition(" ")
            a.text = a.text[:-1] + head
            if rest:
                b.text = rest
                i += 1
            else:
                lines.pop(i + 1)
            n += 1
            continue
        i += 1
    return n


def pdf_lines(raw: bytes, max_pages: int) -> tuple[list[str], list[tuple[int, int, int]], dict]:
    """PDF → (줄, 페이지 [(쪽, 시작 줄, 끝 줄)] (1부터, 이 문서 안 번호), 메타). 실패하면 PdfError."""
    try:
        import pdfplumber
    except ImportError as e:   # 휠이 없으면 PDF를 받지 않음
        raise PdfError("E_UNSUPPORTED_TYPE", "이 서버에는 PDF 추출 라이브러리(pdfplumber)가 없습니다.") from e
    try:
        pdf = pdfplumber.open(io.BytesIO(raw))
        n_pages = len(pdf.pages)
    except Exception as e:
        raise PdfError("E_PDF_INVALID", f"PDF를 열 수 없습니다 (깨졌거나 암호가 걸린 파일): {type(e).__name__}") from e
    with pdf:
        if n_pages == 0:
            raise PdfError("E_EMPTY", "페이지가 없는 PDF입니다.")
        if n_pages > max_pages:
            raise PdfError("E_TOO_LARGE", f"PDF가 너무 깁니다 ({n_pages}쪽 > {max_pages}쪽).")
        pages: list[list[_Line]] = []
        empty = 0
        for page in pdf.pages:
            try:
                lines, n_chars = _page_lines(page)
            except Exception:   # 페이지 하나가 깨져도 나머지는 읽는다
                lines, n_chars = [], 0
            if n_chars < MIN_PAGE_CHARS or _cid_garbage(lines):
                empty += 1   # 글꼴에 문자 대응표가 없어 '(cid:12)'로만 나오는 쪽도 글자 없는 쪽 (스캔처럼 받아씀)
            pages.append(lines)
    if empty * 2 >= n_pages:
        raise PdfError("E_PDF_NO_TEXT", f"글자를 읽을 수 있는 페이지가 거의 없습니다 ({n_pages - empty}/{n_pages}쪽). "
                                        "스캔하거나 사진으로 만든 PDF는 아직 받을 수 없어요.")
    removed = _strip_running(pages)
    hyph = 0
    out: list[str] = []
    page_map: list[tuple[int, int, int]] = []
    for no, lines in enumerate(pages, 1):
        hyph += _join_hyphen(lines)
        start = len(out) + 1
        out.append(PAGE_HEAD.format(n=no))
        prev: _Line | None = None
        for ln in lines:
            if prev is not None and ln.top - prev.bottom > 0.9 * max(prev.size, ln.size) and out[-1] != "":
                out.append("")   # 문단 경계
            out.append(ln.text.rstrip())
            prev = ln
        while out and out[-1] == "":
            out.pop()
        page_map.append((no, start, len(out)))
    meta = {"pages": n_pages, "empty_pages": empty, "running_lines_removed": removed, "hyphen_joined": hyph,
            "source": "pdf"}
    return out, page_map, meta


def is_page_head(line: str) -> bool:
    return bool(_PAGE_HEAD_RE.match(line))


_CID = re.compile(r"\(cid:\d+\)")


def _cid_garbage(lines: list) -> bool:
    """쪽 글의 절반 이상이 '(cid:N)' 덩어리 (pdfplumber가 글꼴 문자 대응표를 못 찾음)."""
    t = "".join(getattr(x, "text", x) for x in lines)
    if not t:
        return False
    return len("".join(_CID.findall(t))) >= 0.5 * len(t)
