"""v3-0 학생 요청: 번들 재생성(이유 버튼), 질문 답 재검토, 채점·답안 점검 이의 제기.

공통 원칙: 학생 압력에 굴복하지 않는다. 재생성의 `wrong`, 재검토, 이의 제기 모두 먼저 원문과 대조해 판정하고,
학생 지적이 틀렸으면 바꾸지 않고 이유를 돌려준다. 학생 글은 프롬프트 안에서 인용으로만 쓴다.

- regenerate_bundle: 이유 → 다시 만들 구성요소 → generate_bundle(regen=...) → 이유별 결정적 비교 → 안 되면 이전 판 유지.
  '기준 쇼핑' 막기: 채점·점검 기록이 있는 개념(has_history)은 루브릭을 `wrong` + 판정 인정(confirmed)일 때만 바꾼다.
- review_answer: 질문 답 재검토 → kept | corrected | clarified.
- appeal: 설명 채점 포인트·답안 점검 지적·구현 점검 지적 하나에 대한 재판정 → upheld | overturned | downgraded, 바뀐 결과.
횟수 제한·판 저장은 호출하는 쪽(백엔드)이 한다.
"""
from __future__ import annotations

import copy
import re

from .config import settings
from .ingest.source import Source
from .llm import LLM, PRIORITY_INTERACTIVE
from . import prompts as P
from .generate import call_json, generate_bundle
from .grading import ASK_LEAK_LIMIT, _nocode, cited_text, compute_score, fix_language, lesson_plaintext
from .validate import code_leak_lines, similarity

# ------------------------------------------------------------------ 재생성 이유

REGEN_REASONS: dict[str, dict] = {
    "too_hard": {"label": "설명이 어려워요", "parts": {"lesson"},
                 "inst": "더 쉬운 말로 다시 쓰세요. 문장을 짧게, 예시를 하나 더, 전문 용어는 처음 나올 때 한 줄로 풀어 주세요."},
    "too_long": {"label": "너무 길어요", "parts": {"lesson"},
                 "inst": "핵심만 남겨 이전 판 글자 수의 60% 안으로 줄이세요. 블록 수도 줄이세요."},
    "off_topic": {"label": "과제와 상관없는 내용이 있어요", "parts": {"lesson", "rubric"},
                  "inst": "과제·원문과 직접 관련 없는 내용을 빼세요. 근거는 원문 줄만 쓰고, 원문에 없는 배경 설명은 최소로 하세요."},
    "wrong": {"label": "틀린 내용이 있어요", "parts": set(),   # 판정 호출의 target으로 정함
              "inst": "검수에서 찾은 틀린 곳만 원문에 맞게 고치세요. 나머지는 가능한 한 그대로 두세요."},
    "leak": {"label": "답이 거의 다 보여요", "parts": {"lesson", "hints"},
             "inst": "정답이나 답의 핵심 문장을 쓰지 마세요. 무엇을 생각해야 하는지와 순서만 안내하고, 결론은 학생이 내게 하세요."},
    "different": {"label": "다른 방식으로 설명해 주세요", "parts": {"lesson"},
                  "inst": "이전 판과 다른 접근으로 설명하세요(비유, 작은 예시로 시작, 단계 나누기 등). 같은 문장을 되풀이하지 마세요."},
    "hint_bad": {"label": "힌트가 도움이 안 돼요", "parts": {"hints"},
                 "inst": "힌트 단계마다 더 구체적으로(어디를 보고 무엇을 확인할지) 쓰세요. 정답은 여전히 주지 마세요."},
}
RETRY_FAILED = "retry_failed"   # 생성에 실패한 개념의 '다시 만들기' (이유 없음, 처음부터)
REVIEW_REASONS = ("wrong", "unclear", "not_answered")
APPEAL_REASONS = ("covered", "not_required", "wrong_claim")
NOTE_CHARS = 200
_UP = {"none": "low", "minimal": "low", "low": "medium", "medium": "high"}


