"""v2-1 이미지 입력 검증: 실제 촬영·스캔·손글씨·수식·도표를 정답과 비교 (공급자별).

  .venv/bin/python -m eval.ocr_gold --providers local                      # samples/real_ocr/ 의 모든 세트
  .venv/bin/python -m eval.ocr_gold --providers local claude:claude-haiku-5-5 --sets handwriting math

자료 (git 제외, 교재·개인 자료):
  samples/real_ocr/<세트>/<이름>.(jpg|jpeg|png|webp|pdf)   원본 (pdf는 스캔본 = 쪽 전체 받아쓰기)
  samples/real_ocr/<세트>/<이름>.txt                       정답 (손으로 옮긴 글, 수식은 $…$ LaTeX)
  samples/real_ocr/<세트>/<이름>.items.json                (도표만) 빠짐없이 옮겨야 할 항목 ["Member", "borrows", …]
세트 이름 예: scan(실제 스캔·촬영 인쇄물), handwriting(손글씨), math(수식 많은 쪽), diagram(ERD·순서도·회로·그래프), lowres(저해상도).

지표: CER(서식 차이 제외, ocr_eval과 같음), 지어낸 줄(정답 어느 줄과도 비슷하지 않은 줄) 비율, [판독 불가] 수,
수식 일치(정답의 $…$ 수식 중 받아쓴 글에 같은 수식이 있는 비율, LaTeX 표기 차이 무시), 도표 항목 재현율, 시간·토큰.
받아쓴 원문은 결과 폴더의 gold_*.txt(git 제외)에만, 리포트에는 수치만 쓴다 (저작권).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ocr import SUSPECT_LINE, UNREADABLE, transcribe_inputs  # noqa: E402
from otp_ai.validate import latex_norm, similarity  # noqa: E402
from otp_ai.llm import use_provider  # noqa: E402
from eval.ocr_eval import CountingLLM, _norm, _text_of, cer  # noqa: E402

GOLD = ROOT / "samples" / "real_ocr"
EXTS = (".jpg", ".jpeg", ".png", ".webp", ".pdf")
_MATH = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)


_BLANK = re.compile(r"_{2,}|^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$", re.M)   # 빈칸 밑줄, 마크다운 표 구분 줄


def prep(t: str) -> str:
    """서식 차이로 세지 않을 것: 빈칸 밑줄(____), 마크다운 표 구분 줄(---|---)·제목(#)·굵게(**), LaTeX 표기 차이."""
    t = t.replace(SUSPECT_LINE, "")   # 확인 필요 안내 줄은 받아쓴 글이 아님
    t = re.sub(r"^#{1,6}\s+", "", t, flags=re.M).replace("**", "")   # 마크다운 제목·굵게 표시
    return _BLANK.sub("", latex_norm(t))


def scripts(t: str) -> dict[str, float]:
    """글자 체계 비율: 한글·가나·한자·라틴. 번역해 옮긴 경우(일본어 쪽을 한국어로) 잡으려고."""
    c = {"hangul": 0, "kana": 0, "han": 0, "latin": 0}
    for ch in t:
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3:
            c["hangul"] += 1
        elif 0x3040 <= o <= 0x30FF:
            c["kana"] += 1
        elif 0x4E00 <= o <= 0x9FFF:
            c["han"] += 1
        elif ch.isascii() and ch.isalpha() or 0xC0 <= o <= 0x24F:
            c["latin"] += 1
    n = sum(c.values()) or 1
    return {k: v / n for k, v in c.items()}


def script_shift(pred: str, truth: str) -> float:
    """글자 체계 비율 차이의 합/2 (0 = 같음, 1 = 전혀 다름). 0.3 넘으면 다른 언어로 옮긴 것."""
    a, b = scripts(pred), scripts(truth)
    return round(sum(abs(a[k] - b[k]) for k in a) / 2, 3)


def hallucinated(pred: str, truth: str) -> tuple[int, int]:
    """받아쓴 줄(공백 빼고 5자 이상) 중 정답 어느 줄과도 비슷하지 않은(3-gram 유사도 < 0.4) 줄 수."""
    tl = [x for x in (re.sub(r"\s+", "", ln) for ln in truth.splitlines()) if len(x) >= 3]
    pl = [x for x in (re.sub(r"\s+", "", ln) for ln in pred.splitlines())
          if len(x) >= 5 and UNREADABLE not in x and not x.startswith(("[p.", "[그림", "[그림설명]"))]
    bad = sum(1 for p in pl if not any(similarity(p, t) >= 0.4 or p in t or t in p for t in tl))
    return bad, len(pl)


_TEX_SYN = [("\\geq", "\\ge"), ("\\leq", "\\le"), ("\\neq", "\\ne"), ("\\varepsilon", "\\epsilon"), ("\\lbrace", "\\{"),
            ("\\rbrace", "\\}"), ("\\left", ""), ("\\right", ""), ("\\,", ""), ("\\;", ""), ("\\text", ""), ("\\mathrm", "")]


def _tex(t: str) -> str:
    """같은 기호의 다른 표기(\\geq/\\ge, \\varepsilon/\\epsilon, \\left( 등)를 하나로."""
    for a, b in _TEX_SYN:
        t = t.replace(a, b)
    return t


def formulas(text: str) -> list[str]:
    return [re.sub(r"\s+", "", _tex(latex_norm("$" + (a or b) + "$"))) for a, b in _MATH.findall(text)]


def math_match(pred: str, truth: str) -> tuple[int, int]:
    want = [f for f in formulas(truth) if len(f) >= 2]
    got = formulas(pred) + [re.sub(r"\s+", "", _tex(latex_norm(pred)))]   # $ 없이 옮긴 수식도 글 속에서 찾음
    return sum(1 for w in want if any(w == g or w in g or similarity(w, g) >= 0.8 for g in got)), len(want)


_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")


def _inorm(t: str) -> str:
    """항목 비교용: 아래 첨자(Q₀, Q_0, Q_{0})·$·백슬래시 차이 무시."""
    t = t.translate(_SUB)
    t = re.sub(r"[$_{}\\]", "", t)
    return _norm(t).lower()


def item_recall(pred: str, items: list[str]) -> tuple[int, int]:
    p = _inorm(pred)
    return sum(1 for it in items if _inorm(it) in p), len(items)


async def run(providers: list[str], sets: list[str] | None, outdir: Path) -> list[dict]:
    rows = []
    files = sorted(f for d in sorted(GOLD.iterdir()) if d.is_dir() and (not sets or d.name in sets)
                   for f in d.iterdir() if f.suffix.lower() in EXTS and f.with_suffix(".txt").exists())
    if not files:
        print(f"정답이 있는 자료가 없습니다: {GOLD}/<세트>/<이름>.(jpg|png|pdf) + <이름>.txt")
        return rows
    for spec in providers:
        prov, _, model = spec.partition(":")
        for f in files:
            truth = f.with_suffix(".txt").read_text()
            items_p = f.with_suffix(".items.json")
            items = json.loads(items_p.read_text()) if items_p.exists() else []
            llm = CountingLLM()
            t0 = time.time()
            with use_provider(prov, model or None):
                docs = await transcribe_inputs(llm, [(f.name, f.read_bytes(), False)], figures=False)
            text = _text_of(docs.get(f.name))
            text_p, truth_p = prep(text), prep(truth)
            (outdir / f"gold_{prov}_{f.parent.name}_{f.stem}.txt").write_text(text)
            h, n = hallucinated(text_p, truth_p)
            mm, mn = math_match(text, truth)
            ir, inn = item_recall(text, items)
            rows.append({"provider": spec, "set": f.parent.name, "file": f.name, "cer": round(cer(text_p, truth_p), 4), "shift": script_shift(text, truth),
                         "rot": getattr(docs.get(f.name), "rotations", None),
                         "agree": getattr(docs.get(f.name), "agreement", None),
                         "retried": getattr(docs.get(f.name), "retried", 0),
                         "suspect": getattr(docs.get(f.name), "suspect", []),
                         "halluc": f"{h}/{n}", "unreadable": text.count(UNREADABLE), "math": f"{mm}/{mn}" if mn else "-",
                         "items": f"{ir}/{inn}" if inn else "-", "seconds": round(time.time() - t0, 1), "calls": llm.calls,
                         "prompt_tokens": llm.ptok, "completion_tokens": llm.ctok,
                         "failed": getattr(docs.get(f.name), "failed", None)})
            r = rows[-1]
            print(f"{spec:26s} {r['set']:12s} {f.name:28s} CER={r['cer']:.3f} 지어냄={r['halluc']} 판독불가={r['unreadable']} "
                  f"수식={r['math']} 항목={r['items']} {r['seconds']}s", flush=True)
    return rows


def report(rows: list[dict], started: str) -> str:
    L = ["# 실제 이미지 받아쓰기 평가 (v2-1)", "", f"- 시각: {started}", "", "## 세트·공급자별 평균", "",
         "| 공급자 | 세트 | 파일 수 | CER 평균 | 지어낸 줄 | 판독 불가 | 수식 일치 | 도표 항목 | 쪽당 시간(s) |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    keys = sorted({(r["provider"], r["set"]) for r in rows})

    def frac(vals):
        a = [tuple(map(int, v.split("/"))) for v in vals if v != "-"]
        return f"{sum(x for x, _ in a)}/{sum(y for _, y in a)}" if a else "-"
    for p, s in keys:
        rs = [r for r in rows if r["provider"] == p and r["set"] == s]
        L.append(f"| `{p}` | {s} | {len(rs)} | {sum(r['cer'] for r in rs) / len(rs):.3f} | {frac([r['halluc'] for r in rs])} | "
                 f"{sum(r['unreadable'] for r in rs)} | {frac([r['math'] for r in rs])} | {frac([r['items'] for r in rs])} | "
                 f"{sum(r['seconds'] for r in rs) / len(rs):.1f} |")
    L += ["", "## 파일별 (받아쓴 글은 저작권 때문에 싣지 않음)", "",
          "| 공급자 | 세트 | 파일 | CER | 언어 바뀜 | 돌린 각도 | 교차 확인 | 다시 | 확인 필요 쪽 | 지어낸 줄 | 판독 불가 | 수식 | 항목 | 시간(s) | 토큰 (입력/출력) |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        L.append(f"| `{r['provider']}` | {r['set']} | {r['file']} | {r['cer']:.3f} | {r['shift']} | {r['rot']} | {r['agree']} | {r['retried']} | {r['suspect']} | {r['halluc']} | {r['unreadable']} | {r['math']} | "
                 f"{r['items']} | {r['seconds']} | {r['prompt_tokens']}/{r['completion_tokens']} |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--providers", nargs="+", default=["local"])
    ap.add_argument("--sets", nargs="*")
    ap.add_argument("--tag", default="ocr_gold")
    ap.add_argument("--no-orient", action="store_true", help="방향 판별 끔 (EXIF만 적용) — 비교용")
    a = ap.parse_args()
    if a.no_orient:
        from otp_ai.config import settings
        settings.ocr_orient = False
    started = datetime.now()
    outdir = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag}"
    outdir.mkdir(parents=True)
    rows = asyncio.run(run(a.providers, a.sets, outdir))
    (outdir / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    (outdir / "report.md").write_text(report(rows, started.isoformat(timespec="seconds")))
    print("→", outdir / "report.md")


if __name__ == "__main__":
    main()
