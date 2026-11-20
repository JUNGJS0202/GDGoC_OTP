"""v2-0-4: 제출물의 결정적 점검 (LLM 없이). 유형 프로파일의 checker 이름 → 함수.

각 함수는 (src, concept, text) → [{"id", "ok": True|False|None, "text"}]. ok=None은 "확인할 수 없음".
check_submission(grade.py)이 이 결과를 LLM 항목 판정에 넘기고(LLM은 결정적 결과를 뒤집지 않음) 화면에 그대로 보여 준다.
모든 글 유형에 공통으로 basic(분량 요구)을 먼저 돌린다. 유형별 점검(ddl, data_numbers, proof_shape, target_lang, outline)은
A~D 단계에서 이 표에 더한다.
"""
from __future__ import annotations

import re
from typing import Callable

# 문제 글의 분량 요구: "400자 내외", "150-word", "5문장 이내", "1000자 이상", "300 words"
_LEN_REQ = re.compile(r"(\d[\d,]*)\s*(글자|자(?=\s*(?:내외|정도|안팎|이내|이하|이상|미만|초과)|[),.~]|로|\s*$)|단어|words?\b|문장)\s*(내외|정도|안팎|이내|이하|이상|미만|초과)?"
                      r"|(\d[\d,]*)\s*-\s*words?|(?:at least|minimum of)\s+(\d[\d,]*)\s+words?", re.I)


def _problem_text(src, concept: dict) -> str:
    return "\n".join(ln for s, e in concept.get("ranges") or [] for ln in src.lines[s - 1:e])


def length_requirements(problem: str) -> list[tuple[int, str, str]]:
    """문제 글의 분량 요구 전부 → [(수, 단위 chars|words|sentences, 비교 about|max|min)]. 예: "5문장 이내로 요약 … 400자 내외"."""
    out = []
    for m in _LEN_REQ.finditer(problem or ""):
        if m.group(4):
            r = (int(m.group(4).replace(",", "")), "words", "about")
        elif m.group(5):
            r = (int(m.group(5).replace(",", "")), "words", "min")
        else:
            n, unit, cmp_ = int(m.group(1).replace(",", "")), m.group(2).lower(), m.group(3) or "내외"
            unit = "chars" if unit in ("자", "글자") else "sentences" if unit == "문장" else "words"
            cmp_ = "max" if cmp_ in ("이내", "이하", "미만") else "min" if cmp_ in ("이상", "초과") else "about"
            r = (n, unit, cmp_)
        if r not in out:
            out.append(r)
    return out


def length_requirement(problem: str) -> tuple[int, str, str] | None:
    reqs = length_requirements(problem)
    return reqs[0] if reqs else None


def measure(text: str, unit: str) -> int:
    t = text.strip()
    if unit == "chars":   # 한국어 글자 수 관례: 공백 포함
        return len(re.sub(r"\s+", " ", t))
    if unit == "words":
        return len(re.findall(r"[A-Za-zÀ-ÿ'’-]+|[가-힣]+|\d+", t))
    return len([s for s in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*|\n+", t) if s.strip()])


_UNIT_KO = {"chars": "자", "words": "단어", "sentences": "문장"}


def basic(src, concept: dict, text: str) -> list[dict]:
    out = [{"id": "nonempty", "ok": bool(text.strip()), "text": "제출한 글이 비어 있지 않아요." if text.strip() else "제출한 글이 비어 있어요."}]
    for n, unit, cmp_ in length_requirements(_problem_text(src, concept)) if text.strip() else []:
        got = measure(text, unit)
        u = _UNIT_KO[unit]
        if cmp_ == "max":
            ok, want = got <= n, f"{n:,}{u} 이내"
        elif cmp_ == "min":
            ok, want = got >= n, f"{n:,}{u} 이상"
        else:
            ok, want = 0.8 * n <= got <= 1.2 * n, f"{n:,}{u} 내외(±20%)"
        out.append({"id": f"length_{unit}", "ok": ok, "text": f"분량: 문제 요구 {want}, 제출 {got:,}{u}."})
    return out


CHECKERS: dict[str, Callable[..., list[dict]]] = {
    "basic": basic,
}


def run_checks(name: str | None, src, concept: dict, text: str) -> list[dict]:
    """basic + 유형 점검. 점검 함수가 실패해도 제출물 점검 전체는 계속한다."""
    out: list[dict] = []
    for n in ["basic"] + ([name] if name and name in CHECKERS and name != "basic" else []):
        try:
            out += CHECKERS[n](src, concept, text)
        except Exception as e:   # noqa: BLE001 — 점검 하나의 오류가 학생 화면을 막지 않게
            out.append({"id": f"{n}_error", "ok": None, "text": f"{n} 점검을 하지 못했어요 ({type(e).__name__})."})
    return out
