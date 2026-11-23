"""v2-1: 사진 방향 판별 정확도. 정답 = samples/real_ocr/orientation_truth.json (EXIF 적용 후 반시계로 돌릴 각도, 사람이 확인).
  .venv/bin/python -m eval.orient_eval [--root 사진폴더]
사진은 git 제외(사용자 교재 촬영본)라 리포트에는 파일 이름과 각도만 쓴다."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.ocr import detect_rotation  # noqa: E402
from otp_ai.ingest.images import image_file_pages  # noqa: E402
from otp_ai.llm import use_provider  # noqa: E402
from eval.ocr_eval import CountingLLM  # noqa: E402


async def run(root: Path, provider: str) -> list[dict]:
    truth = json.loads((ROOT / "samples/real_ocr/orientation_truth.json").read_text())
    rows = []
    for name, want in truth.items():
        f = root / name
        if not f.exists():
            continue
        llm = CountingLLM()
        t0 = time.time()
        with use_provider(provider):
            got = await detect_rotation(llm, image_file_pages(f.read_bytes())[0].png)
        rows.append({"file": name, "want": want, "got": got or 0, "ok": (got or 0) == want, "calls": llm.calls,
                     "seconds": round(time.time() - t0, 1)})
        print(f"{name:50s} want={want:3d} got={got} calls={llm.calls}", flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/storage/AI/OTP/실제 과제들")
    ap.add_argument("--provider", default="local")
    a = ap.parse_args()
    started = datetime.now()
    out = ROOT / "eval" / "results" / f"{started:%Y%m%d_%H%M%S}_orient"
    out.mkdir(parents=True)
    rows = asyncio.run(run(Path(a.root), a.provider))
    (out / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    ok = sum(r["ok"] for r in rows)
    by = {}
    for r in rows:
        b = by.setdefault(r["want"], [0, 0])
        b[0] += r["ok"]
        b[1] += 1
    L = ["# 사진 방향 판별 (v2-1)", "", f"- 시각: {started.isoformat(timespec='seconds')}, 공급자 `{a.provider}`", "",
         f"- **맞힘 {ok}/{len(rows)}**, 사진당 호출 평균 {sum(r['calls'] for r in rows) / max(1, len(rows)):.2f}번, "
         f"평균 {sum(r['seconds'] for r in rows) / max(1, len(rows)):.1f}초", "",
         "| 정답 각도 | 맞힘 |", "| --- | --- |"] + [f"| {k} | {v[0]}/{v[1]} |" for k, v in sorted(by.items())] + \
        ["", "## 틀린 사진", ""] + [f"- {r['file']}: 정답 {r['want']}, 판별 {r['got']}" for r in rows if not r["ok"]]
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("→", out / "report.md")


if __name__ == "__main__":
    main()
