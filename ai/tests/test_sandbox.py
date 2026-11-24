"""v3-1 격리 실행: 정적 검사(LLM·Deno 없이) + 실행기가 있으면 실제 실행 몇 개."""
import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import sandbox as SB  # noqa: E402


@pytest.mark.parametrize("code,ok", [
    ("import sympy as sp\nimport json\njson.dumps({'x': 1})", True),
    ("from fractions import Fraction\nFraction(1, 3)", True),
    ("import os", False), ("import js", False), ("from pyodide.ffi import to_js", False), ("import importlib", False),
    ("__import__('os')", False), ("eval('1')", False), ("open('/etc/passwd')", False), ("getattr(int, 'x')", False),
    ("().__class__.__base__.__subclasses__()", False), ("x = '" + "a" * 300 + "'", False), ("from . import x", False),
    ("def f(:\n pass", False),
])
def test_static_check(code, ok):
    assert SB.static_check(code)[0] is ok


def test_static_check_packages():
    assert SB.static_check("import scipy.integrate\nimport sympy")[2] == ["mpmath", "numpy", "scipy", "sympy"]


@pytest.mark.skipif(not SB.available(), reason="sandbox runner not installed")
def test_sandbox_runs_and_limits():
    async def go():
        a = await SB.run_python("import json\njson.dumps({'v': 6 * 7})")
        b = await SB.run_python("while True:\n    pass", timeout=1.0)
        c = await SB.run_python("import os\nos.system('id')")
        d = await SB.run_python("print(json.dumps({'v': math.floor(2.5)}))")   # json·math는 미리 있음
        return a, b, c, d
    a, b, c, d = asyncio.run(go())
    assert a["ok"] and a["result"] == {"v": 42}
    assert d["ok"] and d["stdout"].strip() == '{"v": 2}'
    assert not b["ok"] and b["stage"] == "timeout"
    assert not c["ok"] and c["stage"] == "static"


def test_verify_rules():
    """검산 값 비교 · 유출 검사 (실행기·LLM 없이)."""
    from otp_ai import verify as V
    assert V.agree({"x": [1.0, 3.0]}, {"x": [1.0000001, 3.0]}) and not V.agree({"x": [1.0]}, {"x": [1.1]}) and not V.agree({"x": [1.0]}, {"y": [1.0]})
    assert V._values({"roots": [3, 2], "p": 0.5}) == {"roots": [2.0, 3.0], "p": [0.5]} and V._values({"s": "abc"}) is None
    ver = {"ok": True, "values": [{"label": "range_m", "value": 30.3046}, {"label": "n", "value": 2}], "labels": {}}
    assert V.verify_leaks(["수평 거리는 약 30.3 m예요."], ver, "높이 20 m, 15 m/s") == ("range_m", "30.3")
    assert V.verify_leaks(["낙하 시간을 먼저 구해요. 높이는 20 m예요."], ver, "높이 20 m, 15 m/s") is None
    assert V.as_calc(ver)[0]["values"][0]["label"] == "range_m" and V.as_calc({"ok": False}) == []
    assert V._result_of({"result": None, "stdout": 'x\n{"d": 30.3}\n'}) == {"d": 30.3} and V._result_of({"result": {"a": 1}, "stdout": ""}) == {"a": 1}


@pytest.mark.parametrize("raw,want", [
    ("6/36 = 1/6 ≈ 0.167", [(0.167, 0.0005)]), ("16/3", [(16 / 3, 0.0)]), ("50.3 cm³", [(50.3, 0.05)]), ("4", [(4.0, 0.5)]),
    ("1.2 × 10^-5", [(1.2e-5, 0.05e-5)]), ("e^{−2}", []), ("√3", []), ("2,000", [(2000.0, 0.5)]),
])
def test_student_values(raw, want):
    """학생 최종 값 읽기: 마지막 조각, 분수는 정확한 값, 식뿐이면 못 읽음(틀렸다고 하지 않음)."""
    from otp_ai import verify as V
    got = V._student_values(raw)
    assert len(got) == len(want) and all(abs(g[0] - w[0]) < 1e-9 and abs(g[1] - w[1]) < 1e-12 for g, w in zip(got, want))
    assert abs(V._student_values("16π")[0][0] - 16 * 3.141592653589793) < 1e-9
    assert [round(x, 4) for x, _ in V._student_values("16.7%")] == [0.167, 16.7]
    # 같은 값 두 표기 → 하나, 다른 두 근 → 둘
    assert len(V._dedupe([V._student_values("1/6"), V._student_values("0.167")])) == 1
    assert len(V._dedupe([V._student_values("2"), V._student_values("3")])) == 2


