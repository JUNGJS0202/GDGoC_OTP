"""[6] 1차 채점 · [7] 추가 질문 · [8] 2차 채점 · 레슨 중 질문 · 제출 피드백 · 힌트."""
from __future__ import annotations

import ast
import re
import textwrap

from .config import HINT_PENALTY, PASS_THRESHOLD, settings
from .ingest.source import Source
from .llm import LLM, PRIORITY_INTERACTIVE
from . import prompts as P
from .generate import call_json, estimate_tokens
from .validate import CATEGORY_LABEL, _is_cjk_ideograph, normalize_grade

SCORE = {"met": 1.0, "partial": 0.5, "missing": 0.0}
GRADE_SCHEMA = '{"points": [{"id": "p1", "result": "met|partial|missing", "reason": str}], "misconceptions_hit": [str]}'


class GradeError(Exception):
    pass


def cited_text(src: Source, concept: dict, rubric: dict | None, budget: int = 6000) -> str:
    ranges = [tuple(r) for r in concept["ranges"]]
    if rubric:
        ranges += [tuple(p["lines"]) for p in rubric.get("points", [])]
    ranges.sort()
    merged: list[list[int]] = []
    for s, e in ranges:
        if merged and s <= merged[-1][1] + 2:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    out, acc = [], 0
    for s, e in merged:
        t = src.numbered(s, e)
        acc += estimate_tokens(t)
        if acc > budget:
            out.append("... (생략)")
            break
        out.append(t)
    return "\n...\n".join(out)


_CODE_LINE = re.compile(r"^\s*(def |class |return\b|for |while |if |elif |else:|import |from |continue\b|break\b|pass\b|raise\b|"
                        r"[\w\[\]\.]+\s*[-+*/]?=[^=]|[\w\.]+\(.*\)\s*$|[\])}]\s*$)")


