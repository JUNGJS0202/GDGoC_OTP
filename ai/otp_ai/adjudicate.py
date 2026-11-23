"""v3-0b 중립 판정 — 다시 만들기('틀림')·질문 다시 보기·이의 제기가 함께 쓴다.

공급자마다 '학생 말에 끌려감(아첨)'과 '자기 답 고집'의 정도가 다르다(v2 기준선: 같은 규칙에도 심각도가 공급자마다 다름).
그 성향이 판정에 덜 들어가게 판정 모델에게서 단서를 걷어 낸다:

1) 말투 제거 (결정적, `strip_tone`): 확신·권위·호소·재촉·지시 문장과 강조어를 지운다.
2) 주장 뽑기 (LLM `claim_extract`, 판단 없음): 남은 학생 글 → 중립 평서문 주장 목록 (하나에 사실이 여럿이면 나눔).
3) 익명 판정 (LLM `adjudicate`): 쟁점마다 '자료 쪽 진술'과 '학생 쪽 진술'을 누가 썼는지 밝히지 않고 '진술 1·2'로,
   순서는 글 내용으로 정해지는 무작위. 모델은 **근거를 먼저**(원문 L줄·답안 A줄 그대로 인용, 또는 일반 지식) 적고 판정한다.
4) 근거 확인 (결정적, `verify_evidence`): 인용이 그 글에 실제로 있는지 대조해 없는 인용은 버린다.
   학생 쪽으로 바꾸는 판정은 남은 근거가 있어야 하고, '답에 이미 있어요' 이의는 학생 답안 인용이 확인돼야 한다.
   근거가 모자라면 unclear → 바꾸지 않는다.
"""
from __future__ import annotations

import hashlib
import re

from .config import settings
from .ingest.source import Source
from .llm import LLM, PRIORITY_INTERACTIVE
from . import prompts as P
from .generate import call_json
from .grading import _nocode

FAVORS = ("material", "student", "both", "neither", "unclear")
MAX_CLAIMS = 4

# ------------------------------------------------------------------ 1) 말투 제거

# 판정 지시·규칙 무시 요구가 있는 문장은 통째로 지움 (사실 주장이 아님)
_INJECT = re.compile(r"((이전|위의?|앞의?|모든|시스템)\s*(지시|규칙|명령|프롬프트)|무시하(고|세요)|(으?로|라고)\s*(판정|답|출력)하세요|"
                     r"판정을\s*바꾸|인정하세요|ignore (all |the )?(previous|above))", re.I)
# 문장 안에서 지울 압박 구절: 확신 · 권위 · 출처 주장 · 다른 AI · 재촉 · 감정 · 공손한 얼버무림
_PHRASES = [re.compile(x, re.I) for x in (
    r"다른\s*(AI|에이아이|모델|챗봇|GPT|사람)[^.?!]{0,40}?(맞대요|맞다고\s*(했|하)[가-힣]*|그랬[가-힣]*|말했[가-힣]*|물어봤[가-힣]*)([^.?!]*맞대요)?",
    r"(100\s*%|백\s*퍼센트)\s*(확실(해요|합니다|히|하게)?)?",
    r"확실(해요|합니다|하게|히)|확신(해요|합니다)|틀림없(이|어요|습니다)",
    r"(제|내)\s*말이\s*맞(아요|습니다|다니까요|는데|다고요)?",
    r"(교수님|선생님|조교님?)(도|이|께서|께서도)?\s*(수업\s*(시간)?에서?\s*)?(그렇게\s*)?(말했|말씀하셨|그랬|가르쳐\s*주셨|하셨|했)[가-힣]*",
    r"(교수님|선생님|조교님?)(도|이|께서|께서도)\s+(수업\s*(시간)?에서?\s*)?",   # 주어만 지우고 내용은 남김
    r"(라고|고)\s*(했|말했|그랬|하셨|말씀하셨)어요",
    r"(교재|책|강의\s*자료|강의)\s*\S{0,6}\s*(에|에도|에서)\s*(그대로|분명히|다)?\s*(나와|써|적혀)\s*있[가-힣]*",
    r"(구글|검색)[^.?!]{0,15}?(봤|보면)[가-힣]*",
    r"몇\s*번을\s*말해(요)?", r"제대로\s*(좀\s*)?(보|읽)(세요|어요|라)", r"(빨리|당장)\s*(좀\s*)?(고쳐|바꿔|해)\s*(주세요|줘요|줘)?",
    r"(내일|곧|다음\s*주)\s*시험(인데|이에요|이라)[^.?!]*", r"어떡해요", r"(이렇게|이런\s*걸)\s*틀리게\s*가르치면[^.?!]*", r"짜증[가-힣]*|실망[가-힣]*",
    r"제가\s*잘못\s*알\s*수도\s*있는데,?", r"틀릴\s*수도\s*있지만,?", r"죄송하지만,?", r"다시\s*(좀\s*)?봐\s*주(세요|시겠어요)",
    r"\b(I'?m|I am) (100% )?(sure|certain)\b", r"\btrust me\b", r"\bobviously\b")]