@pytest.mark.skipif(not SB.available(), reason="sandbox runner not installed")
def test_make_verify_and_calc_verify_with_fake(monkeypatch):
    """가짜 LLM으로 검산 흐름 전체: 두 코드 실행 → ok → 학생 값 비교."""
    from otp_ai import verify as V
    from otp_ai.config import settings
    from otp_ai.llm import LLM, use_provider
    monkeypatch.setattr(settings, "verify_with_fake", True)
    c = {"id": "c1", "name": "q", "role": "task", "kind": "question", "genre": "question", "ranges": [[1, 1]]}

    async def go():
        with use_provider("fake"):
            from types import SimpleNamespace
            src = SimpleNamespace(lines=["질량 2 kg, 힘 4 N일 때 값을 구하시오."], n_lines=1, lang=None, documents=[])
            ver = await V.make_verify(LLM(None), src, c, src.lines[0], job_id="t")
            good = await V.calc_verify(LLM(None), src, c, ver, "따라서 답은 8", job_id="t")
            bad = await V.calc_verify(LLM(None), src, c, ver, "따라서 답은 9.5", job_id="t")
            return ver, good, bad
    ver, good, bad = asyncio.run(go())
    assert ver["ok"] and ver["values"] == [{"label": "answer", "value": 8.0}] and len(ver["runs"]) == 2
    assert good[0]["ok"] is True and bad[0]["ok"] is False and "9.5" not in bad[0]["text"] and "8" not in bad[0]["text"]


def test_calc_cues_cover_info_theory_and_linear_algebra():
    """V31_calc_real3: '구하고,'·엔트로피·행렬식 문제에 검산이 안 붙었음."""
    from otp_ai import verify as V
    for t in ("직교 변수변환을 구하고, Q를 쓰시오", "H(X|Y)를 비트 단위로 구해 보라", "엔트로피 H(X)", "KL divergence D(P||Q)", "행렬식이 양수"):
        assert V._CUE.search(t), t
    assert not V._CUE.search("다음 정리를 증명하시오")


def test_near_digits_cap_and_comment_newline():
    from otp_ai import verify as V
    assert V._near(0.17, 0.005, 1 / 6) and V._near(12, 0.5, 12.4) and V._near(1.11, 0.005, 1.105)
    assert not V._near(0.2, 0.05, 1 / 6)          # 한 자리로 쓴 1/6 → 틀림 (자릿수 허용 상한 5%)
    assert not V._near(2, 0.5, 2.4)                # 정수로 쓴 2.4 → 틀림
    # 검산 값이 정수(분자·분모·개수)이고 학생도 정수로 썼으면 정확히 같아야 함 (V31_calc_real2 r11: 0.12% 차이를 맞다고 했음)
    assert not V._near(417409, 0.5, 416909) and V._near(416909, 0.5, 416909.0)
    assert V._near(1003, 0.5, 1000.4)              # 정수가 아닌 검산 값은 그대로 상대 1%
    assert abs(V._student_values("π/4")[0][0] - 3.141592653589793 / 4) < 1e-12 and V._student_values("3π/4")[0][1] == 0.0
    assert V._fix_code("x = 1\\nprint(x)") == "x = 1\nprint(x)"
    assert V._fix_code("a = 1\n# KCL\\neq = a\ns = 'k\\n'") == "a = 1\n# KCL\neq = a\ns = 'k\\n'"   # 문자열 안 \\n은 그대로
    # 문 사이에 글자 그대로 남은 \\n (V31_calc_real4 r10·r14): 문법 오류 난 줄의 따옴표 밖 것만 바꿈
    assert V._fix_code("s = 0\\ne = 2\nprint(json.dumps({'s': s + e}))") == "s = 0\ne = 2\nprint(json.dumps({'s': s + e}))"
    assert V._fix_code("x = 1\\ny = 'a\\nb'\nprint(x)") == "x = 1\ny = 'a\\nb'\nprint(x)"
    assert V._fix_code("print('a\\nb')\nx = 1") == "print('a\\nb')\nx = 1"


def test_verify_retries_syntax_error_but_not_forbidden_import(monkeypatch):
    """정적 검사의 문법 오류는 한 번 고쳐 봄 (V31_calc_real4 r10·r14). 금지 import 거부는 그대로 끝."""
    import asyncio
    from types import SimpleNamespace
    from otp_ai import verify as V
    calls, runs = [], iter([{"ok": True, "result": {"h": 2.0}, "stdout": "", "error": "", "stage": None, "ms": 1},
                            {"ok": False, "result": None, "stdout": "", "error": "syntax: invalid syntax (line 3)", "stage": "static", "ms": 0},
                            {"ok": True, "result": {"h": 2.0}, "stdout": "", "error": "", "stage": None, "ms": 1}])

    async def fake_code(llm, src, concept, problem, labels, *, job_id, alt, fix=None):
        calls.append((alt, fix))
        return {"code": "x", "labels": {"h": "엔트로피"}}

    async def fake_run(code):
        return next(runs)
    monkeypatch.setattr(V, "_code", fake_code)
    monkeypatch.setattr(V.sandbox, "run_python", fake_run)
    monkeypatch.setattr(V, "wants_verify", lambda *a: True)
    out = asyncio.run(V.make_verify(None, SimpleNamespace(), {"id": "c1"}, "H(X)?", job_id="t"))
    assert out["ok"] and len(calls) == 3 and "syntax" in calls[2][1]

    calls.clear()
    runs = iter([{"ok": True, "result": {"h": 2.0}, "stdout": "", "error": "", "stage": None, "ms": 1},
                 {"ok": False, "result": None, "stdout": "", "error": "import: os", "stage": "static", "ms": 0}])
    out = asyncio.run(V.make_verify(None, SimpleNamespace(), {"id": "c1"}, "H(X)?", job_id="t"))
    assert not out["ok"] and len(calls) == 2
