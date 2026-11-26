"""학습메이트 대사 .md → 화면용 JS (frontend/js/mate-lines.js).

    python3 frontend/tools/mate_lines.py

`frontend/lines/*.md`의 표(| 키 | 상황 | 대사 |)를 읽는다. 같은 키가 여러 줄이면 목록(무작위로 하나).
md 안의 조사 표기 {name:가}는 화면 쪽 표기 {name|가}로 바꾼다 (md 표의 | 와 겹치지 않게 md에서는 : 를 씀).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # frontend/
SRC = ROOT / "lines"
OUT = ROOT / "js" / "mate-lines.js"
KEY = re.compile(r"^[a-z]+\.[A-Za-z]+$")


def parse(md: str) -> tuple[str, dict]:
    mid = re.search(r"^- id:\s*(\w+)", md, re.M)
    if not mid:
        raise ValueError("'- id: …' 줄이 없습니다")
    lines: dict[str, list[str]] = {}
    for row in md.splitlines():
        if not row.startswith("|"):
            continue
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) < 3 or not KEY.match(cells[0]):
            continue
        text = "|".join(cells[2:]).strip()            # 대사 안에 | 가 있어도 붙여서
        text = re.sub(r"\{(\w+):([가-힣]+)\}", r"{\1|\2}", text)
        if text:
            lines.setdefault(cells[0], []).append(text)
    return mid.group(1), {k: (v[0] if len(v) == 1 else v) for k, v in lines.items()}


def main() -> None:
    out = {}
    for p in sorted(SRC.glob("*.md")):
        mid, lines = parse(p.read_text())
        out[mid] = lines
        print(f"{p.name}: {mid} · 키 {len(lines)}개")
    OUT.write_text("/* 자동 생성: frontend/tools/mate_lines.py ← frontend/lines/*.md. 직접 고치지 말고 .md를 고친 뒤 다시 만드세요. */\n"
                   "window.MATE_LINES = " + json.dumps(out, ensure_ascii=False, indent=1) + ";\n")
    print("→", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
