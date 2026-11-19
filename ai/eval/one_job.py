"""한 파일을 파이프라인으로 처리하고 결과를 요약 출력.

  python -m eval.one_job <파일> [goal] [scope]        (ai/ 디렉터리에서)
"""
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai.llm import LLM  # noqa: E402
from otp_ai.runner import run_job  # noqa: E402


async def main(path: str, goal: str = "explain", scope: str = "full"):
    calls: list[dict] = []
    llm = LLM(log_hook=lambda rec: calls.append(rec) or len(calls))
    p = Path(path)
    t0 = time.time()
    job = await run_job(llm, p.read_bytes(), p.name, goal=goal, scope=scope)
    print("job", job.job_id, job.status, job.error_code, job.error_message, job.title, f"{time.time() - t0:.0f}s")
    for c in job.concepts:
        b = job.bundles[c["id"]]
        print(f"- {c['id']} [{c['kind']}/{c.get('role')}] {c['name']} {c['ranges']} :: {c['summary']}  -> {b.status} attempts={b.attempts}")
        if b.status == "ok":
            print("   task:", b.rubric["task"])
            for pt in b.rubric["points"]:
                print("   *", pt["id"], pt["lines"], pt["text"])
            print("   blocks:", [x["type"] for x in b.lesson["blocks"]], "hints:", len(b.hints))
        else:
            print("   fail:", b.fail_reason)
    for a in job.attempt_log:
        if a["verdict"] != "ok":
            print("  attempt", a["concept_id"], a["attempt"], a["verdict"], "; ".join(a["reasons"])[:300])
    for c in calls:
        print("  call", {k: c[k] for k in ("purpose", "prompt_tokens", "completion_tokens", "finish_reason", "latency_ms")})
    await llm.aclose()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