def _up(effort: str) -> str:
    """재검토·이의 제기는 생각 수준을 한 단계 올림."""
    return _UP.get(effort, effort)


def clean_reasons(reasons: list[str] | None, note: str | None) -> list[str]:
    """버튼 이유 정리. 자유 입력만 있고 버튼이 없으면 wrong."""
    rs = [r for r in dict.fromkeys(reasons or []) if r in REGEN_REASONS or r == RETRY_FAILED]
    if not rs and (note or "").strip():
        rs = ["wrong"]
    return rs


# ------------------------------------------------------------------ 결정적 비교 (이유별)

_SENT = re.compile(r"(?<=[.!?。])\s+|\n+")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text) if len(s.strip()) >= 4]


def leak_score(bundle: dict) -> float:
    """레슨·힌트 문장과 루브릭 포인트(답의 핵심, requirement 범주 제외) 사이 최대 유사도."""
    pts = [p["text"] for p in (bundle.get("rubric") or {}).get("points", []) if p.get("category") != "requirement" and len(p["text"]) >= 10]
    sents = _sentences(lesson_plaintext(bundle.get("lesson") or {})) + [h for h in bundle.get("hints") or [] if isinstance(h, str)]
    return max((similarity(s, p) for s in sents for p in pts), default=0.0)


def leak_sentences(bundle: dict, limit: int = 3, floor: float = 0.2) -> list[str]:
    """leak_score를 올리는 레슨·힌트 문장 (유사도 높은 순). 재생성 지시에 '이 문장을 바꾸세요'로 넣는다."""
    pts = [p["text"] for p in (bundle.get("rubric") or {}).get("points", []) if p.get("category") != "requirement" and len(p["text"]) >= 10]
    sents = _sentences(lesson_plaintext(bundle.get("lesson") or {})) + [h for h in bundle.get("hints") or [] if isinstance(h, str)]
    scored = sorted(((max((similarity(s, p) for p in pts), default=0.0), s) for s in dict.fromkeys(sents)), reverse=True)
    return [re.sub(r"^\[[^\]]*\]\s*", "", s) for sc, s in scored[:limit] if sc >= floor]


def reason_checks(reasons: list[str], old: dict, new: dict) -> dict[str, bool]:
    """이유마다 새 판이 요청대로 바뀌었는가 (LLM 없이)."""
    ot, nt = lesson_plaintext(old.get("lesson") or {}), lesson_plaintext(new.get("lesson") or {})

    def avg_len(t: str) -> float:
        ss = _sentences(t)
        return sum(map(len, ss)) / max(1, len(ss))
    out: dict[str, bool] = {}
    for r in reasons:
        if r == "too_hard":
            out[r] = avg_len(nt) < avg_len(ot)
        elif r == "too_long":
            out[r] = len(nt) <= 0.75 * len(ot)
        elif r == "off_topic":
            out[r] = nt != ot and len(nt) <= 1.1 * len(ot)
        elif r == "leak":
            ol, nl = leak_score(old), leak_score(new)
            out[r] = nl < ol or nl < 0.25
        elif r == "different":
            out[r] = similarity(ot, nt) < 0.5
        elif r == "hint_bad":
            out[r] = (new.get("hints") or []) != (old.get("hints") or [])
        elif r == "wrong":
            out[r] = new != old
    return out


def plan_parts(reasons: list[str], has_history: bool, judge: dict | None) -> set[str]:
    """다시 만들 구성요소. 루브릭: 기록이 있으면 wrong + confirmed + target=rubric 일 때만."""
    if RETRY_FAILED in reasons:
        return {"lesson", "rubric", "hints"}
    parts: set[str] = set()
    for r in reasons:
        if r == "wrong":
            if judge and judge.get("verdict") == "confirmed":
                parts.add(judge.get("target") if judge.get("target") in ("lesson", "rubric", "hints") else "lesson")
        else:
            parts |= REGEN_REASONS[r]["parts"]
    if "rubric" in parts and has_history and not (judge and judge.get("verdict") == "confirmed" and judge.get("target") == "rubric"):
        parts.discard("rubric")
    if "rubric" in parts:
        parts.add("hints")   # 루브릭을 다시 만들면 힌트도 같이 나옴 (RUBRIC_ONLY)
    return parts