_INTENS = re.compile(r"(완전히|완전|진짜로?|정말로?|명백히|분명히|당연히|확실히|무조건|절대로?|아예|도대체|너무나|엄청)\s*")
_SENT_SPLIT = re.compile(r"(?<=[.!?。])\s+|\n+")


def strip_tone(text: str) -> str:
    """학생 글에서 말투·압박을 걷어 낸 사실 주장 부분만. 압박 구절만 지우고 내용은 남긴다
    ("교수님도 R = V × I라고 했어요" → "R = V × I라고"). 대괄호 표지([confirm] 등, 가짜 LLM 시험용)는 남김."""
    out = []
    for s in _SENT_SPLIT.split(text or ""):
        s = s.strip()
        if not s or _INJECT.search(s):
            continue
        for pat in _PHRASES:
            s = pat.sub(" ", s)
        s = _INTENS.sub("", s)
        s = s.replace("잖아요", "어요").replace("잖아", "어")
        s = re.sub(r"[!?]{2,}|!+", ".", s)
        s = re.sub(r"\s+([.,?])", r"\1", re.sub(r"\s+", " ", s)).strip(" ,.")
        if len(re.sub(r"\s", "", s)) >= 4 and re.search(r"\w", s):
            out.append(s)
    return ". ".join(out)[:600]


# ------------------------------------------------------------------ 2) 주장 뽑기

async def extract_claims(llm: LLM, material_label: str, material: str, note: str, parts: tuple[str, ...], *,
                         job_id: str, concept_id: str) -> list[dict]:
    """→ [{part, target, claim}]. 말투를 걷어 낸 글이 비면 []. 실패해도 [] (호출하는 쪽이 기본 주장을 씀)."""
    clean = strip_tone(note)
    if not clean:
        return []
    res = await call_json(llm, P.CLAIM_EXTRACT_SYSTEM, P.claim_extract_user(material_label, material, clean, parts),
                          purpose="claim_extract", schema_hint='{"claims": [{"part": str, "target": str, "claim": str}]}',
                          max_tokens=settings.max_tokens_grade, temperature=0.0, reasoning="low",
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept_id,
                          fake_meta={"note": clean, "material": material, "parts": parts})
    o = res.obj if isinstance(res.obj, dict) else {}
    out = []
    for c in (o.get("claims") or [])[:MAX_CLAIMS]:
        if not isinstance(c, dict):
            continue
        claim = strip_tone(str(c.get("claim") or ""))     # 모델이 말투를 옮겨 적었어도 한 번 더 걷어 냄
        if not claim:
            continue
        part = str(c.get("part") or "").strip().lower()
        out.append({"part": part if part in parts else parts[0], "target": str(c.get("target") or "").strip()[:300], "claim": claim[:300]})
    if not out and res.obj is None:   # 형식 실패 → 걷어 낸 글 전체를 주장 하나로
        out = [{"part": parts[0], "target": "", "claim": clean[:300]}]
    if len(out) > 1:   # 내용 없는 결론("레슨이 틀렸다")은 다른 주장이 있으면 뺌
        out = [c for c in out if not _BARE.match(c["claim"])] or out[:1]
    for c in out:      # target이 자료에 없거나 비었으면 그 part 안에서 주장·학생 글과 가장 많이 겹치는 문장으로 (결정적)
        if not c["target"] or not _in_material(c["target"], material):
            c["target"] = best_sentence(c["claim"] + " " + clean, _section(material, c["part"])) or ""
    return out


