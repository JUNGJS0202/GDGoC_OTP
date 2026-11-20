"""v2-0-2 과제 유형(genre) 판별 평가: 개념 추출만 돌려(번들 생성 없음) task 개념의 genre를 라벨과 비교한다.

  python -m eval.genre_eval                       # 로컬 모델, 유형 세트 + 글·PDF 세트(전부 question이어야 함)
  python -m eval.genre_eval --repeat 3 --tag genre1

라벨: eval/sets/valset_genre.json, valset_text.json, valset_pdf.json 의 labels[].genre (문자열 또는 허용 목록).
지표: 맞힌 비율(모델 → 최종), 모델이 낸 값만의 정확도, 규칙 대체 수, 혼동표. 문제 글은 직접 쓴 것이라 리포트에 실어도 됨.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import generate as G  # noqa: E402
from otp_ai.generate import extract_concepts  # noqa: E402
from otp_ai.ingest.source import ingest_many  # noqa: E402
from otp_ai.llm import LLM, use_provider  # noqa: E402
from eval.run_eval import match, resolve_label  # noqa: E402

_ASSIGN = G.assign_genres
SETS = [("valset_genre.json", "valset_genre"), ("valset_text.json", "valset_text"), ("valset_pdf.json", "valset_pdf"),
        ("valset_proof.json", "valset_proof"), ("valset_language.json", "valset_language")]   # A단계 세트 추가


async def run_once(provider: str) -> list[dict]:
    rows = []
    for spec_name, d in SETS:
        spec = json.loads((ROOT / "eval" / "sets" / spec_name).read_text())
        for f in spec["files"]:
            if f.get("type") != "question" or not any("genre" in lab for lab in f["labels"]):
                continue
            path = ROOT / "samples" / d / f["file"]
            extra = [ROOT / "samples" / d / x for x in f.get("with") or []]
            src = ingest_many([(path.name, path.read_bytes(), False)] + [(x.name, x.read_bytes(), False) for x in extra])
            labels = [{**lab, "range": resolve_label(src.lines, lab)} for lab in f["labels"]]
            model_genre: dict[str, str | None] = {}   # 규칙으로 채우기 전 모델이 낸 값

            def spy(cs, s):
                model_genre.update({c["id"]: c.get("genre") for c in cs if c.get("role") == "task"})
                return _ASSIGN(cs, s)
            G.assign_genres = spy
            llm = LLM(None)
            t0 = time.time()
            with use_provider(provider):
                ex = await extract_concepts(llm, src, None, f"genre-{path.stem}", scope="solve")
            tasks = [c for c in ex.concepts if c.get("role") == "task"]
            m = match(tasks, labels)
            for lab in labels:
                if "genre" not in lab:
                    continue
                want = lab["genre"] if isinstance(lab["genre"], list) else [lab["genre"]]
                cid = m["map"].get(lab["name"])
                c = next((x for x in tasks if x["id"] == cid), None)
                rows.append({"file": f["file"], "label": lab["name"], "want": want, "got": c.get("genre") if c else None,
                             "model": model_genre.get(c["id"]) if c else None, "matched": c is not None,
                             "ok": bool(c) and c.get("genre") in want, "seconds": round(time.time() - t0, 1)})
            print(f"{f['file']:28s} tasks={len(tasks)} "
                  + " ".join(f"{r['label'][:10]}:{r['got']}{'' if r['ok'] else '✗'}" for r in rows if r["file"] == f["file"]),
                  flush=True)
            G.assign_genres = _ASSIGN
    return rows


def report(all_rows: list[list[dict]], started: str, provider: str) -> str:
    rows = [r for rs in all_rows for r in rs]
    ok = sum(r["ok"] for r in rows)
    matched = sum(r["matched"] for r in rows)
    by_model = [r for r in rows if r["model"] is not None]
    conf = collections.Counter((r["want"][0], r["got"]) for r in rows)
    genres = sorted({r["want"][0] for r in rows} | {r["got"] for r in rows if r["got"]})
    L = ["# 과제 유형(genre) 판별 평가", "", f"- 시각: {started} · 공급자: `{provider}` · 반복 {len(all_rows)}회", "",
         "| 지표 | 값 |", "| --- | --- |",
         f"| 정확도 (라벨 {len(rows)}개) | {ok}/{len(rows)} = {ok / max(1, len(rows)):.3f} |",
         f"| 문제 매칭 (task 개념이 라벨 문제에 대응) | {matched}/{len(rows)} |",
         f"| 모델이 genre를 낸 비율 | {len(by_model)}/{matched} |",
         f"| 모델 값만의 정확도 | {sum(r['model'] in r['want'] for r in by_model)}/{len(by_model)} |",
         f"| 규칙으로 채운 것 | {sum(1 for r in rows if r['matched'] and r['model'] is None)} |", "",
         "## 혼동표 (행: 정답 첫 값, 열: 판별)", "",
         "| 정답 \\ 판별 | " + " | ".join(genres) + " | 매칭 안 됨 |", "| --- |" + " --- |" * (len(genres) + 1)]
    for w in genres:
        if not any(r["want"][0] == w for r in rows):
            continue
        L.append(f"| {w} | " + " | ".join(str(conf.get((w, g), 0) or "") for g in genres) + f" | {conf.get((w, None), 0) or ''} |")
    wrong = [r for r in rows if not r["ok"]]
    if wrong:
        L += ["", "## 틀린 것", "", "| 파일 | 문제 | 정답 | 판별 (모델) |", "| --- | --- | --- | --- |"]
        for r in wrong:
            L.append(f"| {r['file']} | {r['label']} | {'/'.join(r['want'])} | {r['got']} ({r['model']}) |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="local")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--tag", default="genre")
    a = ap.parse_args()
    started = datetime.now()
    outdir = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_{a.tag}"
    outdir.mkdir(parents=True)
    all_rows = []
    for i in range(a.repeat):
        print(f"== 반복 {i + 1}/{a.repeat}", flush=True)
        all_rows.append(asyncio.run(run_once(a.provider)))
    (outdir / "results.json").write_text(json.dumps(all_rows, ensure_ascii=False, indent=1))
    (outdir / "report.md").write_text(report(all_rows, started.isoformat(timespec="seconds"), a.provider))
    print("→", outdir / "report.md")


if __name__ == "__main__":
    main()