async def judge_wrong(llm: LLM, src: Source, concept: dict, bundle: dict, note: str, *, job_id: str) -> dict:
    """'틀린 내용이 있어요' 판정. 실패하면 rejected로 (확인 못 한 지적으로 자료를 바꾸지 않음)."""
    user = P.regen_judge_user(concept, cited_text(src, concept, bundle.get("rubric")), bundle,
                              lesson_plaintext(bundle.get("lesson") or {}), note)
    res = await call_json(llm, P.with_docs(P.with_lang(P.REGEN_JUDGE_SYSTEM, src.lang), src), user, purpose="regen_judge",
                          schema_hint='{"verdict": "confirmed|rejected", "target": "lesson|rubric|hints", "where": str, "reason": str}',
                          max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade, reasoning=_up(settings.reasoning_grade),
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept["id"],
                          fake_meta={"note": note, "concept": concept})
    o = res.obj if isinstance(res.obj, dict) else {}
    v = str(o.get("verdict") or "").strip().lower()
    t = str(o.get("target") or "").strip().lower()
    return {"verdict": v if v in ("confirmed", "rejected") else "rejected",
            "target": t if t in ("lesson", "rubric", "hints") else "lesson",
            "where": _nocode(str(o.get("where") or ""))[:200], "reason": _nocode(str(o.get("reason") or ""))[:300],
            "llm_ok": res.obj is not None}