def is_code_only(text: str) -> bool:
    """설명이 사실상 코드뿐인지 (규칙): 코드처럼 보이는 줄이 3줄 이상이고 대부분이며, 한글이 거의 없음."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3:
        return False
    code = sum(1 for ln in lines if _CODE_LINE.match(ln))
    hangul = sum(1 for ch in text if "가" <= ch <= "힣")
    return code / len(lines) >= 0.7 and hangul / max(1, len(text.replace(" ", ""))) < 0.15


def compute_score(points: list[dict], hints_used: int) -> float:
    if not points:
        return 0.0
    base = 100.0 * sum(SCORE[p["result"]] for p in points) / len(points)
    return max(0.0, round(base - HINT_PENALTY * hints_used, 1))


def passed(score: float, goal: str) -> bool:
    return score >= PASS_THRESHOLD.get(goal, 70)


async def grade(llm: LLM, src: Source, concept: dict, rubric: dict, goal: str, explanation: str, *,
                job_id: str, followup: dict | None = None, answer: str | None = None) -> tuple[list[dict], list[str], list[str]]:
    """→ (포인트별 결과 [{id, result, reason}], 흡수 내역, 오해)."""
    user = P.grade_user(concept, rubric, cited_text(src, concept, rubric), goal, explanation, followup, answer,
                        plan=concept.get("role") == "task")
    last = None
    for attempt in (1, 2):
        res = await call_json(llm, P.GRADE_SYSTEM, user, purpose="grade2" if followup else "grade1",
                              schema_hint=GRADE_SCHEMA, max_tokens=settings.max_tokens_grade,
                              temperature=settings.temp_grade, reasoning=settings.reasoning_grade,
                              priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept["id"], attempt=attempt,
                              fake_meta={"rubric": rubric, "explanation": explanation, "answer": answer})
        if res.obj is not None:
            pts, notes, mis = normalize_grade(res.obj, rubric)
            if pts is not None:
                if is_code_only(explanation if answer is None else explanation + "\n" + answer):
                    pts = [{**p, "result": "partial", "reason": p["reason"] + " (말로 된 설명 없이 코드만 있어 최대 '부분'으로 처리)"}
                           if p["result"] == "met" else p for p in pts]
                    notes = notes + ["code_only_cap"]
                return pts, res.fixes + notes, mis
            last = f"채점 출력 형식 오류: {notes}"
        else:
            last = res.error
    raise GradeError(last or "채점 실패")


def _point_label(rp: dict | None) -> str:
    """피드백에서 포인트를 가리킬 짧은 이름: 범주(task)가 있으면 범주, 없으면 포인트 문장 앞부분."""
    if not rp:
        return "빠진 부분"
    if rp.get("category") in CATEGORY_LABEL:
        return CATEGORY_LABEL[rp["category"]]
    t = re.sub(r"\s+", " ", str(rp.get("text") or "")).strip().rstrip(".")
    if len(t) <= 30:
        return t
    cut = t[:30]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut) + "…"   # 단어 중간에서 자르지 않음


def make_feedback(points: list[dict], rubric: dict, passed: bool, notes: list[str] | None = None) -> str:
    """채점 결과를 펫 말투 피드백 한두 문장으로 (LLM 호출 없음, 규칙 기반).

    points: grade() 또는 merge_rounds() 결과. notes: grade()의 흡수 내역 (code_only_cap 확인용).
    """
    if not points:
        return "음… 이번 설명은 채점하지 못했어. 다시 한번 말해 줄래?"
    by_id = {p["id"]: p for p in rubric.get("points") or []}
    met = [p for p in points if p["result"] == "met"]
    weak = [p for p in points if p["result"] != "met"]
    if "code_only_cap" in (notes or []):
        return "코드는 봤어! 그런데 코드만 말고, 어떻게 동작하는지 말로도 설명해 줄래?"
    if not weak:
        return f"완벽해! {len(points)}개 포인트를 전부 설명했어."
    first = next((p for p in weak if p["result"] == "missing"), weak[0])
    label = _point_label(by_id.get(first["id"]))
    gap = "빠졌어" if first["result"] == "missing" else "조금 부족했어"
    if passed:
        return f"잘 설명했어! 다만 '{label}' 부분이 {gap}."
    if met:
        return f"{len(met)}개는 잘 짚었어. 그런데 '{label}' 부분이 {gap}."
    return "아직 핵심이 잘 안 보여. 레슨을 다시 보고 설명해 줄래?"


def pick_followup_point(points: list[dict]) -> dict | None:
    for want in ("missing", "partial"):
        for p in points:
            if p["result"] == want:
                return p
    return None


FALLBACK_Q = "음… 그 부분 조금만 더 자세히 알려 줄래? 특히 왜 그렇게 해야 하는지 궁금해!"


async def make_followup(llm: LLM, concept: dict, rubric: dict, point: dict, explanation: str, *, job_id: str) -> str:
    rp = next((p for p in rubric["points"] if p["id"] == point["id"]), None)
    if not rp:
        return FALLBACK_Q
    res = await call_json(llm, P.FOLLOWUP_SYSTEM, P.followup_user(concept, rp, point["result"], explanation),
                          purpose="followup", schema_hint='{"question": str}', max_tokens=2000,
                          temperature=0.5, reasoning="none", priority=PRIORITY_INTERACTIVE,
                          job_id=job_id, concept_id=concept["id"], fake_meta={"point": rp})
    q = (res.obj or {}).get("question") if res.obj else None
    if not isinstance(q, str) or not q.strip():
        return FALLBACK_Q
    q = q.strip()
    # 포인트 문장을 그대로 노출하면 질문으로 쓰지 않음
    if rp["text"] in q:
        return FALLBACK_Q
    return q[:300]


def merge_rounds(r1: list[dict], r2: list[dict]) -> list[dict]:
    """2차 채점은 1차보다 나빠지지 않게 포인트별 최댓값 (추가 답변으로 감점되지 않도록)."""
    best = {p["id"]: p for p in r1}
    out = []
    for p in r2:
        a = best.get(p["id"])
        if a and SCORE[a["result"]] > SCORE[p["result"]]:
            out.append({**a, "reason": a["reason"] + " (1차 판정 유지)"})
        else:
            out.append(p)
    return out


def lesson_plaintext(lesson: dict) -> str:
    """레슨 블록을 질문하기 프롬프트용 평문으로. 과제 해결 모드 블록(io/tools/approach)은 `text`가 없으므로 따로 펼친다."""
    def io_rows(rows) -> str:
        return "; ".join(" ".join(str(r.get(k)) for k in ("name", "type", "shape") if r.get(k)) + (f" — {r['desc']}" if r.get("desc") else "")
                         for r in rows or [] if isinstance(r, dict))

    out = []
    for b in lesson.get("blocks", []):
        t = b.get("type")
        if t == "code_ref":
            ln = b.get("lines") or [0, 0]
            out.append(f"[코드 L{ln[0]}-L{ln[-1]}] {b.get('note') or ''}")
        elif t == "math":
            out.append(f"[수식] {b.get('latex', '')}")
        elif t == "io":
            out.append(f"[입력] {io_rows(b.get('inputs'))}\n[출력] {io_rows(b.get('outputs'))}"
                       + (f"\n[입출력 주의] {b['note']}" if b.get("note") else ""))
        elif t == "tools":
            out.append("[도구] " + "; ".join(f"{i.get('name')}: {i.get('why', '')}" for i in b.get("items") or [] if isinstance(i, dict)))
        elif t == "approach":
            out.append("[풀이 방향] " + " → ".join(str(s) for s in b.get("steps") or []))
        else:
            out.append(f"[{t}] {b.get('text', '')}")
    return "\n".join(out)[:6000]


async def _chat_text(llm: LLM, system: str, user: str, purpose: str, job_id: str, concept_id: str, meta: dict) -> str:
    for _ in range(2):
        res = await llm.chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                             purpose=purpose, max_tokens=settings.max_tokens_chat, temperature=0.5,
                             reasoning="low", priority=PRIORITY_INTERACTIVE, job_id=job_id,
                             concept_id=concept_id, fake_meta=meta)
        text = res.content.strip()
        if "</think>" in text:
            text = text.split("</think>")[-1].strip()
        if text:
            return text
    return "미안해요, 지금은 답을 만들지 못했어요. 잠시 후 다시 물어봐 주세요."


_INLINE = re.compile(r"`([^`\n]+)`")
# 대입(`a = b`, `x += 1`, 키워드 인자 `p=0.5`는 제외), 제어문(`for i in ...`, `return x`), 인자가 있는 호출(`f(x)`; `f()`·`f(...)`는 제외)
_STMT = re.compile(r"[\w\])]\s*(?:[-+*/@%]|//)?=\s(?!=)|[\w\])]\s+(?:[-+*/@%]|//)?=(?!=)"
                   r"|^\s*(?:return\s+\S|for\s+.+\s+in\s|while\s+\S|if\s+.+:)"
                   r"|\w\((?!\s*(?:\.\.\.)?\s*\))[^)]")


def code_leak_lines(text: str) -> int:
    """답변에 드러난 '코드 줄' 수: 코드 블록의 비어 있지 않은 줄 + 문장처럼 보이는 인라인 코드(대입·호출·제어문)."""
    n = 0
    for m in re.finditer(r"```[^\n]*\n?(.*?)```", text, re.S):
        n += len([ln for ln in m.group(1).splitlines() if ln.strip()])
    rest = re.sub(r"```.*?```", " ", text, flags=re.S)
    n += sum(1 for m in _INLINE.finditer(rest) if _STMT.search(m.group(1)))
    return n


ASK_LEAK_LIMIT = 3   # TODO 개념 답변에서 코드 줄이 이만큼 이상이면 다시 생성


async def ask(llm: LLM, src: Source, concept: dict, lesson: dict, question: str, *, job_id: str) -> str:
    todo = concept.get("kind") == "todo"
    system = P.ASK_SYSTEM + ("\n" + P.ASK_TODO_RULE if todo else "")
    user = P.ask_user(concept, lesson_plaintext(lesson), cited_text(src, concept, None), question)
    meta = {"question": question}
    ans = await _chat_text(llm, system, user, "ask", job_id, concept["id"], meta)
    if todo and code_leak_lines(ans) >= ASK_LEAK_LIMIT:
        ans2 = await _chat_text(llm, system, user + "\n\n" + P.ASK_LEAK_RETRY, "ask_retry", job_id, concept["id"], meta)
        ans = ans2 if code_leak_lines(ans2) < code_leak_lines(ans) else ans
        if code_leak_lines(ans) >= ASK_LEAK_LIMIT:   # 그래도 많으면 코드 블록만이라도 지운다
            ans = _nocode(ans)
    return await fix_language(llm, ans, src, job_id=job_id, concept_id=concept["id"])


async def fix_language(llm: LLM, text: str, src: Source, *, job_id: str, concept_id: str) -> str:
    """원문에 없는 한자·가나가 섞이면 짧은 교정 호출로 한국어로 바꾼다(실패하면 원문 유지). Qwen 계열의 '哈哈' 등."""
    allowed = {ch for ln in src.lines for ch in ln if ord(ch) > 0x2FFF}
    if not any(_is_cjk_ideograph(ch) and ch not in allowed for ch in text):
        return text
    res = await call_json(llm, P.LANG_FIX_SYSTEM, P.lang_fix_user([text]), purpose="lang_fix",
                          schema_hint='{"fixed": [str]}', max_tokens=2000, temperature=0.2, reasoning="none",
                          priority=PRIORITY_INTERACTIVE, job_id=job_id, concept_id=concept_id)
    fixed = (res.obj or {}).get("fixed")
    if isinstance(fixed, list) and len(fixed) == 1 and isinstance(fixed[0], str) and fixed[0].strip():
        return fixed[0]
    return text


async def submit_feedback(llm: LLM, src: Source, concept: dict, rubric: dict, text: str, *, job_id: str) -> str:
    return await _chat_text(llm, P.SUBMIT_SYSTEM, P.submit_user(concept, rubric, cited_text(src, concept, rubric), text),
                            "submit", job_id, concept["id"], {"text": text})


HINT_LEVELS = ["방향", "도구", "의사코드"]


def next_hint(concept: dict, bundle: dict, used: int) -> str | None:
    """todo → 생성된 단계별 힌트(과제 해결 모드는 방향/도구/의사코드 라벨). 그 외(또는 힌트 소진) → 루브릭 포인트를 하나씩 공개."""
    hints = bundle.get("hints") or []
    if concept.get("kind") == "todo" and used < len(hints):
        if concept.get("role") == "task" and used < len(HINT_LEVELS):
            return f"[{HINT_LEVELS[used]}] {hints[used]}"
        return hints[used]
    k = used - (len(hints) if concept.get("kind") == "todo" else 0)
    pts = bundle["rubric"]["points"]
    if 0 <= k < len(pts):
        return f"설명에 이 내용을 꼭 넣어 보세요: {pts[k]['text']}"
    return None


# ------------------------------------------------------------------ 구현 점검 (과제 해결 모드)

VERDICTS = {"looks_correct", "needs_work", "incomplete"}
_STATUS = {"ok": "ok", "pass": "ok", "met": "ok", "충족": "ok", "issue": "issue", "fail": "issue", "bug": "issue",
           "문제": "issue", "unknown": "unknown", "n/a": "unknown", "unclear": "unknown", "모름": "unknown"}
_FENCE = re.compile(r"```.*?```", re.S)


def syntax_check(code: str) -> tuple[bool, str]:
    """로컬 문법 검사(실행하지 않음). 함수 본문만 붙여 넣은 경우도 받아 준다."""
    text = textwrap.dedent(code.replace("\t", "    "))
    try:
        ast.parse(text)
        return True, "문법 오류 없음"
    except SyntaxError as e:
        first = e
    except (ValueError, RecursionError, MemoryError) as e:
        return False, f"코드를 해석하지 못했어요: {type(e).__name__}"
    try:
        ast.parse("def _f():\n" + textwrap.indent(text, "    "))
        return True, "문법 오류 없음 (함수 본문으로 해석)"
    except SyntaxError:
        pass
    except (ValueError, RecursionError, MemoryError):
        pass
    return False, f"{first.lineno}번째 줄 근처 문법 오류: {first.msg}"


def _nocode(t: str) -> str:
    return _FENCE.sub("(코드 생략)", t).strip()


async def check_implementation(llm: LLM, src: Source, concept: dict, rubric: dict, code: str, *, job_id: str) -> dict:
    ok, note = syntax_check(code)
    res = await call_json(llm, P.IMPL_CHECK_SYSTEM,
                          P.impl_check_user(concept, rubric, cited_text(src, concept, rubric), code, note),
                          purpose="impl_check", schema_hint='{"items": [...], "issues": [...], "verdict": str, "next_step": str}',
                          max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade,
                          reasoning=settings.reasoning_grade, priority=PRIORITY_INTERACTIVE, job_id=job_id,
                          concept_id=concept["id"], fake_meta={"rubric": rubric, "code": code})
    obj = res.obj or {}
    ids = {p["id"]: p for p in rubric.get("points", [])}
    items = []
    raw_items = obj.get("items") if isinstance(obj.get("items"), list) else []
    for i, it in enumerate(raw_items):
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id") or "")
        if pid.isdigit():
            pid = f"p{pid}"
        if pid not in ids and i < len(ids):
            pid = list(ids)[i]
        if pid in ids and not any(x["id"] == pid for x in items):
            items.append({"id": pid, "category": ids[pid].get("category"), "text": ids[pid]["text"],
                          "status": _STATUS.get(str(it.get("status", "")).lower().strip(), "unknown"),
                          "comment": _nocode(str(it.get("comment") or ""))[:400]})
    for pid, p in ids.items():   # 빠진 항목은 '판단 못 함'
        if not any(x["id"] == pid for x in items):
            items.append({"id": pid, "category": p.get("category"), "text": p["text"], "status": "unknown",
                          "comment": "점검 결과가 없어요."})
    items.sort(key=lambda x: list(ids).index(x["id"]))
    issues = []
    for it in (obj.get("issues") if isinstance(obj.get("issues"), list) else [])[:5]:
        if isinstance(it, dict) and str(it.get("text") or "").strip():
            line = it.get("line")
            issues.append({"line": line if isinstance(line, int) else None, "text": _nocode(str(it["text"]))[:400]})
        elif isinstance(it, str) and it.strip():
            issues.append({"line": None, "text": _nocode(it)[:400]})
    verdict = str(obj.get("verdict") or "").strip()
    if verdict not in VERDICTS:   # 판정이 없거나 이상하면 항목에서 유도
        st = [x["status"] for x in items]
        verdict = "looks_correct" if st and all(x == "ok" for x in st) else "needs_work" if "issue" in st or "ok" in st else "incomplete"
    if not ok and verdict == "looks_correct":
        verdict = "needs_work"
    return {"syntax_ok": ok, "syntax": note, "items": items, "issues": issues, "verdict": verdict,
            "next_step": _nocode(str(obj.get("next_step") or ""))[:300] or None,
            "llm_ok": res.obj is not None}
