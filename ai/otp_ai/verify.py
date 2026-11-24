"""v3-1 검산 (`rubric.verify`): 계산이 들어간 글 문제(genre question)에서 LLM이 문제 글만 보고 검산 코드를 쓰고,
격리 실행기(sandbox.py)로 돌린 값을 답안 점검의 결정적 점검 `calc_verify`로 쓴다.

- 두 번 독립으로: 두 번째 코드는 첫 코드를 보지 않고 '다른 방법으로' (값 이름만 맞춤). 두 값이 허용 오차 안에서 같을 때만 ok.
  안 맞거나 실행이 실패하면 검산을 쓰지 않는다(틀린 기준값을 학생에게 들이대지 않음) → 지금처럼 모델 판단.
- 문제 글은 인용으로만 넣고(그 안의 지시를 따르지 않음), 코드에 긴 문자열 상수를 못 쓰게 정적 검사가 막는다.
- 값은 정답이라 학생에게 보여 주지 않는다: 레슨·힌트 유출 검사(`verify_leaks`), 점검 댓글에서 지움(checkers.hide_calc).
- 답안 점검 때 학생 답의 최종 값은 값 이름(설명)만 주고 뽑는다(`calc_extract`, 검산 값은 보여 주지 않음).
"""
from __future__ import annotations

import math
import re

from .config import settings
from .ingest.source import Source
from .llm import LLM, PRIORITY_GENERATE, PRIORITY_INTERACTIVE
from . import prompts as P
from . import sandbox
from .generate import call_json
from .genres import genre_of

REL_TOL = 1e-3      # 두 검산 코드 사이
DIGITS_CAP = 0.05  # 학생이 쓴 자릿수로 주는 허용의 상한 (상대)
STUDENT_TOL = 0.01  # 학생 값 (반올림해서 쓴 값 허용: 상대 1% 또는 학생이 쓴 자릿수)
_CUE = re.compile(r"구하(?:시오|라|고|여|면|세요)|구해|계산하|엔트로피|entropy|정보량|상호\s*정보|mutual information|발산|divergence|행렬식|determinant|값을|얼마|몇\s|확률|기댓값|넓이|부피|거리|속도|시간|전류|저항|에너지|열량|주기|근을|해를|고윳값|"
                  r"적분|미분|급수|극한|compute|calculate|find the|evaluate|solve|how (many|much|long|far)|probability", re.I)
_NUMERIC = re.compile(r"\d")


def wants_verify(src: Source, concept: dict, problem: str) -> bool:
    """검산을 붙일 개념: 글 문제(question)이고 문제 글에 계산 단서와 수가 있음. 실행기가 없으면 False."""
    from .llm import active_provider
    if not settings.verify_enabled or (active_provider() == "fake" and not settings.verify_with_fake):
        return False
    return (concept.get("role") == "task" and genre_of(concept).name == "question" and bool(_CUE.search(problem))
            and bool(_NUMERIC.search(problem)) and sandbox.available())


def _values(res: object) -> dict[str, list[float]] | None:
    """실행 결과 {이름: 수 | [수]} → {이름: 정렬된 수 목록}. 수가 아니면 None."""
    if not isinstance(res, dict) or not res:
        return None
    out = {}
    for k, v in list(res.items())[:8]:
        vs = v if isinstance(v, list) else [v]
        try:
            xs = sorted(float(x) for x in vs)
        except (TypeError, ValueError):
            return None
        if not xs or len(xs) > 10 or any(math.isnan(x) or math.isinf(x) for x in xs):
            return None
        out[str(k)[:40]] = xs
    return out