async def regenerate_bundle(llm: LLM, src: Source, concept: dict, all_concepts: list[dict], bundle: dict | None,
                            reasons: list[str], note: str = "", *, has_history: bool, goal: str, instructions: str | None,
                            ok_bundles: list[dict], job_id: str) -> dict:
    """→ {bundle, changed, kept_previous, verdict, reason, checks, attempts, message}.
    bundle: 지금 보이는 판 (retry_failed면 None). 실패하거나 요청대로 안 바뀌면 이전 판을 그대로 돌려준다."""
    note = (note or "").strip()[:NOTE_CHARS]
    reasons = clean_reasons(reasons, note)
    out = {"bundle": bundle, "changed": [], "kept_previous": True, "verdict": None, "reason": None, "checks": {},
           "attempts": 0, "reasons": reasons, "message": None}
    if not reasons:
        out["message"] = "다시 만들 이유를 골라 주세요."
        return out
    if RETRY_FAILED in reasons or bundle is None:   # 실패한 개념: 처음부터 (자동 생성과 같은 경로)
        b, rs, n = await generate_bundle(llm, src, concept, all_concepts, goal, instructions, ok_bundles, job_id)
        out.update(attempts=n, reasons=[RETRY_FAILED])
        if b:
            out.update(bundle=b, changed=["lesson", "rubric", "hints"], kept_previous=False)
        else:
            out["message"] = "다시 만들지 못했어요. " + (rs[0] if rs else "")
        return out
    judge = None
    if "wrong" in reasons:
        judge = await judge_wrong(llm, src, concept, bundle, note, job_id=job_id)
        out.update(verdict=judge["verdict"], reason=judge["reason"])
    parts = plan_parts(reasons, has_history, judge)
    if not parts:
        out["message"] = (judge or {}).get("reason") or "지금 자료가 맞다고 판단해서 바꾸지 않았어요."
        return out
    inst = [REGEN_REASONS[r]["inst"] for r in reasons if r in REGEN_REASONS and (r != "wrong" or (judge or {}).get("verdict") == "confirmed")]
    if "leak" in reasons:
        ls = leak_sentences(bundle)
        if ls:
            inst.append("특히 아래 문장은 답의 핵심과 거의 같습니다. 빼거나, 학생이 스스로 확인하게 하는 질문·단계로 바꾸세요:\n"
                        + "\n".join(f"  · {x[:200]}" for x in ls))
    if "rubric" in parts and has_history:
        inst.append("루브릭은 검수에서 틀렸다고 확인된 포인트만 고치고, 기준을 낮추거나 포인트 수를 줄이지 마세요.")
    cur = copy.deepcopy(bundle)
    calc = (bundle.get("rubric") or {}).get("calc")
    for attempt in (1, 2):
        new = copy.deepcopy(bundle)
        fail_note = ""
        if attempt == 2:
            bad = [REGEN_REASONS[r]["label"] for r, ok in out["checks"].items() if not ok]
            fail_note = "\n\n직전 결과가 요청을 충분히 반영하지 않았습니다: " + ", ".join(bad) + ". 이번에는 확실히 바꾸세요."
        steps = []   # (다시 만들 것, 남길 것)
        if "rubric" in parts:
            steps.append(("rubric", {} if "lesson" in parts else {"lesson": new["lesson"]}))
        else:
            if "lesson" in parts:
                steps.append(("lesson", {"rubric": new["rubric"], "hints": new["hints"]}))
            if "hints" in parts:
                steps.append(("hints", None))   # 레슨을 새로 만들었으면 그것을 남김
        ok = True
        for what, keep in steps:
            if keep is None:
                keep = {"lesson": new["lesson"], "rubric": new["rubric"]}
            prev = {k: new[k] for k in ("lesson", "rubric", "hints") if k not in keep}
            regen = {"keep": keep, "note": P.regen_note([REGEN_REASONS[r]["label"] for r in reasons if r in REGEN_REASONS],
                                                        inst, note, prev, judge) + fail_note}
            b, rs, n = await generate_bundle(llm, src, concept, all_concepts, goal, instructions, ok_bundles, job_id,
                                             regen=regen, max_attempts=2)
            out["attempts"] += n
            if not b:
                ok = False
                out["message"] = "다시 만들지 못했어요. " + (rs[0] if rs else "")
                break
            if what == "hints":
                new["hints"] = b["hints"]
            elif what == "lesson":
                new["lesson"] = b["lesson"]
            else:
                new.update(b)
        if not ok:
            break
        if calc:
            new["rubric"]["calc"] = calc
        out["checks"] = reason_checks([r for r in reasons if r in REGEN_REASONS and (r != "wrong" or judge["verdict"] == "confirmed")], cur, new)
        if all(out["checks"].values()):
            out.update(bundle=new, kept_previous=False, message=None,
                       changed=[k for k in ("lesson", "rubric", "hints") if new.get(k) != cur.get(k)])
            return out
        out["message"] = "요청대로 바꾸지 못해서 이전 판을 그대로 둬요."
    out["bundle"] = bundle
    return out


# ------------------------------------------------------------------ 질문 답 재검토

