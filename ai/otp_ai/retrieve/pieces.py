"""v3-3 조각 나누기: 원문(문서 리스트)을 검색 단위 조각으로. 조각마다 문서·경로·전역 줄 범위를 가져 근거 줄 체계가 그대로 유지된다.

- 코드 문서: 청크(함수·클래스 단위)를 바탕으로, 작은 청크는 이웃과 합치고(SMALL 미만) 큰 청크는 줄 단위로 자름(MAX 넘음).
- 글·데이터 문서: 빈 줄(문단)·쪽 머리줄 경계로 TARGET 토큰 안팎씩 묶음.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..ingest.source import Source

SMALL, TARGET, MAX = 120, 350, 800


def tok(text: str) -> int:
    ascii_n = sum(1 for ch in text if ord(ch) < 128)
    return int(ascii_n / 3.2 + (len(text) - ascii_n)) + 1


@dataclass
class Piece:
    id: int
    doc: str        # 문서 id (d3)
    path: str       # 문서 경로(또는 이름)
    start: int      # 전역 줄 (포함)
    end: int
    kind: str       # code | text | data
    tokens: int = 0

    def as_dict(self) -> dict:
        return {"id": self.id, "doc": self.doc, "path": self.path, "start": self.start, "end": self.end, "kind": self.kind,
                "tokens": self.tokens}


def _cut(src: Source, s: int, e: int) -> list[tuple[int, int]]:
    """[s, e]를 MAX 토큰 이하 줄 구간들로."""
    out, a, acc = [], s, 0
    for ln in range(s, e + 1):
        t = tok(src.lines[ln - 1]) + 1
        if acc + t > MAX and ln > a:
            out.append((a, ln - 1))
            a, acc = ln, 0
        acc += t
    out.append((a, e))
    return out


def _code_spans(src: Source, ds: int, de: int) -> list[tuple[int, int]]:
    chunks = sorted((c.start, c.end) for c in src.chunks if ds <= c.start and c.end <= de)
    spans: list[tuple[int, int]] = []
    cur = ds
    for s, e in chunks:   # 청크 사이 빈틈(import·전역 선언)도 조각으로
        if s < cur:
            continue
        if s > cur:
            spans.append((cur, s - 1))
        spans.append((s, e))
        cur = e + 1
    if cur <= de:
        spans.append((cur, de))
    return spans


def _text_spans(src: Source, ds: int, de: int) -> list[tuple[int, int]]:
    """문단(빈 줄)·쪽 머리줄([p.N])·마크다운 제목 경계."""
    spans, a = [], ds
    for ln in range(ds, de + 1):
        t = src.lines[ln - 1].strip()
        boundary = (not t) or t.startswith("[p.") or t.startswith("[s.") or t.startswith("#")
        if boundary and ln > a:
            spans.append((a, ln - 1))
            a = ln
    spans.append((a, de))
    return spans


def build_pieces(src: Source) -> list[Piece]:
    out: list[Piece] = []
    for d in src.documents:
        path = getattr(d, "shown", None) or d.name
        spans = _code_spans(src, d.start, d.end) if d.kind == "code" else _text_spans(src, d.start, d.end)
        spans = [(s, e) for s, e in spans if any(src.lines[i - 1].strip() for i in range(s, e + 1))]
        merged: list[list[int]] = []
        for s, e in spans:   # 작은 구간은 앞과 합침 (TARGET까지)
            t = tok(src.text(s, e))
            if merged and (merged[-1][2] < SMALL or t < SMALL) and merged[-1][2] + t <= TARGET:
                merged[-1][1], merged[-1][2] = e, merged[-1][2] + t
            else:
                merged.append([s, e, t])
        for s, e, t in merged:
            for a, b in (_cut(src, s, e) if t > MAX else [(s, e)]):
                out.append(Piece(len(out), d.id, path, a, b, "code" if d.kind == "code" else ("data" if d.kind == "data" else "text"),
                                 tok(src.text(a, b))))
    return out
