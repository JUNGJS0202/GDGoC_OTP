"""v3-1 격리된 Python 실행 (Deno + Pyodide). LLM이 쓴 검산 코드만 돌린다 (학생 코드는 브라우저에서).

세 겹:
1) 정적 검사 (`static_check`): import 허용 목록, 위험한 이름·속성(eval·exec·open·__import__·getattr·dunder 속성) 거부,
   긴 문자열 상수 거부(원문을 코드에 다시 써서 지시를 옮기지 못하게), 코드 20KB.
2) Python 안의 길 끊기 (sandbox/runner.mjs): js·pyodide·micropip import 막음, 사용자 코드는 새 이름공간.
3) 격리 (Deno 권한): `--allow-read=<pyodide 폴더>`만. 네트워크·쓰기·환경 변수·하위 프로세스 없음.
   시간(부팅 뒤 사용자 코드 5초)·메모리(RSS 512MB)·출력(64KB)은 여기서 재고 넘으면 프로세스를 죽인다.
실행기가 없거나 실패하면 {ok: False, error: "E_SANDBOX_UNAVAILABLE"} — 호출하는 쪽은 검산 없이 지금처럼 동작.
"""
from __future__ import annotations

import ast
import asyncio
import json
import os
import time
from pathlib import Path

from .config import settings

ALLOWED_IMPORTS = {"math", "cmath", "fractions", "decimal", "statistics", "itertools", "functools", "json", "sympy", "numpy", "scipy",
                   "mpmath", "collections", "operator", "random"}
PACKAGES = {"sympy": ["sympy", "mpmath"], "mpmath": ["mpmath"], "numpy": ["numpy"], "scipy": ["numpy", "scipy"]}
BANNED_NAMES = {"__import__", "eval", "exec", "open", "compile", "getattr", "setattr", "delattr", "globals", "locals", "vars", "input",
                "breakpoint", "help", "exit", "quit", "memoryview", "__builtins__", "__loader__", "__spec__"}
MAX_CODE = 20_000
MAX_STR = 200
MAX_OUT = 64 * 1024
_SEM: asyncio.Semaphore | None = None


def static_check(code: str) -> tuple[bool, str | None, list[str]]:
    """→ (통과, 거부 이유, 필요한 패키지)."""
    if len(code) > MAX_CODE:
        return False, "code too large", []
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"syntax: {e.msg} (line {e.lineno})", []
    pk: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            if isinstance(n, ast.ImportFrom) and n.level:
                return False, "relative import", []
            for m in mods:
                top = m.split(".")[0]
                if top not in ALLOWED_IMPORTS:
                    return False, f"import not allowed: {m}", []
                pk.update(PACKAGES.get(top, []))
        elif isinstance(n, ast.Name) and n.id in BANNED_NAMES:
            return False, f"name not allowed: {n.id}", []
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr.endswith("__"):
            return False, f"attribute not allowed: {n.attr}", []
        elif isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)) and len(n.value) > MAX_STR:
            return False, "long string constant", []
    return True, None, sorted(pk)


def available() -> bool:
    return Path(settings.sandbox_deno).exists() and (Path(settings.sandbox_dir) / "runner.mjs").exists()


def _rss_mb(pid: int) -> float:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


async def run_python(code: str, *, timeout: float | None = None, memory_mb: int | None = None, _static: bool = True) -> dict:
    """→ {ok, result, stdout, error, stage, ms}. stage: static | sandbox | timeout | memory | output | crash | unavailable."""
    global _SEM
    t0 = time.monotonic()
    ok, why, pk = static_check(code)
    if not _static:   # 탈출 시도 평가 전용: 정적 검사를 건너뛰고 격리만 시험
        ok, pk = True, sorted({x for v in PACKAGES.values() for x in v} & {"sympy", "mpmath", "numpy"}) if "import" in code else []
    if not ok:
        return {"ok": False, "result": None, "stdout": "", "error": why, "stage": "static", "ms": 0}
    if not available():
        return {"ok": False, "result": None, "stdout": "", "error": "E_SANDBOX_UNAVAILABLE", "stage": "unavailable", "ms": 0}
    if _SEM is None:
        _SEM = asyncio.Semaphore(settings.sandbox_concurrency)
    timeout = timeout or settings.sandbox_timeout_s
    memory_mb = memory_mb or settings.sandbox_memory_mb
    d = Path(settings.sandbox_dir)
    cmd = [settings.sandbox_deno, "run", "--no-prompt", "--no-config", "--no-lock", f"--allow-read={d / 'node_modules' / 'pyodide'}",
           f"--v8-flags=--max-old-space-size={memory_mb}", str(d / "runner.mjs")]
    env = {"PATH": "/usr/bin:/bin", "HOME": str(d), "DENO_DIR": str(d / ".deno_cache"), "NO_COLOR": "1"}   # 백엔드 환경 변수(키)를 넘기지 않음
    async with _SEM:
        proc = await asyncio.create_subprocess_exec(*cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE, env=env, cwd=str(d), start_new_session=True)
        stage, ready_at = None, None
        out = bytearray()

        async def read_out():
            while chunk := await proc.stdout.read(65536):
                out.extend(chunk)
                if len(out) > MAX_OUT * 4:
                    return "output"
            return None

        async def read_err():
            nonlocal ready_at
            while line := await proc.stderr.readline():
                if line.strip() == b"READY" and ready_at is None:
                    ready_at = time.monotonic()
            return None

        proc.stdin.write(json.dumps({"code": code, "packages": pk}).encode())
        await proc.stdin.drain()
        proc.stdin.close()
        ro, re_ = asyncio.create_task(read_out()), asyncio.create_task(read_err())
        while proc.returncode is None:
            now = time.monotonic()
            if ro.done() and ro.result() == "output":
                stage = "output"
            elif _rss_mb(proc.pid) > memory_mb:
                stage = "memory"
            elif ready_at is None and now - t0 > settings.sandbox_boot_s:
                stage = "timeout"
            elif ready_at is not None and now - ready_at > timeout:
                stage = "timeout"
            if stage:
                try:
                    os.killpg(proc.pid, 9)
                except ProcessLookupError:
                    pass
                break
            try:
                await asyncio.wait_for(asyncio.shield(proc.wait()), 0.05)
            except asyncio.TimeoutError:
                pass
        await proc.wait()
        for t in (ro, re_):
            t.cancel()
    ms = round((time.monotonic() - t0) * 1000)
    if stage:
        return {"ok": False, "result": None, "stdout": "", "error": stage, "stage": stage, "ms": ms}
    try:
        r = json.loads(bytes(out[:MAX_OUT * 2]).decode("utf-8", "replace"))
    except ValueError:
        return {"ok": False, "result": None, "stdout": "", "error": f"crash (exit {proc.returncode})", "stage": "crash", "ms": ms}
    return {"ok": bool(r.get("ok")), "result": r.get("result"), "stdout": (r.get("stdout") or "")[:MAX_OUT], "error": r.get("error"),
            "stage": None if r.get("ok") else "sandbox", "ms": ms}


__all__ = ["run_python", "static_check", "available", "ALLOWED_IMPORTS"]