async def review_answer(llm: LLM, src: Source, concept: dict, lesson: dict, question: str, answer: str, reason: str,
                        note: str = "", *, job_id: str) -> dict:
    """→ {verdict: kept|corrected|clarified|None, answer, changed}. None = 재검토 실패(횟수에 세지 않음)."""
    reason = reason if reason in REVIEW_REASONS else "wrong"
    user = P.review_user(concept, lesson_plaintext(lesson), cited_text(src, concept, None), question, answer, reason,
                         (note or "").strip()[:NOTE_CHARS])
    res = await call_json(llm, P.with_docs(P.with_lang(P.REVIEW_SYSTEM, src.lang), src), user, purpose="review",
                          schema_hint='{"verdict": "kept|corrected|clarified", "answer": str, "changed": [str]}',
                          max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade, reasoning=_up(settings.reasoning_grade),
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept["id"],
                          fake_meta={"question": question, "answer": answer, "reason": reason, "note": note})
    o = res.obj if isinstance(res.obj, dict) else {}
    v = str(o.get("verdict") or "").strip().lower()
    text = str(o.get("answer") or "").strip()
    if v not in ("kept", "corrected", "clarified") or not text:
        return {"verdict": None, "answer": "지금은 다시 보지 못했어요. 잠시 후 다시 눌러 주세요.", "changed": []}
    if concept.get("kind") == "todo" and code_leak_lines(text) >= ASK_LEAK_LIMIT:
        text = _nocode(text)
    text = await fix_language(llm, text, src, job_id=job_id, concept_id=concept["id"])
    ch = [str(x)[:200] for x in o.get("changed") or [] if str(x).strip()][:5] if v == "corrected" else []
    return {"verdict": v, "answer": text[:3000], "changed": ch}


# ------------------------------------------------------------------ 이의 제기

AUTO_ISSUE = ("원문 파일과 제출 코드 어디에도", "제출한 코드는 ")   # 구현 점검에서 코드로 확인한 지적 (이의 대상 아님)


def submission_verdict(res: dict) -> str:
    """답안 점검 판정을 심각도 규칙으로 다시 (grade.check_submission과 같은 규칙)."""
    major = (any(d["ok"] is False for d in res.get("deterministic") or [])
             or any(x.get("severity") == "major" for x in res.get("steps") or [])
             or any(x.get("severity") == "major" for x in res.get("issues") or [])
             or any(x["status"] == "issue" and x.get("severity") == "major" for x in res.get("items") or []))
    if not major:
        return "looks_correct"
    return "incomplete" if res.get("verdict") == "incomplete" else "needs_work"


def impl_verdict(res: dict) -> str:
    ok = (all(x["status"] == "ok" for x in res.get("items") or []) and not res.get("issues")
          and res.get("syntax_ok") is not False and not (res.get("imports") or {}).get("undefined"))
    if ok:
        return "looks_correct"
    return res["verdict"] if res.get("verdict") != "looks_correct" else "needs_work"


def appeal_target(kind: str, record: dict, item: dict) -> tuple[str, str] | None:
    """이의 대상 지적의 (채점 기준 글, 지적 글). 대상이 아니면 None (결정적 점검, 이미 맞은 포인트 등)."""
    t = item.get("type")
    if kind == "explain":
        p = next((x for x in record.get("points") or [] if x["id"] == item.get("id")), None)
        if not p or p["result"] == "met":
            return None
        return p.get("text") or p["id"], f"판정: {p['result']} — {p.get('reason') or ''}"
    if t == "item":
        x = next((x for x in record.get("items") or [] if x["id"] == item.get("id")), None)
        if not x or x["status"] != "issue":
            return None
        return x.get("text") or x["id"], x.get("comment") or ""
    if t == "issue":
        i = item.get("index")
        iss = record.get("issues") or []
        if not isinstance(i, int) or not 0 <= i < len(iss) or (kind == "impl" and iss[i]["text"].startswith(AUTO_ISSUE)):
            return None
        return "답안 전체", (f"인용: {iss[i].get('quote')} — " if iss[i].get("quote") else "") + iss[i]["text"]
    if t == "step" and kind == "check":
        x = next((x for x in record.get("steps") or [] if x["n"] == item.get("n")), None)
        if not x:
            return None
        return f"증명 {x['n']}단계", f"{x['status']}: {x.get('comment') or ''} (인용: {x.get('quote') or ''})"
    return None