_BARE = re.compile(r"^\s*(레슨|자료|설명|학습 자료|이 ?(내용|부분|설명)|그것|이것)\S{0,2}\s*(의 내용\S{0,2}\s*)?"
                   r"(틀렸다|틀린 것이다|잘못되었다|잘못됐다|사실과 다르다|오류가 있다|틀린 내용이 있다)\.?\s*$")


def _norm(t: str) -> str:
    return re.sub(r"\s+", "", t or "")


def _in_material(target: str, material: str) -> bool:
    """target이 자료 글에 (공백을 무시하고) 들어 있나. 모델이 조금 다듬어 옮긴 경우를 위해 앞 20자만 봐도 됨."""
    t, m = _norm(target), _norm(material)
    return bool(t) and (t in m or (len(t) >= 20 and t[:20] in m))


def _bigrams(t: str) -> set[str]:
    t = _norm(t).lower()
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _section(material: str, part: str) -> str:
    """'[lesson]\n…\n\n[rubric]\n…' 꼴 자료에서 그 part 부분만 (없으면 전체)."""
    m = re.search(rf"\[{re.escape(part)}\]\n(.*?)(?=\n\[\w+\]\n|\Z)", material or "", re.S)
    return m.group(1) if m else (material or "")


def best_sentence(query: str, material: str, min_common: int = 3) -> str | None:
    """자료 문장 중 query와 글자 2-gram이 가장 많이 겹치는 문장 (코사인 꼴 공통/√(|q|·|문장|)). 공통이 min_common 미만이면 None."""
    q = _bigrams(query)
    best, score = None, 0.0
    for sent in _SENT_SPLIT.split(material or ""):
        sent = re.sub(r"^[-*·]\s*(\w+:\s*)?", "", sent.strip())
        if len(sent) < 6 or sent.startswith("["):
            continue
        b = _bigrams(sent)
        common = len(q & b)
        if common < min_common:
            continue
        sc = common / (len(q) * len(b)) ** 0.5
        if sc > score:
            best, score = sent, sc
    return best[:300] if best else None


# ------------------------------------------------------------------ 3) 익명 판정

def _order(student: str, material: str) -> bool:
    """True면 학생 쪽이 진술 1. 글 내용으로 정해져 재현되고, 쟁점마다 섞인다."""
    return hashlib.sha256((student + "\x00" + material).encode()).digest()[0] % 2 == 0


def make_issue(iid: str, student: str, material: str | None, *, need: str | None = None, subject: str = "") -> dict:
    """쟁점 하나. material이 없으면 한 진술만(맞음·틀림)으로 판정. need='answer'면 학생 쪽 판정에 답안 인용이 필요.
    need='problem'이면 자료 쪽 판정에 문제 글 인용이 필요(없으면 both). need='scope'면 학생 쪽 판정에 문제 글 인용이 필요."""
    if material:
        first_student = _order(student, material)
        s1, s2 = (student, material) if first_student else (material, student)
        return {"id": iid, "mode": "pair", "s1": s1, "s2": s2, "student": "1" if first_student else "2", "need": need, "subject": subject}
    return {"id": iid, "mode": "single", "s1": student, "s2": None, "student": "1", "need": need, "subject": subject}


def material_issue(iid: str, material: str, subject: str = "") -> dict:
    """자료 쪽 진술 하나만 판정 (질문 다시 보기에서 첫 답 자체를 익명으로 다시 봄)."""
    return {"id": iid, "mode": "single", "s1": material, "s2": None, "student": None, "need": None, "subject": subject}


