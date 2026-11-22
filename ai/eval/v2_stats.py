"""v2 정량 요약: genre_a_eval 결과(results.json)를 모아 세트·유형별 표를 만든다 (데이터 수, 비율, 95% 신뢰구간, 반복 실행 평균·범위).

  .venv/bin/python -m eval.v2_stats --runs F1_ F2_ F3_ --out eval/results/v2_final_stats.md   # 태그 앞부분으로 반복 실행 묶기
  .venv/bin/python -m eval.v2_stats --dirs eval/results/<dir> ...                               # 결과 폴더 직접

지표 (답안 하나 = 데이터 하나)
- 맞는 답 통과: 맞는 답(correct·good·clean·good_a·good_b)이 looks_correct를 받은 비율 (높을수록 트집이 적음)
- 틀린 답 막음: 틀린 답이 looks_correct가 아닌 비율 (높을수록 좋음, 1이어야 함)
- 심은 오류 짚음: 틀린 답에 심은 오류를 점검 글이 가리킨 비율 (증명은 '틀린 이유를 짚음')
- 판정 정확도: 두 기대(맞는 답 통과, 틀린 답 막음)를 합친 비율
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "eval" / "results"
GOOD = {"correct", "good", "clean", "good_a", "good_b"}
GENRE_KO = {"proof": "증명", "language": "외국어", "data": "데이터 분석", "lab": "실험 보고서", "reading": "읽기(논문)", "case": "사례 분석",
            "design": "설계", "proposal": "기획서·발표", "question": "글 문제"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """이항 비율의 95% Wilson 구간 (작은 표본·0/1 근처에서도 쓸 만함)."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def tally(rows: list[dict]) -> dict:
    t = defaultdict(int)
    for r in rows:
        good = r["answer"] in GOOD
        ok = r["verdict"] == "looks_correct"
        t["n"] += 1
        if good:
            t["good_n"] += 1
            t["good_pass"] += ok
        else:
            t["bad_n"] += 1
            t["bad_block"] += not ok
            if "flaw_found" in r and r["flaw_found"] is not None:
                t["pl_n"] += 1
                t["pl_found"] += bool(r["flaw_found"])
            for p in r.get("planted") or []:
                t["pl_n"] += 1
                t["pl_found"] += bool(p["found"])
        t["sec"] += r.get("seconds") or 0
        t["major"] += r.get("major") or 0
        t["minor"] += r.get("minor") or 0
    return t


def frac(k, n) -> str:
    if not n:
        return "-"
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({k / n:.0%}, {lo:.0%}–{hi:.0%})"


def load(d: Path) -> list[dict]:
    f = d / "results.json"
    data = json.loads(f.read_text()) if f.exists() else []
    return data if isinstance(data, list) else []   # run_eval(코드 과제) 결과는 형식이 달라 여기서는 뺀다


def set_name(d: Path) -> str:
    m = re.search(r"_(final_[a-z]+|paper2_real|paper_real|[a-z_]+?)$", d.name)
    return m.group(1) if m else d.name


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="*", default=[], help="태그 앞부분 (예: F1_ F2_ F3_) — 같은 세트를 반복한 실행 묶음")
    ap.add_argument("--dirs", nargs="*", default=[])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    groups: dict[str, list[Path]] = defaultdict(list)   # 세트 → 실행 폴더들
    for pre in a.runs:
        for d in sorted(RES.glob(f"*_{pre}*")):
            if (d / "results.json").exists() and load(d):
                groups[d.name.split(pre, 1)[1]].append(d)
    for d in map(Path, a.dirs):
        groups[set_name(d)].append(d)
    L = ["| 세트 | 유형 | 실행 | 답안 | 맞는 답 통과 | 틀린 답 막음 | 심은 오류 짚음 | 판정 정확도 | 실행별 판정 정확도 (평균 ± 표준편차) |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    by_genre: dict[str, list[dict]] = defaultdict(list)
    total = defaultdict(int)
    for name, dirs in sorted(groups.items()):
        rows_all, accs = [], []
        for d in dirs:
            rows = load(d)
            rows_all += rows
            t = tally(rows)
            if t["n"]:
                accs.append((t["good_pass"] + t["bad_block"]) / t["n"])
        t = tally(rows_all)
        genre = rows_all[0]["genre"] if rows_all else "-"
        by_genre[genre] += rows_all
        for k, v in t.items():
            total[k] += v
        sd = f"{statistics.mean(accs):.0%} ± {statistics.stdev(accs):.0%}" if len(accs) > 1 else (f"{accs[0]:.0%}" if accs else "-")
        L.append(f"| {name} | {GENRE_KO.get(genre, genre)} | {len(dirs)} | {t['n']} | {frac(t['good_pass'], t['good_n'])} | "
                 f"{frac(t['bad_block'], t['bad_n'])} | {frac(t['pl_found'], t['pl_n'])} | {frac(t['good_pass'] + t['bad_block'], t['n'])} | {sd} |")
    L.append(f"| **전체** | | | {total['n']} | {frac(total['good_pass'], total['good_n'])} | {frac(total['bad_block'], total['bad_n'])} | "
             f"{frac(total['pl_found'], total['pl_n'])} | {frac(total['good_pass'] + total['bad_block'], total['n'])} | |")
    L += ["", "괄호: 비율, 95% Wilson 신뢰구간. 답안 하나를 데이터 하나로 셈(반복 실행은 합침).", ""]
    L += ["| 유형 | 답안 | 맞는 답 통과 | 틀린 답 막음 | 심은 오류 짚음 | 답안당 major / minor | 답안당 점검 시간 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for g, rows in sorted(by_genre.items()):
        t = tally(rows)
        L.append(f"| {GENRE_KO.get(g, g)} | {t['n']} | {frac(t['good_pass'], t['good_n'])} | {frac(t['bad_block'], t['bad_n'])} | "
                 f"{frac(t['pl_found'], t['pl_n'])} | {t['major'] / max(1, t['n']):.2f} / {t['minor'] / max(1, t['n']):.2f} | {t['sec'] / max(1, t['n']):.0f}초 |")
    out = "\n".join(L) + "\n"
    if a.out:
        Path(a.out).write_text(out)
    print(out)


if __name__ == "__main__":
    main()