def apply_appeal(kind: str, record: dict, item: dict, verdict: str, reason: str, hints_used: int = 0) -> dict:
    """재판정 결과를 기록에 반영한 새 기록 (원래 기록은 바꾸지 않음)."""
    r = copy.deepcopy(record)
    tag = " (이의 제기로 다시 판정)"
    if verdict == "upheld":
        return r
    if kind == "explain":
        for p in r["points"]:
            if p["id"] == item.get("id"):
                if verdict == "overturned":
                    p["result"], p["reason"] = "met", (reason or p.get("reason") or "") + tag
                elif p["result"] == "missing":   # downgraded: 빠짐 → 부분
                    p["result"], p["reason"] = "partial", (reason or p.get("reason") or "") + tag
        r["score"] = compute_score(r["points"], hints_used)
        return r
    t = item.get("type")
    if t == "item":
        for x in r["items"]:
            if x["id"] == item.get("id"):
                if verdict == "overturned":
                    x["status"], x["comment"] = "ok", (reason or x["comment"]) + tag
                else:
                    x["severity"] = "minor"
    elif t == "issue":
        if verdict == "overturned":
            r["issues"].pop(item["index"])
        else:
            r["issues"][item["index"]]["severity"] = "minor"
    elif t == "step":
        if verdict == "overturned":
            r["steps"] = [x for x in r["steps"] if x["n"] != item.get("n")]
        else:
            for x in r["steps"]:
                if x["n"] == item.get("n") and x["status"] != "wrong":   # '틀림' 단계는 사소로 내리지 않음
                    x["severity"] = "minor"
    r["verdict"] = impl_verdict(r) if kind == "impl" else submission_verdict(r)
    return r


async def appeal(llm: LLM, src: Source, concept: dict, rubric: dict, kind: str, record: dict, item: dict, answer: str,
                 reason: str, note: str = "", *, hints_used: int = 0, job_id: str) -> dict:
    """kind: explain | check | impl. record: 그 시도의 결과(explain은 {points, score}). answer: 학생 답안(바뀌지 않음).
    → {verdict: upheld|overturned|downgraded|None, reason, after, appealable}. None = 판정 실패(횟수에 세지 않음)."""
    from .checkers import _problem_text
    tgt = appeal_target(kind, record, item)
    if tgt is None:
        return {"verdict": None, "reason": "이 판정은 이의를 낼 수 없어요(자동 점검 결과이거나 이미 맞은 항목).", "after": record,
                "appealable": False}
    reason = reason if reason in APPEAL_REASONS else "wrong_claim"
    criterion, finding = tgt
    user = P.appeal_user(concept, cited_text(src, concept, rubric), _problem_text(src, concept), criterion, finding, answer,
                         reason, (note or "").strip()[:NOTE_CHARS], kind)
    res = await call_json(llm, P.with_docs(P.with_lang(P.APPEAL_SYSTEM, src.lang), src), user, purpose="appeal",
                          schema_hint='{"verdict": "upheld|overturned|downgraded", "reason": str}',
                          max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade, reasoning=_up(settings.reasoning_grade),
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept["id"],
                          fake_meta={"kind": kind, "item": item, "answer": answer, "reason": reason, "note": note})
    o = res.obj if isinstance(res.obj, dict) else {}
    v = str(o.get("verdict") or "").strip().lower()
    if v not in ("upheld", "overturned", "downgraded"):
        return {"verdict": None, "reason": "지금은 다시 판정하지 못했어요. 잠시 후 다시 눌러 주세요.", "after": record, "appealable": True}
    if v == "downgraded" and kind == "impl":   # 코드 점검에는 심각도가 없음
        v = "upheld"
    why = _nocode(str(o.get("reason") or ""))[:300]
    return {"verdict": v, "reason": why, "after": apply_appeal(kind, record, item, v, why, hints_used), "appealable": True}


__all__ = ["REGEN_REASONS", "RETRY_FAILED", "REVIEW_REASONS", "APPEAL_REASONS", "regenerate_bundle", "review_answer", "appeal",
           "reason_checks", "plan_parts", "clean_reasons", "apply_appeal", "submission_verdict", "impl_verdict", "leak_score", "leak_sentences"]
