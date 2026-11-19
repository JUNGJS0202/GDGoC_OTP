"""규칙 TODO 탐지가 0개일 때 solve 모드가 어떻게 되는지 실측한다 (실제 LLM 호출).

find_todos를 빈 목록으로 바꿔 solve 추출을 돌리고, LLM이 만든 task가
원래 규칙이 찾던 TODO 위치(정답 대용)를 얼마나 덮는지·어떻게 나뉘는지 본다.

  python -m eval.notodo_probe --reps 2 --files <과제.ipynb>...      (ai/ 디렉터리에서)

수업 과제 원본(CAS*.ipynb)은 저장소에 없다. --files로 주거나 ai/ 아래에 두면(.gitignore) 기본으로 쓴다.
결과: eval/results/notodo.jsonl (로컬에만)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import otp_ai.generate as G  # noqa: E402
from otp_ai.ingest.source import ingest  # noqa: E402
from otp_ai.ingest.todos import TodoSite, covered, find_todos  # noqa: E402
from otp_ai.llm import LLM  # noqa: E402


async def probe(llm: LLM, path: Path, rep: int, hide: bool) -> dict:
    src = ingest(path.read_bytes(), path.name)
    truth = [t.as_dict() for t in find_todos(src)]
    G.find_todos = (lambda s: []) if hide else find_todos
    notes: list[str] = []

    async def on_note(m: str) -> None:
        notes.append(m)

    t0 = time.time()
    res = await G.extract_concepts(llm, src, None, f"probe-{path.stem}-{rep}", on_note, scope="solve")
    tasks = [c for c in res.concepts if c.get("role") == "task"]
    # 각 정답 TODO가 어느 task에 들어갔는지
    owner = []
    for s in truth:
        st = TodoSite(s["start"], s["end"], s["kind"], s["where"])
        owner.append(next((c["id"] for c in tasks if covered(st, c["ranges"])), None))
    per_task = {c["id"]: owner.count(c["id"]) for c in tasks}
    return {
        "file": path.name, "rep": rep, "hide": hide, "sec": round(time.time() - t0),
        "scope": res.scope, "note": res.note, "n": len(res.concepts), "tasks": len(tasks),
        "prereqs": sum(c.get("role") == "prereq" for c in res.concepts),
        "truth": len(truth), "covered": sum(o is not None for o in owner),
        "uncovered": [f"L{s['start']}-{s['end']} {s['where']}" for s, o in zip(truth, owner) if o is None],
        "empty_tasks": sum(v == 0 for v in per_task.values()),        # 정답 TODO를 하나도 안 덮는 task
        "multi_tasks": sum(v > 1 for v in per_task.values()),         # 정답 TODO 여러 개를 한 task로 묶음
        "max_task_lines": max((sum(r[1] - r[0] + 1 for r in c["ranges"]) for c in tasks), default=0),
        "src_lines": src.n_lines,
        "concepts": [f"{c['id']} {c.get('role') or c['kind']} {c['name']} {c['ranges']} todo={per_task.get(c['id'], '-')}"
                     for c in res.concepts],
        "notes": notes,
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--out", default=str(ROOT / "eval" / "results" / "notodo.jsonl"))
    ap.add_argument("--files", nargs="*")
    a = ap.parse_args()
    files = [Path(f) for f in a.files] if a.files else sorted(ROOT.glob("CAS*.ipynb"))
    if not files:
        print("과제 파일이 없습니다. --files로 .py/.ipynb 파일을 지정하세요.")
        return
    llm = LLM()
    with open(a.out, "a") as fp:
        for rep in range(1, a.reps + 1):
            for f in files:
                r = await probe(llm, f, rep, hide=True)
                fp.write(json.dumps(r, ensure_ascii=False) + "\n")
                fp.flush()
                print(f"{r['file'][:30]:30s} rep{rep} scope={r['scope']:5s} task={r['tasks']:2d} prereq={r['prereqs']} "
                      f"TODO {r['covered']}/{r['truth']} empty={r['empty_tasks']} multi={r['multi_tasks']} "
                      f"maxlines={r['max_task_lines']} {r['sec']}s", flush=True)
    await llm.aclose()


if __name__ == "__main__":
    asyncio.run(main())
