"""가짜 LLM (OTP_LLM_PROVIDER=fake). 테스트·UI 확인용. 원문 청크를 보고 그럴듯한 JSON을 만든다."""
from __future__ import annotations

import json
import re

_STOP = re.compile(r"[^\w가-힣]+")


def _concepts_from_chunks(meta: dict) -> list[dict]:
    s0, e0 = meta.get("part") or (1, meta.get("n_lines", 1))
    lines = meta.get("lines") or []
    out = []
    for c in meta.get("chunks", []):
        if c["end"] < s0 or c["start"] > e0 or c["kind"] in ("module", "markdown"):
            continue
        body = "\n".join(lines[c["start"] - 1:c["end"]])
        kind = "todo" if re.search(r"TODO|NotImplementedError|\bpass\b|\.\.\.", body) else "done"
        out.append({"name": c["name"], "summary": f"{c['name']}의 동작", "kind": kind,
                    "ranges": [[c["start"], c["end"]]]})
    if not out and meta.get("chunks"):
        c = meta["chunks"][0]
        out.append({"name": "전체 흐름", "summary": "코드 전체의 흐름", "kind": "done",
                    "ranges": [[c["start"], meta["chunks"][-1]["end"]]]})
    return out[:30]


def _solve_concepts(meta: dict) -> dict:
    """과제 해결 모드: todo 청크 → task. 첫 done 청크 하나를 선행 개념으로 붙임. 마지막 TODO는 일부러 빼서 규칙 보충을 시험."""
    cs = _concepts_from_chunks(meta)
    tasks = [c for c in cs if c["kind"] == "todo"]
    if not tasks:
        return {"title": "과제", "concepts": [], "no_todo": True}
    prereq = next((c for c in cs if c["kind"] == "done"), None)
    out = []
    if prereq:
        out.append({**prereq, "role": "prereq", "needs": []})
    for i, t in enumerate(tasks[:-1] if len(tasks) > 1 else tasks):
        out.append({**t, "role": "task", "needs": [prereq["name"]] if prereq and i == 0 else []})
    return {"title": (meta.get("filename") or "과제")[:20], "concepts": out}


def _task_bundle(c: dict) -> dict:
    s, e = c["ranges"][0]
    return {
        "lesson": {"title": c["name"], "blocks": [
            {"type": "requirement", "text": f"`{c['name']}`에서 요구하는 동작을 구현해요."},
            {"type": "io", "inputs": [{"name": "x", "type": "np.ndarray", "shape": "(N, D)", "desc": "입력"}],
             "outputs": [{"name": "out", "type": "np.ndarray", "shape": "(N, D)", "desc": "출력"}]},
            {"type": "tools", "items": [{"name": "np.maximum", "why": "원소별 최댓값"}]},
            {"type": "approach", "steps": ["입력 형상을 확인한다", "핵심 연산을 적용한다", "결과를 반환한다"]},
            {"type": "pitfall", "text": "형상(shape)을 꼭 확인하세요."},
            {"type": "code_ref", "lines": [s, e], "note": "TODO 위치"},
        ]},
        "rubric": {"task": f"`{c['name']}`를 어떻게 구현할지 설명해 보세요",
                   "points": [{"category": "requirement", "text": f"{c['name']}의 요구사항", "lines": [s, e]},
                              {"category": "io", "text": f"{c['name']}의 입력과 출력 형상", "lines": [s, e]},
                              {"category": "steps", "text": f"{c['name']}의 핵심 계산 단계", "lines": [s, e]},
                              {"category": "caution", "text": f"{c['name']}에서 주의할 경계 조건", "lines": [s, e]}],
                   "misconceptions": ["형상을 무시해도 된다고 생각함"]},
        "hints": ["입력 형상부터 적어 보세요.", "원소별 연산 함수를 떠올려 보세요.", "형상 확인 → 연산 → 반환 순서로 생각해 보세요."],
    }


