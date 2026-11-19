"""구현 점검 빠른 확인: 파일 하나를 과제 해결 모드로 처리하고 첫 TODO에 코드 여러 개를 점검.

  python -m eval.check_probe <파일> <코드파일>...        (ai/ 디렉터리에서)
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import grading as G  # noqa: E402
from otp_ai.llm import LLM  # noqa: E402
from otp_ai.runner import run_job  # noqa: E402


async def main(path: str, *codes: str) -> None:
    llm = LLM()
    p = Path(path)
    job = await run_job(llm, p.read_bytes(), p.name, goal="explain", scope="solve")
    c = next(x for x in job.concepts if x.get("role") == "task")
    b = job.bundles[c["id"]]
    for code in codes:
        r = await G.check_implementation(llm, job.source, c, b.rubric, Path(code).read_text(), job_id=job.job_id)
        print(Path(code).name, r["verdict"], [(i["status"], i["comment"][:70]) for i in r["items"]])
    await llm.aclose()


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
