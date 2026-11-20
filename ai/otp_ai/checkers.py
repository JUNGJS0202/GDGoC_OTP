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
    return len([s for s in re.split(r"(?<=[.!?])\s+|(?<=[。！？])\s*|(?<=다\.)\s*|\n+", t) if s.strip()])   # 일본어·중국어는 。 뒤 공백 없음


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


# ------------------------------------------------------------------ A단계: 증명 모양 (proof_shape)
_IND = re.compile(r"귀납|induction|inductive", re.I)
_BASE = re.compile(r"기저|base case|\bbasis\b|초기(화|:|조건| 조건|에)|첫 (회차|반복) 전|처음에는|처음엔|initiali[sz]ation|(?<![A-Za-z])[nkm]\s*=\s*\d+(?!\d)\s*(일 ?때|인 경우|이면|에서|:|,|\)|$)|"
                   r"\b(when|for|if)\s+[nkm]\s*=\s*\d|(?<![A-Za-z])P\s*\(\s*\d+\s*\)", re.I | re.M)   # \b는 한글을 글자로 봐서 안 씀
_HYP = re.compile(r"귀납 ?가정|inductive hypothesis|induction hypothesis|\bI\.?H\.?\b|가정하(자|면|고|여)|가정한다|가정할|"
                  r"(다|라)고 하자|이라 하자|고 두자|"
                  r"\bassume|\bsuppose", re.I)
_STEP = re.compile(r"(?<![A-Za-z])[knm]\s*\+\s*1(?!\d)|(?<![A-Za-z])[knm]\s*[-−]\s*1(?!\d)|귀납 ?단계|inductive step|induction step", re.I)
_CONTRA = re.compile(r"귀류|contradiction", re.I)
_CONTRA_END = re.compile(r"모순|contradiction|불가능하|⊥|absurd", re.I)
_ASSUME = re.compile(r"가정하(자|면|고|여)|가정한다|가정할|\bassume|\bsuppose", re.I)
_CONTRAPOS = re.compile(r"대우|contrapositive", re.I)
_CONCLUDE = re.compile(r"따라서|그러므로|그러면|결론|증명 ?(끝|완료|되었|됐)|성립한다|성립함|∎|□|Q\.?E\.?D|therefore|hence|thus", re.I)


def proof_shape(src, concept: dict, text: str) -> list[dict]:
    """증명 답안의 틀: 문제가 요구한(또는 학생이 쓴) 증명법의 필수 부분이 있는지. 내용이 맞는지는 LLM이 본다.
    귀납 = 기저·가정·단계, 귀류 = 부정 가정·모순, 대우 = '대우' 언급(없으면 확인 필요). 모두 글자 규칙이라 놓칠 수 있어
    '없음'은 확실할 때만(귀납·귀류를 쓰거나 요구받았을 때) ok=False로 한다."""
    if not text.strip():
        return []
    prob = _problem_text(src, concept)
    out: list[dict] = []
    need_ind, need_con, need_cp = bool(_IND.search(prob)), bool(_CONTRA.search(prob)), bool(_CONTRAPOS.search(prob))
    uses_ind = bool(_IND.search(text)) or (bool(_STEP.search(text)) and bool(_HYP.search(text)))
    if need_ind and not uses_ind:
        out.append({"id": "proof_method", "ok": False, "text": "문제가 수학적 귀납법을 요구하는데 귀납 구조(기저·가정·단계)가 보이지 않아요."})
    elif need_ind or uses_ind:
        for pid, pat, name in (("proof_base", _BASE, "기저 사례"), ("proof_hyp", _HYP, "귀납 가정"), ("proof_step", _STEP, "귀납 단계(k → k+1)")):
            ok = bool(pat.search(text))
            out.append({"id": pid, "ok": ok, "text": f"귀납법의 {name}: {'있어요' if ok else '보이지 않아요'}."})
    if need_con or _CONTRA.search(text):
        a, c = bool(_ASSUME.search(text)), bool(_CONTRA_END.search(text))
        out.append({"id": "proof_contra", "ok": a and c,
                    "text": "귀류법: " + ("부정 가정과 모순이 모두 보여요." if a and c else
                                        "결론을 부정하는 가정이 보이지 않아요." if not a else "모순을 이끌어 낸 문장이 보이지 않아요.")})
    if need_cp and not _CONTRAPOS.search(text):
        out.append({"id": "proof_contrapos", "ok": None, "text": "문제가 대우를 쓰라고 했는데 '대우'라는 말이 없어요. 대우 명제를 증명했는지 확인하세요."})
    if not _CONCLUDE.search(text[-200:]):
        out.append({"id": "proof_conclusion", "ok": None, "text": "마지막에 결론(보일 명제가 성립함)을 밝힌 문장이 보이지 않아요."})
    return out


def proof_steps(text: str) -> list[str]:
    """증명 답안을 단계로: 줄 단위, 줄이 2개 이하면 문장 단위. 채점 LLM에 [n] 번호를 붙여 보여 준다."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    if len(lines) <= 2:
        lines = [x.strip() for x in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*", " ".join(lines)) if x.strip()]
    return lines[:40]


# ------------------------------------------------------------------ A단계: 목표 언어 (target_lang)
def target_lang_check(src, concept: dict, text: str) -> list[dict]:
    """외국어 답안이 목표 언어로 쓰였는지: 글자 범위 비율 (+ 라틴 문자 언어끼리는 짧은 단어 목록)."""
    from .genres import _HANGUL, _KANA, _LATIN, LANG_NAME, STOPWORDS, target_lang
    if not text.strip():
        return []
    tl = target_lang(_problem_text(src, concept))
    t = re.sub(r"`[^`]*`|\$[^$]*\$|\(\d+\)|\d+[.)]", " ", text)
    n_ko, n_kana = len(_HANGUL.findall(t)), len(_KANA.findall(t))
    n_han = sum(1 for ch in t if 0x4E00 <= ord(ch) <= 0x9FFF)
    n_lat = len(_LATIN.findall(t))
    total = max(1, n_ko + n_kana + n_han + n_lat)
    mine = {"ko": n_ko, "ja": n_kana + n_han, "zh": n_han}.get(tl, n_lat)
    ratio = mine / total
    ok = ratio >= 0.6 and (tl != "ja" or n_kana > 0)
    note = ""
    if ok and tl in STOPWORDS:   # 라틴 문자: 다른 라틴 언어로 쓴 것 (스페인어 과제를 영어로)
        words = re.findall(r"[a-zà-ÿñ]+", t.lower())
        if len(words) >= 15:
            score = {k: sum(w in v for w in words) for k, v in STOPWORDS.items()}
            other = max(score, key=score.get)
            if other != tl and score[other] > 2 * max(1, score[tl]):
                ok, note = False, f" ({LANG_NAME.get(other, other)}로 쓴 것 같아요)"
    name = LANG_NAME.get(tl, tl)
    return [{"id": "target_lang", "ok": ok, "text": f"목표 언어({name})로 썼는지: {name} 글자 {ratio:.0%}{note}."}]


CHECKERS: dict[str, Callable[..., list[dict]]] = {
    "basic": basic,
    "proof_shape": proof_shape,
    "target_lang": target_lang_check,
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