def fake_handler(purpose: str, messages: list[dict], meta: dict) -> str:
    base = purpose.split(":")[0]
    if base == "extract" and meta.get("scope") == "solve":
        return json.dumps(_solve_concepts(meta), ensure_ascii=False)
    if base == "impl_check":
        code = meta.get("code") or ""
        st = "ok" if "return" in code else "issue"
        return json.dumps({"items": [{"id": p["id"], "status": st, "comment": "가짜 점검"} for p in meta["rubric"]["points"]],
                           "issues": [] if st == "ok" else [{"line": 1, "text": "반환값이 없어요."}],
                           "verdict": "looks_correct" if st == "ok" else "needs_work", "next_step": "다음 TODO로 넘어가세요."},
                          ensure_ascii=False)
    if base in ("bundle", "bundle_regen") and meta.get("mode") == "task":
        return json.dumps(_task_bundle(meta["concept"]), ensure_ascii=False)
    if base in ("bundle", "bundle_regen") and meta.get("mode") == "prereq":
        c = meta["concept"]
        s, e = c["ranges"][0]
        return json.dumps({"lesson": {"title": c["name"], "blocks": [
            {"type": "explain", "text": f"`{c['name']}`는 이미 구현된 코드예요."},
            {"type": "link", "text": "다음 TODO에서 이 함수를 써요."}, {"type": "code_ref", "lines": [s, e]}]},
            "rubric": {"task": f"`{c['name']}`가 TODO에서 어떻게 쓰이는지 설명해 보세요",
                       "points": [{"text": f"{c['name']}가 하는 일", "lines": [s, e]},
                                  {"text": f"{c['name']}가 쓰이는 곳", "lines": [s, e]}]}, "hints": []}, ensure_ascii=False)
    if base == "extract":
        return json.dumps({"title": (meta.get("filename") or "과제")[:20], "concepts": _concepts_from_chunks(meta)},
                          ensure_ascii=False)
    if base == "extract_merge":
        return json.dumps({"title": "과제", "concepts": meta.get("candidates", [])}, ensure_ascii=False)
    if base in ("bundle", "bundle_regen"):
        c = meta["concept"]
        s, e = c["ranges"][0]
        mid = (s + e) // 2
        if meta.get("attempt") == 1 and c["id"] == "c2":  # 재생성 경로를 시험하기 위해 c2 첫 시도는 일부러 반려
            return '{"lesson": {"blocks": []}, "rubric": {"task": "x", "points": []}}'
        return "```json\n" + json.dumps({
            "lesson": {"title": c["name"], "blocks": [
                {"type": "explain", "text": f"**{c['name']}**은(는) {c['summary']}을 담당해요. 아래 코드를 함께 봐요."},
                {"type": "code_ref", "lines": [s, e], "note": "이 개념의 핵심 코드"},
                {"type": "math", "latex": "\\frac{\\partial L}{\\partial W} = X^\\top \\delta"},
                {"type": "pitfall", "text": "형상(shape)을 꼭 확인하세요."},
                {"type": "check", "text": "입력이 비어 있으면 어떻게 될까요?"},
                {"type": "diagram", "text": "모르는 블록 타입 → 흡수 시험"},
            ]},
            "rubric": {"task": f"`{c['name']}`이 하는 일을 설명해 보세요",
                       "points": [{"text": f"{c['name']}의 입력과 출력", "lines": [s, mid]},
                                  {"text": f"{c['name']}의 핵심 계산 과정", "lines": [mid, e]},
                                  {"text": f"{c['name']}에서 주의할 경계 조건", "lines": [s, e]}],
                       "misconceptions": ["형상을 무시해도 된다고 생각함"]},
            "hints": ["입력 형상부터 적어 보세요.", "핵심 연산 한 줄을 먼저 떠올려 보세요."],
        }, ensure_ascii=False) + "\n```"
    if base in ("grade1", "grade2"):
        rubric = meta["rubric"]
        text = (meta.get("explanation") or "") + " " + (meta.get("answer") or "")
        words = {w for w in _STOP.split(text.lower()) if len(w) > 1}
        pts = []
        for p in rubric["points"]:
            pw = {w for w in _STOP.split(p["text"].lower()) if len(w) > 1}
            hit = len(pw & words) / max(1, len(pw))
            res = "met" if hit >= 0.6 else "partial" if hit >= 0.25 else "missing"
            if len(text.strip()) < 5:
                res = "missing"
            pts.append({"id": p["id"], "result": res, "reason": f"단어 겹침 {hit:.0%} (가짜 채점기)"})
        return json.dumps({"points": pts, "misconceptions_hit": []}, ensure_ascii=False)
    if base == "followup":
        return json.dumps({"question": "그럼 그 부분은 왜 그렇게 해야 하는 거야?"}, ensure_ascii=False)
    if base == "ask":
        return f"좋은 질문이에요! (가짜 LLM 답변) 질문: {meta.get('question', '')[:80]}"
    if base == "submit":
        return "제출해 줘서 고마워요. (가짜 LLM 피드백) 형상과 경계 조건을 한 번 더 확인해 보세요."
    if base == "lang_fix":
        texts = json.loads(messages[-1]["content"])["texts"]
        return json.dumps({"fixed": [re.sub(r"[\u4e00-\u9fff]+", "갑자기", t) for t in texts]}, ensure_ascii=False)
    if base == "to_json":
        return "{}"
    return "{}"