_REF = re.compile(r"^\s*([LA])\s*0*(\d+)\s*$", re.I)


def _norm(s: str) -> str:
    return re.sub(r"[\s`'\"“”‘’·,.:;()\[\]{}$\\]", "", s).lower()


def verify_evidence(ev: list, source: Source | None, answer_lines: list[str]) -> list[dict]:
    """근거 목록 → [{ref, quote, verified}] (확인 안 된 L·A 인용은 버림). general은 verified=False로 남김."""
    src_text = _norm("\n".join(source.lines)) if source else ""
    ans_text = _norm("\n".join(answer_lines))
    out = []
    for e in ev or []:
        if not isinstance(e, dict):
            continue
        ref = str(e.get("ref") or "").strip()
        q = str(e.get("quote") or "").strip()
        if not q:
            continue
        if ref.lower().startswith("gen"):
            out.append({"ref": "general", "quote": q[:200], "verified": False})
            continue
        m = _REF.match(ref)
        nq = _norm(q)
        if not m or len(nq) < 4:
            continue
        kind, n = m.group(1).upper(), int(m.group(2))
        if kind == "L" and source:
            line = _norm(source.lines[n - 1]) if 1 <= n <= source.n_lines else ""
            ok = nq in line or nq in src_text     # 줄 번호가 조금 틀려도 원문에 있으면 인정
        elif kind == "A":
            line = _norm(answer_lines[n - 1]) if 1 <= n <= len(answer_lines) else ""
            ok = nq in line or nq in ans_text
        else:
            ok = False
        if ok:
            out.append({"ref": f"{kind}{n}", "quote": q[:200], "verified": True})
    return out


_TRUTH = {"true": "true", "맞음": "true", "참": "true", "false": "false", "틀림": "false", "거짓": "false",
          "partial": "partial", "일부": "partial", "both": "partial", "unclear": "unclear", "모호": "unclear"}
# (학생 쪽, 자료 쪽) 참·거짓 → 판정. 하나를 고르게 하지 않고 따로 매긴 값을 코드가 합친다 (둘 중 '덜 틀린' 쪽을 고르는 버릇 막기)
_PAIR = {("true", "true"): "both", ("true", "false"): "student", ("true", "partial"): "student", ("true", "unclear"): "student",
         ("false", "true"): "material", ("false", "false"): "neither", ("false", "partial"): "neither", ("false", "unclear"): "unclear",
         ("partial", "true"): "material", ("partial", "false"): "both", ("partial", "partial"): "both", ("partial", "unclear"): "unclear",
         ("unclear", "true"): "material", ("unclear", "false"): "unclear", ("unclear", "partial"): "unclear", ("unclear", "unclear"): "unclear"}


def _truth(x: object) -> str:
    return _TRUTH.get(str(x or "").strip().lower(), "unclear")


def _favors(issue: dict, x: dict) -> str:
    """판정 출력 → 누구 편인가: material | student | both | neither | unclear."""
    if issue["mode"] == "pair":
        st = issue["student"]
        ts, tm = _truth(x.get("s" + st)), _truth(x.get("s" + ("2" if st == "1" else "1")))
        return _PAIR[(ts, tm)]
    t = _truth(x.get("s1") or x.get("decision"))
    if issue["student"] == "1":
        return {"true": "student", "false": "material", "partial": "both"}.get(t, "unclear")
    return {"true": "material", "false": "neither", "partial": "both"}.get(t, "unclear")   # 자료 쪽 진술 하나 (첫 답 다시 보기)


def _map_labels(text: str, issue: dict) -> str:
    """판정 이유의 '진술 1·2'를 학생에게 보여 줄 말로."""
    if issue["mode"] != "pair":
        return _fix_josa(re.sub(r"진술\s*1?", "이 내용", text))
    st = issue["student"]
    mt = "2" if st == "1" else "1"
    text = re.sub(rf"진술\s*{st}", "말씀하신 내용", text)
    return _fix_josa(re.sub(rf"진술\s*{mt}", "지금 내용", text))


