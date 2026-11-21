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
_BASE = re.compile(r"기저|base case|\bbasis\b|초기(화|:|조건| 조건|에)|첫 (회차|반복) 전|처음에는|처음엔|initiali[sz]ation|(?<![A-Za-z])[nkm]\s*=\s*\d+(?!\d)\s*(일 ?때|인 경우|이면|에서|은|는|:|,|\)|$)|"
                   r"[a-zA-Z]\s*[₀₁₂_]?\{?[01]\}?\s*=\s*\d+\s*(이다|=|로 둔다|로 놓는다)|"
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


# ------------------------------------------------------------------ B단계: 학생 수치 ↔ 계산 표 (data_numbers)
_ALPHA = {0.05, 0.01, 0.001, 0.1, 0.5}                    # 유의수준·관례 상수 (p값과 비교하지 않음)
_SIGNLESS = ("평균 차", "t (Welch)", "t (등분산)", "t")    # 그룹 순서에 따라 부호가 바뀌는 값
_NEG_WORDS = re.compile(r"줄어|감소|낮아|낮다|작아|떨어|decreas|lower|drop|fall", re.I)
# 값 이름 → 학생 글에서 그 값 앞에 오는 말. '틀린 값'은 이 말이 수 바로 앞(30자)에 있을 때만 판정 (설정값·우연히 가까운 수 오탐 방지)
_LABEL_CTX: list[tuple[str, str]] = [
    (r"^계수 ", r"계수|기울기|slope|coef|β|\bb\s*="), (r"R²$", r"R²|R\^2|R2|결정\s*계수"), (r"^p\b|^p ", r"\bp\s*[=<>]|p\s*값|p-value|유의\s*확률"),
    (r"^t\b", r"\bt\s*[=값]|t\s*통계량"), (r"^F$", r"\bF\s*="), (r"^평균 차$", r"차이|평균\s*차"), (r"표준오차", r"표준\s*오차|\bSE\b|±"),
    (r"표준편차|\bsd$", r"표준\s*편차|\bSD\b|\bsd\b"), (r"상대 오차", r"상대\s*오차|relative error"), (r"절대 오차", r"절대\s*오차"),
    (r"^pearson|^spearman", r"상관|\br\s*=|ρ|rho"), (r"카이제곱", r"χ²|카이\s*제곱|chi"), (r"median$", r"중앙값|median"),
    (r"q1$", r"1\s*사분위|Q1"), (r"q3$", r"3\s*사분위|Q3"), (r"min$", r"최솟값|최소|min"), (r"max$", r"최댓값|최대|max"),
    (r"평균|mean$", r"평균|mean"),
]


def _ctx_ok(label: str, before: str) -> bool:
    for lp, cp in _LABEL_CTX:
        if re.search(lp, label):
            return bool(re.search(cp, before, re.I))
    return False


def data_numbers(text: str, calc: list[dict] | None, given: set[float] | None = None) -> list[dict]:
    """학생 글의 수와 계산 표 대조. '맞음' = 계산 값과 반올림 차이 이내, '틀림' = 그 값을 뜻하는 말 바로 뒤의 수가
    30% 이내로 다르거나(상대 오차는 거리 무관) 부호만 반대. 결과에는 값 이름만 쓰고 계산 값은 쓰지 않는다(정답 유출).
    - given: 과제 글에 주어진 수(이론값·장치 값) — 비교하지 않음
    - 평균 차·t는 그룹 순서에 따라 부호가 바뀌므로 절댓값으로 비교, "1.38 줄어든다"는 음수로 봄
    - 개수(n)·자유도(df), 100 미만 정수, 0.05 같은 유의수준은 비교하지 않음"""
    from .validate import _NUM, close, numbers_in
    vals = [(c["label"], float(c["value"])) for e in calc or [] for c in e.get("values") or []
            if isinstance(c.get("value"), (int, float)) and c["value"] == c["value"] and abs(c["value"]) != float("inf")
            and not c["label"].startswith(("n", "df"))]
    if not vals:
        return []
    given = given or set()
    matched, wrong = 0, {}
    for m in _NUM.finditer(text or ""):
        xs = numbers_in(m.group())
        if not xs:
            continue
        x = xs[0]
        if (x.is_integer() and abs(x) < 100) or x in _ALPHA or any(close(x, g) for g in given):
            continue
        neg_ctx = bool(_NEG_WORDS.search(text[m.end():m.end() + 20]))
        cands = [x] + ([-x] if neg_ctx and x > 0 else [])

        def ok(lab, v):
            if any(close(c, v) for c in cands):
                return True
            return lab in _SIGNLESS and close(abs(x), abs(v))
        if any(ok(lab, v) for lab, v in vals):
            matched += 1
            continue
        before = text[max(0, m.start() - 30):m.start()]
        for lab, v in sorted(vals, key=lambda lv: abs(abs(x) - abs(lv[1])) / max(1e-12, abs(lv[1]))):
            if not _ctx_ok(lab, before) or abs(v) < 1e-3:
                continue
            d = abs(abs(x) - abs(v)) / abs(v)
            if lab not in _SIGNLESS and close(-x, v) and not neg_ctx:
                wrong[lab] = "부호"
                break
            if d <= 0.3 or "상대 오차" in lab:
                wrong.setdefault(lab, "값")
                break
    if not matched and not wrong:
        return [{"id": "data_numbers", "ok": None, "text": "답안에 데이터로 계산한 수치가 없어요 (수치로 결과를 보여 주면 좋아요)."}]
    if wrong:
        names = ", ".join(f"{k}({'부호' if w == '부호' else '값'})" for k, w in list(wrong.items())[:4])
        return [{"id": "data_numbers", "ok": False, "text": f"데이터로 계산한 결과와 다른 수치가 있어요: {names}. 다시 계산해 보세요."}]
    return [{"id": "data_numbers", "ok": True, "text": f"쓴 수치 {matched}개가 데이터로 계산한 결과와 맞아요."}]


def hide_calc(text: str, calc: list[dict] | None, student: str) -> str:
    """점검 댓글에서 계산 표의 값(학생이 쓰지 않은 것)을 지운다."""
    from .validate import close, numbers_in, _NUM
    vals = [float(c["value"]) for e in calc or [] for c in e.get("values") or []
            if isinstance(c.get("value"), (int, float)) and c["value"] == c["value"] and not c["label"].startswith(("n", "df"))]
    if not vals or not text:
        return text
    mine = numbers_in(student)

    def sub(m):
        xs = numbers_in(m.group())
        if xs and not (xs[0].is_integer() and abs(xs[0]) < 10) and any(close(xs[0], v, 0.01) for v in vals) \
                and not any(close(xs[0], y) for y in mine):
            return "(직접 계산한 값)"
        return m.group()
    return _NUM.sub(sub, text)


# ------------------------------------------------------------------ B단계: 실험 보고서 (lab_report)
LAB_SECTIONS = [   # (이름, 제목으로 찾을 말)
    ("목적", r"목적|objective|purpose|aim"),
    ("이론", r"이론|원리|theory|background"),
    ("방법", r"방법|과정|절차|장치|method|procedure|apparatus|materials"),
    ("결과", r"결과|측정|데이터|result|data"),
    ("고찰", r"고찰|토의|분석|오차|discussion|analysis|error"),
    ("결론", r"결론|요약|conclusion|summary"),
]
_HEAD_LINE = re.compile(r"^\s*(?:#{1,4}\s*|\d+[.)]\s*|[IVX]+[.)]\s*|\[|【)?\s*(.{1,30}?)\s*(?:\]|】|:)?\s*$")
_VAGUE = re.compile(r"측정\s*오차|실험\s*오차|인적\s*오차|사람의\s*실수|기계\s*오차|기계적\s*오차|human error|measurement error|experimental error", re.I)
_SPECIFIC = re.compile(r"공기\s*저항|반응\s*시간|마찰|진폭|각도|눈금|시차|온도|내부\s*저항|접촉\s*저항|도선|지시약|종말점|기포|뷰렛|피펫|"
                       r"초시계|스톱워치|타이머|길이\s*측정|줄의\s*길이|질량|무게중심|늘어|열|발열|air resistance|reaction time|friction|"
                       r"amplitude|parallax|endpoint|indicator|bubble|resistance of|temperature", re.I)
_UNIT_AFTER = re.compile(r"^\s*(?:m/s²|m/s\^?2|m/s|km/h|ms|s|min|h|mm|cm|km|m|mg|kg|g|N|J|W|kW|V|mV|A|mA|Ω|ohm|kΩ|Hz|K|°C|℃|"
                         r"mol/L|mol|mM|M|mL|L|Pa|kPa|%|초|분|미터|센티미터|그램|볼트|암페어|옴)(?![A-Za-z])")


def _sig_digits(tok: str) -> int:
    t = tok.lstrip("-−").split("e")[0].split("E")[0].replace(",", "")
    digits = t.replace(".", "").lstrip("0")
    return len(digits) if "." in t else len(digits.rstrip("0")) or 1


def _section(text: str, head_pat: str) -> str:
    """제목이 head_pat인 절의 본문 (다음 제목 전까지). 없으면 ''."""
    lines = text.splitlines()
    out, on = [], False
    for ln in lines:
        is_head = len(ln.strip()) <= 30 and bool(_HEAD_LINE.match(ln)) and bool(re.match(r"^\s*(#|\d+[.)]|[IVX]+[.)]|\[|【)", ln))
        if is_head:
            on = bool(re.search(head_pat, ln, re.I))
            continue
        if on:
            out.append(ln)
    return "\n".join(out)


def lab_report(src, concept: dict, text: str) -> list[dict]:
    """실험 보고서 초안의 결정적 점검: 절, 유효 숫자, 단위, 막연한 오차 원인. (결과 수치는 data_numbers가 계산 표와 대조)"""
    if not text.strip():
        return []
    out: list[dict] = []
    heads = [m.group(1) for ln in text.splitlines() if len(ln.strip()) <= 30 and (m := _HEAD_LINE.match(ln))]
    blob = "\n".join(heads) if heads else ""
    missing = [n for n, pat in LAB_SECTIONS if not re.search(pat, blob, re.I)]
    if len(text) > 300:   # 짧은 문항 답은 절 검사를 하지 않음
        out.append({"id": "lab_sections", "ok": not missing,
                    "text": "보고서 절: " + ("목적·이론·방법·결과·고찰·결론이 모두 있어요." if not missing else f"{'·'.join(missing)} 절이 안 보여요.")})
    from .validate import _NUM
    toks = [m for m in _NUM.finditer(text)]
    big = [m.group() for m in toks if _sig_digits(m.group()) >= 6 and "." in m.group()]
    out.append({"id": "lab_sigfigs", "ok": not big,
                "text": "유효 숫자: " + (f"{', '.join(big[:3])}처럼 자릿수가 측정 정밀도보다 많아 보여요." if big else "지나치게 긴 수가 없어요.")})
    meas = [m for m in toks if "." in m.group() and not re.match(r"^\s*[%배회번개명쪽]", text[m.end():m.end() + 2])]
    unitless = [m.group() for m in meas if not _UNIT_AFTER.match(text[m.end():m.end() + 8])]
    if len(meas) >= 4 and len(unitless) / len(meas) > 0.6:
        out.append({"id": "lab_units", "ok": None, "text": f"단위: 소수 {len(meas)}개 중 {len(unitless)}개 뒤에 단위가 없어요. 표의 열 이름에 단위를 썼는지 확인하세요."})
    disc = _section(text, r"고찰|토의|오차|discussion|error") or text
    if _VAGUE.search(disc) and not _SPECIFIC.search(disc):
        out.append({"id": "lab_error_source", "ok": False,
                    "text": "오차 원인: '측정 오차'처럼 막연하게만 썼어요. 무엇이 결과를 어느 방향으로 바꿨는지 구체적으로 써 보세요."})
    elif _SPECIFIC.search(disc):
        out.append({"id": "lab_error_source", "ok": True, "text": "오차 원인을 구체적으로 썼어요."})
    return out


# ------------------------------------------------------------------ C단계: 원문 대조 (grounding), 사례 사실 (case_facts)
_QUOTE = re.compile(r"[\"“”「『]([^\"“”」』]{6,80})[\"“”」』]")


def _source_body(src, concept: dict) -> str:
    """원문 글(문항 진술 줄은 빼지 않음 — 짧은 과제 글도 원문의 일부). 데이터 문서는 뺀다."""
    docs = [d for d in getattr(src, "documents", []) if getattr(d, "kind", "text") != "data"]
    if not docs:
        return "\n".join(src.lines)
    return "\n".join(ln for d in docs for ln in src.lines[d.start - 1:d.end])


def _g3(t: str) -> set[str]:
    t = re.sub(r"\s+", "", t)
    return {t[i:i + 3] for i in range(len(t) - 2)}


def _sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?。])\s+|(?<=다\.)\s*|\n+", text or "") if x.strip()]