def _result_of(r: dict) -> object:
    """실행 결과의 값: 마지막 식 값, 없으면 표준 출력의 마지막 JSON 객체 줄 (모델이 print(json.dumps(...))로 끝내는 경우)."""
    if r.get("result") is not None:
        return r["result"]
    import json
    for line in reversed((r.get("stdout") or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except ValueError:
                return None
    return None


def _close(a: float, b: float, rel: float) -> bool:
    return abs(a - b) <= max(rel * max(abs(a), abs(b)), 1e-9)


def agree(a: dict[str, list[float]], b: dict[str, list[float]], rel: float = REL_TOL) -> bool:
    return set(a) == set(b) and all(len(a[k]) == len(b[k]) and all(_close(x, y, rel) for x, y in zip(a[k], b[k])) for k in a)


async def _code(llm: LLM, src: Source, concept: dict, problem: str, labels: dict | None, *, job_id: str, alt: bool,
                fix: str | None = None) -> dict:
    res = await call_json(llm, P.VERIFY_SYSTEM, P.verify_user(problem, labels, alt, fix), purpose="verify_code" if not fix else "verify_code:fix",
                          schema_hint='{"none": bool, "labels": {"이름": "뜻(단위)"}, "code": str}',
                          max_tokens=settings.max_tokens_grade, temperature=0.0 if not alt else 0.4, reasoning=settings.reasoning_grade,
                          priority=PRIORITY_GENERATE, job_id=job_id, concept_id=concept["id"],
                          fake_meta={"problem": problem, "labels": labels, "alt": alt})
    obj = res.obj if isinstance(res.obj, dict) else {}
    if isinstance(obj.get("code"), str):
        obj["code"] = _fix_code(obj["code"])
    return obj


def _fix_code(code: str) -> str:
    if "\n" not in code and "\\n" in code:   # 줄바꿈을 두 번 이스케이프한 코드
        return code.replace("\\n", "\n").replace('\\"', '"')
    # 주석 줄 안에 이스케이프된 줄바꿈 → 뒤 코드가 주석에 묻힘
    code = "\n".join(ln.replace("\\n", "\n") if ln.lstrip().startswith("#") else ln for ln in code.split("\n"))
    return _split_escaped_lines(code)


def _outside_quotes(line: str, i: int) -> bool:
    return line[:i].count('"') % 2 == 0 and line[:i].count("'") % 2 == 0


def _split_escaped_lines(code: str) -> str:
    """문 사이에 글자 그대로 남은 '\\n' (예: s = 0\\ne = 1, V31_calc_real4 r10·r14) → 진짜 줄바꿈.
    문법 오류가 난 줄에서 따옴표 밖의 것만 바꾸고, 바꾼 뒤 문법이 맞을 때만 씀."""
    cur = code
    for _ in range(20):
        try:
            compile(cur, "<verify>", "exec")
            return cur
        except SyntaxError as e:
            lines = cur.split("\n")
            n = (e.lineno or 0) - 1
            if not (0 <= n < len(lines)) or "\\n" not in lines[n]:
                return code
            ln = lines[n]
            idx = [m.start() for m in re.finditer(r"\\n", ln) if _outside_quotes(ln, m.start())]
            if not idx:
                return code
            for i in reversed(idx):
                ln = ln[:i] + "\n" + ln[i + 2:]
            lines[n] = ln
            cur = "\n".join(lines)
    return code


VERIFY_FIXES = 1   # 실행 실패·NaN이면 오류를 보여 주고 한 번 다시 (V31_calc_real: 둘째 코드의 넘침·0·log 0로 5/8 불일치)


async def _run_fix(llm: LLM, src: Source, concept: dict, problem: str, labels: dict | None, obj: dict, runs: list[dict], *,
                   job_id: str, alt: bool) -> tuple[dict, dict, dict | None]:
    """코드를 실행하고, 실패하거나 결과가 수가 아니면(NaN·inf 포함) 오류를 보여 주고 VERIFY_FIXES번 고쳐 다시 실행."""
    for k in range(1 + VERIFY_FIXES):
        r = await sandbox.run_python(str(obj.get("code") or ""))
        v = _values(_result_of(r)) if r["ok"] else None
        runs.append({"ok": v is not None, "stage": r["stage"], "error": (r.get("error") or "")[-200:], "ms": r["ms"], **({"fix": k} if k else {})})
        if v is not None or k == VERIFY_FIXES or r["stage"] == "unavailable" or (r["stage"] == "static" and not (r.get("error") or "").startswith("syntax")):
            # 정적 검사 거부(금지 import)·실행기 없음은 다시 안 함. 문법 오류는 고쳐 볼 수 있음 (V31_calc_real4 r10·r14)
            return obj, r, v
        why = (r.get("error") or "")[-600:] if not r["ok"] else f"출력: {str(r.get('stdout') or r.get('result'))[:300]} — 수(유한한 float)가 아님(NaN·inf·글)"
        new = await _code(llm, src, concept, problem, labels, job_id=job_id, alt=alt, fix=why)
        if not new.get("code"):
            return obj, r, v
        obj = new
    return obj, r, v


async def make_verify(llm: LLM, src: Source, concept: dict, problem: str, *, job_id: str) -> dict | None:
    """→ {ok, values: [{label, value}], labels, code, runs} 또는 None(검산하지 않는 문제).
    ok가 False면 기록만 남기고 점검에는 쓰지 않는다."""
    if not wants_verify(src, concept, problem):
        return None
    first = await _code(llm, src, concept, problem, None, job_id=job_id, alt=False)
    if first.get("none") or not first.get("code"):
        return None
    labels = {str(k)[:40]: str(v)[:80] for k, v in (first.get("labels") or {}).items()}
    runs: list[dict] = []
    first, r1, v1 = await _run_fix(llm, src, concept, problem, None, first, runs, job_id=job_id, alt=False)
    out = {"ok": False, "values": [], "labels": labels, "code": str(first["code"])[:4000], "code2": None, "runs": runs}
    if v1 is None:
        return out
    labels = {k: labels.get(k, k) for k in v1}
    second = await _code(llm, src, concept, problem, labels, job_id=job_id, alt=True)
    second, r2, v2 = await _run_fix(llm, src, concept, problem, labels, second, runs, job_id=job_id, alt=True)
    out.update(code2=str(second.get("code") or "")[:4000], labels=labels)
    if v2 is not None and agree(v1, v2):
        out.update(ok=True, values=[{"label": k, "value": x} for k, xs in v1.items() for x in xs])
    return out


def as_calc(verify: dict | None) -> list[dict]:
    """rubric.verify → rubric.calc 모양 (hide_calc·유출 검사에 그대로 씀)."""
    if not verify or not verify.get("ok"):
        return []
    return [{"op": "verify", "values": [{"label": v["label"], "value": v["value"]} for v in verify["values"]]}]


def verify_leaks(texts: list[str], verify: dict | None, problem: str) -> tuple[str, str] | None:
    """레슨·힌트 글에 검산 값이 있나 → (값 이름, 글의 수). 문제에 있는 수, 0·1, 10 미만 정수는 뺀다(흔한 수)."""
    from .validate import close, numbers_in
    if not verify or not verify.get("ok"):
        return None
    seen = {round(x, 6) for x in numbers_in(problem)}
    vals = [(v["label"], float(v["value"])) for v in verify["values"] if not (float(v["value"]).is_integer() and abs(v["value"]) < 10)]
    for t in texts:
        for x in numbers_in(t):
            if round(x, 6) in seen:
                continue
            for lab, v in vals:
                if close(x, v, 0.005):
                    return lab, f"{x:g}"
    return None


_NUMTXT = r"[-−]?\d[\d,]*(?:\.\d+)?(?:\s*[×x*]\s*10\^?\{?[-−]?\d+\}?|[eE][-−]?\d+)?"
_UNIT_TAIL = re.compile(r"\s+[A-Za-z가-힣°Ωµ²³/·]+$")


def _num(t: str) -> float:
    t = t.replace("−", "-").replace(",", "")
    t = re.sub(r"\s*[×x*]\s*10\^?\{?(-?\d+)\}?", r"e\1", t)
    return float(t)


def _student_values(raw: str) -> list[tuple[float, str]]:
    """학생이 쓴 최종 값 문자열 → 후보 [(값, 반올림 허용)]. '6/36 = 1/6 ≈ 0.167'처럼 이어 쓰면 오른쪽(마지막) 조각부터 본다.
    조각이 수 하나·분수 a/b·kπ·백분율일 때만 값으로 친다. 식(e^{-2}, √3 …)뿐이면 [] → '못 찾음'(틀렸다고 하지 않음)."""
    for seg in reversed(re.split(r"[=≈≒]", raw or "")):
        seg = _UNIT_TAIL.sub("", seg.strip()).strip().rstrip(".")
        if not seg:
            continue
        m = re.fullmatch(rf"({_NUMTXT})\s*/\s*({_NUMTXT})", seg)
        if m:
            try:
                b = _num(m.group(2))
                if b:
                    return [(_num(m.group(1)) / b, 0.0)]          # 분수는 정확한 값
            except ValueError:
                pass
            continue
        m = re.fullmatch(rf"({_NUMTXT})?\s*[·*]?\s*π\s*/\s*({_NUMTXT})", seg)   # π/4, 3π/4
        if m:
            try:
                b = _num(m.group(2))
                if b:
                    return [((_num(m.group(1)) if m.group(1) else 1.0) * math.pi / b, 0.0)]
            except ValueError:
                pass
            continue
        m = re.fullmatch(rf"({_NUMTXT})?\s*[·*]?\s*π", seg)
        if m:
            k = _num(m.group(1)) if m.group(1) else 1.0
            return [(k * math.pi, 0.0)]
        m = re.fullmatch(rf"({_NUMTXT})\s*%", seg)
        if m:
            x = _num(m.group(1))
            return [(x / 100, _digits_tol(m.group(1)) / 100), (x, _digits_tol(m.group(1)))]
        if re.fullmatch(_NUMTXT, seg):
            try:
                return [(_num(seg), _digits_tol(seg))]
            except ValueError:
                continue
    return []


def _dedupe(cands: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """같은 수를 다른 표기로 쓴 후보 묶기: 두 후보의 값이 (둘 중 큰) 반올림 허용 안이면 같은 값. 더 정확한 쪽(허용이 작은 쪽)을 남김."""
    out: list[list[tuple[float, float]]] = []
    for c in sorted(cands, key=lambda c: min(t for _, t in c)):
        if not any(any(abs(a - b) <= max(ta, tb, 1e-9) for a, ta in c for b, tb in o) for o in out):
            out.append(c)
    return out


def _digits_tol(txt: str) -> float:
    """학생이 쓴 자릿수만큼의 반올림 허용 (0.167 → 0.0005, 정수 → 0.5, 1.2 × 10^-5 → 0.05e-5)."""
    t = (txt or "").replace("−", "-")
    e = re.search(r"(?:[×x*]\s*10\^?\{?|[eE])(-?\d+)\}?\s*$", t)
    scale = 10.0 ** int(e.group(1)) if e else 1.0
    m = re.search(r"\.(\d+)", t[:e.start()] if e else t)
    return (0.5 * 10 ** (-len(m.group(1))) if m else 0.5) * scale


def _near(s: float, tol: float, x: float) -> bool:
    """학생 값 s(쓴 자릿수 허용 tol)가 검산 값 x와 맞나. 상대 1% 또는 쓴 자릿수 — 자릿수 허용은 상대 5%까지
    (1/6을 '0.2'로 쓴 것은 반올림이 아니라 틀린 값)."""
    if tol == 0.5 and abs(x) >= 1 and abs(x - round(x)) <= 1e-9 * max(1.0, abs(x)):
        # 검산 값이 정수이고 학생도 정수로 썼으면 정확히 같아야 함 (분자·분모·개수: 416909 대신 417409는 0.12% 차이지만 틀린 값)
        return abs(s - x) < 0.5
    return abs(s - x) <= max(STUDENT_TOL * abs(x), min(tol, DIGITS_CAP * abs(x)), 1e-9)


async def calc_verify(llm: LLM, src: Source, concept: dict, verify: dict | None, text: str, *, job_id: str) -> list[dict]:
    """답안 점검의 결정적 점검 calc_verify. 학생 답에서 값 이름별 최종 값을 뽑아 검산 값과 비교 (검산 값은 글에 쓰지 않음)."""
    if not verify or not verify.get("ok") or not text.strip():
        return []
    want: dict[str, list[float]] = {}
    for v in verify["values"]:
        want.setdefault(v["label"], []).append(float(v["value"]))
    res = await call_json(llm, P.CALC_EXTRACT_SYSTEM, P.calc_extract_user(verify.get("labels") or {k: k for k in want}, text),
                          purpose="calc_extract", schema_hint='{"values": {"이름": [str]}}', max_tokens=800, temperature=0.0,
                          reasoning="low", priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept["id"],
                          fake_meta={"labels": list(want), "text": text})
    got = (res.obj or {}).get("values") if isinstance(res.obj, dict) else None
    if not isinstance(got, dict):
        return []
    missing, wrong, ok = [], [], 0
    near = _near
    for lab, xs in want.items():
        raw = got.get(lab)
        raw = raw if isinstance(raw, list) else ([raw] if raw not in (None, "") else [])
        cands = [c for c in (_student_values(str(r)) for r in raw) if c]
        if not cands or len(cands) < len(raw):     # 읽지 못한 값이 있으면 판단하지 않음
            missing.append(lab)
            continue
        cands = _dedupe(cands)   # '1/6', '0.167'처럼 같은 값을 두 표기로 쓴 것은 하나로
        if len(cands) != len(xs):
            wrong.append(lab)
            continue
        # 값마다 후보(백분율이면 둘) 중 하나가 검산 값 하나와 맞으면 됨. 순서는 검산 값 기준으로 짝지음
        left = sorted(xs)
        for cs in sorted(cands, key=lambda c: c[0][0]):
            hit = next((i for i, x in enumerate(left) if any(near(s, t, x) for s, t in cs)), None)
            if hit is None:
                break
            left.pop(hit)
        if not left:
            ok += 1
        else:
            wrong.append(lab)
    desc = verify.get("labels") or {}
    name = lambda k: desc.get(k, k)   # noqa: E731
    if wrong:
        return [{"id": "calc_verify", "ok": False, "text": f"검산 결과와 다른 값이 있어요: {', '.join(name(k) for k in wrong[:3])}. 계산을 다시 확인해 보세요."}]
    if ok and not missing:
        return [{"id": "calc_verify", "ok": True, "text": f"최종 값 {ok}개가 검산 결과와 맞아요."}]
    return [{"id": "calc_verify", "ok": None, "text": "답안에서 최종 값을 찾지 못했어요" + (f" ({', '.join(name(k) for k in missing[:3])})" if missing else "") + "."}]


__all__ = ["make_verify", "calc_verify", "verify_leaks", "as_calc", "wants_verify", "agree"]