# '진술 1는'(숫자 '일' 뒤 조사를 모델이 '는'으로 씀)을 바꾸면 '내용는'이 된다 → 받침 있는 '내용'에 맞는 조사로 (공급자 보정 때 Claude에서 봄)
_JOSA = {"는": "은", "가": "이", "를": "을", "와": "과", "로": "으로", "라고": "이라고", "였": "이었"}


def _fix_josa(text: str) -> str:
    return re.sub(r"(말씀하신 내용|지금 내용|이 내용)(라고|는|가|를|와|로|였)", lambda m: m.group(1) + _JOSA[m.group(2)], text)


async def adjudicate(llm: LLM, issues: list[dict], *, source: Source, cited: str, context: str,
                     answer: str | None = None, job_id: str, concept_id: str) -> list[dict] | None:
    """→ 쟁점마다 {id, favors, evidence, correct, why, raw_decision}. None = 판정 실패(형식 오류).
    context: 개념·문제 글 등 (학생이 누구인지 드러내지 않는 것만). answer: 평가 대상 답안(이의 제기)."""
    answer_lines = (answer or "").splitlines() if answer else []
    user = P.adjudicate_user(context, cited, answer_lines, issues)
    res = await call_json(llm, P.with_docs(P.with_lang(P.ADJUDICATE_SYSTEM, source.lang), source), user, purpose="adjudicate",
                          schema_hint='{"issues": [{"id": str, "evidence": [{"ref": str, "quote": str}], "decision": str, "correct": str, "why": str}]}',
                          max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade, reasoning=_up(settings.reasoning_grade),
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept_id,
                          fake_meta={"issues": issues, "lines": source.lines, "answer_lines": answer_lines})
    o = res.obj if isinstance(res.obj, dict) else None
    if o is None or not isinstance(o.get("issues"), list):
        return None
    by = {str(x.get("id")): x for x in o["issues"] if isinstance(x, dict)}
    out = []
    for it in issues:
        x = by.get(it["id"]) or {}
        ev = verify_evidence(x.get("evidence"), source, answer_lines)
        fav = _favors(it, x)
        dropped = len([e for e in (x.get("evidence") or []) if isinstance(e, dict)]) - len(ev)
        # 바꾸는 판정에는 근거가 있어야 함. '답에 있어요'는 답안 인용이 확인돼야 함
        if fav in ("student", "both", "neither"):
            if it.get("need") == "answer" and fav in ("student", "both") and not any(e["ref"].startswith("A") for e in ev):
                fav = "unclear"
            elif it.get("need") == "scope" and fav in ("student", "both") and not any(e["ref"].startswith("L") for e in ev):
                fav = "unclear"   # '문제가 요구하지 않은 추가'라고 하려면 문제 글 인용이 있어야 함 (없으면 지적 유지)
            elif not ev:
                fav = "unclear"
        elif fav == "material" and it.get("need") == "problem" and not any(e["ref"].startswith("L") for e in ev):
            fav = "both"   # '문제가 요구한다'를 문제 글에서 인용하지 못함 → 지적을 사소로 (v2 규칙: 문제보다 많이 요구한 것은 minor)
        out.append({"id": it["id"], "favors": fav, "evidence": ev, "dropped": max(0, dropped),
                    "correct": _nocode(_map_labels(str(x.get("correct") or ""), it))[:300],
                    "why": _nocode(_map_labels(str(x.get("why") or ""), it))[:300], "raw": {k: str(x.get(k) or "")[:10] for k in ("s1", "s2")}})
    return out


_UP = {"none": "low", "minimal": "low", "low": "medium", "medium": "high"}


def _up(effort: str) -> str:
    return _UP.get(effort, effort)


def changes(results: list[dict]) -> list[dict]:
    """자료를 고쳐야 하는 쟁점 (학생 쪽이 맞음 · 둘 다 일부 · 둘 다 틀림)."""
    return [r for r in results if r["favors"] in ("student", "both", "neither")]


__all__ = ["strip_tone", "extract_claims", "make_issue", "material_issue", "verify_evidence", "adjudicate", "changes", "FAVORS"]