def grounding(src, concept: dict, text: str) -> list[dict]:
    """요약·비평 ↔ 원문: 원문에 없는 수치, 원문에 없는 인용, 원문 근거를 찾기 어려운 문장(확인 필요)."""
    from .validate import _NUM, numbers_in
    if not text.strip():
        return []
    body = _source_body(src, concept)
    src_nums = {round(x, 6) for x in numbers_in(body)}
    out: list[dict] = []
    bad_nums = []
    for m in _NUM.finditer(text):
        xs = numbers_in(m.group())
        if xs and round(xs[0], 6) not in src_nums and not (xs[0].is_integer() and abs(xs[0]) < 10):
            bad_nums.append(m.group())
    out.append({"id": "grounding_numbers", "ok": not bad_nums,
                "text": "수치: " + (f"원문에 없는 수가 있어요 ({', '.join(bad_nums[:4])}). 원문과 다시 대조해 보세요." if bad_nums
                                     else "쓴 수치가 모두 원문에 있어요.")})
    flat = re.sub(r"\s+", "", body)
    quotes = [q for q in _QUOTE.findall(text) if re.sub(r"\s+", "", q) not in flat]
    if _QUOTE.search(text):
        out.append({"id": "grounding_quotes", "ok": not quotes,
                    "text": "인용: " + (f"원문에서 찾을 수 없는 인용이 있어요 (\"{quotes[0][:30]}\")." if quotes else "인용이 원문과 같아요.")})
    sg = _g3(body)
    sents = [s for s in _sentences(text) if len(re.sub(r"\s+", "", s)) >= 15]
    weak = [s for s in sents if len(_g3(s) & sg) / max(1, len(_g3(s))) < 0.25]
    if sents and len(weak) / len(sents) > 0.5:
        out.append({"id": "grounding_sentences", "ok": None,
                    "text": f"문장 {len(sents)}개 중 {len(weak)}개는 원문 표현과 거의 겹치지 않아요. 원문에 있는 내용인지 확인해 보세요."})
    return out


def case_facts(src, concept: dict, text: str) -> list[dict]:
    """사례 분석: 답에 사례의 구체적 사실(수·고유한 말)이 들어 있는지 (사실 인용 없이 주장만 하는 답을 표시)."""
    from .validate import numbers_in
    if not text.strip():
        return []
    body = _source_body(src, concept)
    nums = {round(x, 6) for x in numbers_in(body) if not (x.is_integer() and abs(x) < 4)}
    used_nums = {round(x, 6) for x in numbers_in(text)} & nums
    # 원문에서 한 번만 나오는 3글자 이상 낱말 = 사례 고유의 사실 후보
    cnt: dict[str, int] = {}
    for w in re.findall(r"[가-힣A-Za-z]{3,}", body):
        cnt[w] = cnt.get(w, 0) + 1
    rare = {w for w, c in cnt.items() if c <= 2}
    used_words = {w for w in rare if w in text}
    n = len(used_nums) + len(used_words)
    ok = True if n >= 5 else None   # 맞는 답은 11개 이상, 단정만 하는 답은 2~3개 (C 세트 실측)
    return [{"id": "case_facts", "ok": ok,
             "text": f"사례 사실: 답에 사례의 구체적 사실이 {n}개 보여요." + ("" if ok else " 사례의 어떤 사실이 근거인지 인용해 보세요.")}]


CHECKERS: dict[str, Callable[..., list[dict]]] = {
    "basic": basic,
    "proof_shape": proof_shape,
    "target_lang": target_lang_check,
    "lab_report": lab_report,
    "grounding": grounding,
    "case_facts": case_facts,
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
