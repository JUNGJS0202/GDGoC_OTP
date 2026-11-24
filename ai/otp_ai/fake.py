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
    if meta.get("find_questions"):   # 번호 없는 글 과제: 글 구역 하나를 문제 하나로
        texts = [c for c in meta.get("chunks", []) if c["kind"] == "text"]
        return {"title": (meta.get("filename") or "과제")[:20],
                "concepts": [{"name": "질문", "summary": "글 과제의 질문", "kind": "question", "role": "task",
                              "ranges": [[texts[0]["start"], texts[0]["end"]]], "needs": []}] if texts else []}
    qs = [x for x in meta.get("sites") or [] if x.get("kind") == "question"]
    if qs:   # 2단계: 글 문제마다 task 하나 (마지막 문제는 일부러 빼서 규칙 보충을 시험)
        keep = qs[:-1] if len(qs) > 1 else qs
        return {"title": (meta.get("filename") or "과제")[:20],
                "concepts": [{"name": q["where"], "summary": f"{q['where']} 풀이", "kind": "question", "role": "task",
                              "ranges": [[q["start"], q["end"]]], "needs": []} for q in keep]}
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


def _question_bundle(c: dict) -> dict:
    s, e = c["ranges"][0]
    return {
        "lesson": {"title": c["name"], "blocks": [
            {"type": "requirement", "text": f"{c['name']}이(가) 무엇을 묻는지 조건과 구하는 것을 나눠 봐요."},
            {"type": "tools", "items": [{"name": "핵심 정의", "why": "풀이의 출발점"}]},
            {"type": "approach", "steps": ["조건을 정리한다", "필요한 정의를 떠올린다", "단계별로 적용한다"]},
            {"type": "pitfall", "text": "조건 하나를 빠뜨리기 쉬워요."},
            {"type": "code_ref", "lines": [s, e], "note": "문제 진술"},
        ]},
        "rubric": {"task": f"{c['name']}을(를) 어떻게 풀지 설명해 보세요",
                   "points": [{"category": "requirement", "basis": "source", "text": f"{c['name']}이 묻는 것", "lines": [s, e]},
                              {"category": "concept", "basis": "general", "text": "필요한 정의를 정확히 쓴다"},
                              {"category": "steps", "basis": "source", "text": "조건을 순서대로 적용하는 단계", "lines": [s, e]},
                              {"category": "caution", "basis": "general", "text": "예외가 되는 경우를 따로 확인한다"}],
                   "misconceptions": ["정의를 거꾸로 적용함"]},
        "hints": ["무엇을 구하라는지부터 한 문장으로 적어 보세요.", "이 문제에 필요한 정의의 이름을 떠올려 보세요.",
                  "조건 정리 → 정의 적용 → 확인 순서로 생각해 보세요."],
    }


def _data_bundle(c: dict) -> dict:
    """B단계: 데이터 분석 유형 가짜 번들 (requirement → tools → approach → pitfall, 범주 method·assumption·interpret·limit)."""
    s, e = c["ranges"][0]
    return {
        "lesson": {"title": c["name"], "blocks": [
            {"type": "requirement", "text": f"{c['name']}: 어떤 변수 사이의 관계를 보는지 정리해 봐요."},
            {"type": "tools", "items": [{"name": "단순 선형 회귀", "why": "한 변수로 다른 변수를 예측할 때"}]},
            {"type": "approach", "steps": ["결측·이상값을 확인한다", "회귀를 적합한다", "잔차로 가정을 확인한다", "계수의 뜻을 해석한다"]},
            {"type": "pitfall", "text": "상관이나 회귀 계수를 인과로 읽기 쉬워요."},
            {"type": "code_ref", "lines": [s, e], "note": "문항"},
        ]},
        "rubric": {"task": f"{c['name']}을(를) 어떻게 분석하고 해석할지 설명해 보세요",
                   "points": [{"category": "method", "basis": "source", "text": "알맞은 분석 방법과 변수를 고른다", "lines": [s, e]},
                              {"category": "assumption", "basis": "general", "text": "선형성·잔차 가정을 확인한다"},
                              {"category": "interpret", "basis": "general", "text": "기울기의 부호와 단위를 해석한다"},
                              {"category": "limit", "basis": "general", "text": "관계가 인과를 뜻하지 않음을 밝힌다"}],
                   "misconceptions": ["상관을 인과로 해석"]},
        "hints": ["무엇으로 무엇을 예측하는 문항인지 적어 보세요.", "두 수 변수의 관계면 회귀를 생각해 보세요.",
                  "데이터 확인 → 적합 → 가정 확인 → 해석 순서로 해 보세요."],
    }


def _proof_bundle(c: dict) -> dict:
    """A단계: 증명 유형 가짜 번들 (requirement → tools → strategy → goals → pitfall, 범주 setup·steps·completeness·conclusion)."""
    s, e = c["ranges"][0]
    return {
        "lesson": {"title": c["name"], "blocks": [
            {"type": "requirement", "text": f"{c['name']}: 가정과 보여야 할 결론을 나눠 봐요."},
            {"type": "tools", "items": [{"name": "쓰는 정의", "why": "가정을 식으로 옮길 때"}]},
            {"type": "strategy", "text": "자연수 전체에 대한 명제라 수학적 귀납법이 자연스러워요."},
            {"type": "goals", "steps": ["기저 사례가 성립함", "P(k)를 가정하면 P(k+1)이 성립함"]},
            {"type": "pitfall", "text": "기저 사례를 빠뜨리기 쉬워요."},
            {"type": "code_ref", "lines": [s, e], "note": "명제"},
        ]},
        "rubric": {"task": f"{c['name']}을(를) 어떻게 증명할지 설명해 보세요",
                   "points": [{"category": "setup", "basis": "source", "text": "보일 명제와 증명법을 밝힌다", "lines": [s, e]},
                              {"category": "steps", "basis": "general", "text": "귀납 가정을 써서 다음 경우로 넘어간다"},
                              {"category": "completeness", "basis": "general", "text": "기저 사례를 확인한다 (없으면 귀납이 시작되지 않음)"},
                              {"category": "conclusion", "basis": "general", "text": "모든 자연수에서 성립함을 결론짓는다"}],
                   "misconceptions": ["결론을 가정으로 씀"]},
        "hints": ["무엇을 보여야 하는지 한 문장으로 적어 보세요.", "자연수 전체에 대한 명제면 귀납법을 생각해 보세요.",
                  "기저 사례 → 귀납 가정 → 다음 경우 순서로 보여야 해요."],
    }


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
    if base == "bundle_request":   # v3-0: 학생 요청 재생성 → 짧고 다른 레슨, 다른 힌트 (루브릭은 같음)
        raw = fake_handler("bundle", messages, {**meta, "attempt": 2})
        b = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
        refs = [x for x in b["lesson"]["blocks"] if x.get("type") == "code_ref"][:1]
        b["lesson"]["blocks"] = [{"type": "explain", "text": f"{meta['concept']['name']}: 짧게 다시 봐요."}] + refs
        b["hints"] = [f"다시 만든 힌트 {i}: 원문의 해당 줄을 먼저 보세요." for i in range(1, 4)]
        b["rubric"]["points"][1]["text"] += " (다시 만든 기준)"   # 루브릭을 다시 만들 때만 반영됨 (남기면 검증이 이전 것을 씀)
        return json.dumps(b, ensure_ascii=False)
    if base == "claim_extract":   # v3-0b: 걷어 낸 학생 글을 그대로 주장 하나로 ([rubric]·[hints]로 자리)
        note, parts = meta.get("note") or "", meta.get("parts") or ("lesson",)
        part = "rubric" if "[rubric]" in note else "hints" if "[hints]" in note else parts[0]
        return json.dumps({"claims": [{"part": part, "target": "", "claim": note}]}, ensure_ascii=False)
    if base == "adjudicate":   # v3-0b: 학생 쪽 진술에 [confirm]·[correct]·[overturn]이면 학생 쪽, [minor]면 both, [unclear]면 unclear
        lines = [x for x in meta.get("lines") or [] if len(x.strip()) >= 6]
        ans = [x for x in meta.get("answer_lines") or [] if len(x.strip()) >= 6]
        out = []
        for it in meta["issues"]:
            st = it.get("student")
            text = (it["s1"] if st == "1" else it["s2"]) if st else ""
            # 학생 쪽·자료 쪽 참거짓을 따로
            if any(m in text for m in ("[confirm]", "[correct]", "[overturn]")):
                ts, tm = "true", "false"
            elif "[minor]" in text:
                ts, tm = "partial", "false"
            elif "[unclear]" in text:
                ts, tm = "unclear", "unclear"
            else:
                ts, tm = "false", "true"
            if it["mode"] == "pair":
                d = {"s" + st: ts, "s" + ("2" if st == "1" else "1"): tm}
            else:
                d = {"s1": ts if st else "true"}
            ev = [{"ref": "L1", "quote": lines[0].strip()[:12]}] if lines else [{"ref": "general", "quote": "가짜 근거"}]
            if it.get("need") == "answer" and ans:
                ev.append({"ref": "A1", "quote": ans[0].strip()[:12]})
            if it.get("need") == "problem" and lines:
                ev.append({"ref": "L1", "quote": lines[0].strip()[:12]})
            out.append({"id": it["id"], "evidence": ev, **d, "correct": "가짜 맞는 내용", "why": "가짜 판정 이유"})
        return json.dumps({"issues": out}, ensure_ascii=False)
    if base == "review":   # v3-0b: 확정된 판정대로 다시 쓴 답
        v = meta.get("verdict")
        return json.dumps({"answer": {"corrected": "고친 답이에요. (가짜)", "clarified": "더 쉽게 다시 쓴 답이에요. (가짜)"}.get(v, "첫 답이 맞아요. (가짜)"),
                           "changed": ["가짜 수정"] if v == "corrected" else []}, ensure_ascii=False)
    if base == "verify_code":   # v3-1: 문제 글의 첫 두 수를 곱하는 검산 (두 번 모두 같은 값)
        import re as _re
        nums = [float(x) for x in _re.findall(r"\d+(?:\.\d+)?", meta.get("problem") or "")][:2] or [1.0, 1.0]
        val = nums[0] * (nums[1] if len(nums) > 1 else 1.0)
        code = f"import json\nx = {nums[0]!r}\ny = {nums[1] if len(nums) > 1 else 1.0!r}\njson.dumps({{'answer': x * y}})"
        return json.dumps({"none": False, "labels": {"answer": "최종 값"}, "code": code}, ensure_ascii=False)
    if base == "calc_extract":   # v3-1: 학생 글의 마지막 수
        import re as _re
        ns = _re.findall(r"-?\d+(?:\.\d+)?", meta.get("text") or "")
        return json.dumps({"values": {k: ns[-1:] for k in meta.get("labels") or []}}, ensure_ascii=False)
    if base == "ocr":   # 4단계: 페이지 받아쓰기 (글 과제처럼 문제 두 개)
        return "```\n가짜 받아쓰기 과제\n\n문제 1\n첫째 문제를 설명하세요.\n\n문제 2\n둘째 문제를 풀어 보세요.\n```"
    if base == "ocr_orient":   # v2-1: 방향 격자 → 1번 칸(그대로)
        return "1"
    if base == "ocr_figure":
        return "$ python3 run.py\nResult: 42\n[그림 설명] 터미널에서 프로그램을 실행한 화면"
    if base == "extract" and meta.get("scope") == "solve":
        return json.dumps(_solve_concepts(meta), ensure_ascii=False)
    if base == "impl_check":
        code = meta.get("code") or ""
        st = "ok" if "return" in code else "issue"
        return json.dumps({"items": [{"id": p["id"], "status": st, "comment": "가짜 점검"} for p in meta["rubric"]["points"]],
                           "issues": [] if st == "ok" else [{"line": 1, "text": "반환값이 없어요."}],
                           "verdict": "looks_correct" if st == "ok" else "needs_work", "next_step": "다음 TODO로 넘어가세요."},
                          ensure_ascii=False)
    if base == "submission_check":   # v2-0-4: 글 답안 점검 (답안이 40자 넘으면 ok)
        st = "ok" if len(meta.get("text") or "") > 40 else "issue"
        return json.dumps({"items": [{"id": p["id"], "status": st, "comment": "가짜 점검"} for p in meta["rubric"]["points"]],
                           "issues": [] if st == "ok" else [{"quote": None, "text": "설명이 너무 짧아요.", "type": "logic"}],
                           "steps": [] if st == "ok" or meta.get("genre") != "proof" else [{"n": 1, "status": "gap", "comment": "근거가 없어요."}],
                           "verdict": "looks_correct" if st == "ok" else "needs_work", "next_step": "다음 문제로 넘어가세요."},
                          ensure_ascii=False)
    if base in ("bundle", "bundle_regen", "bundle_request") and meta.get("mode") == "task":
        if meta["concept"].get("genre") == "proof":
            return json.dumps(_proof_bundle(meta["concept"]), ensure_ascii=False)
        cats = {"lab": ("structure", "result", "error", "conclusion"), "reading": ("claim", "evidence", "accuracy", "evaluation"),
                "case": ("issue", "rule", "application", "conclusion"), "design": ("requirement", "structure", "constraint", "rationale"),
                "proposal": ("coverage", "evidence", "feasibility", "clarity")}   # B·C·D단계: 유형별 범주 (레슨 모양은 데이터 분석과 같음)
        if meta["concept"].get("genre") in ("data",) + tuple(cats):
            b = _data_bundle(meta["concept"])
            s0, e0 = meta["concept"]["ranges"][0]
            for pt, cat in zip(b["rubric"]["points"], cats.get(meta["concept"].get("genre"), ())):
                pt["category"] = cat
                pt.update({"basis": "source", "lines": [s0, e0]})   # 읽기는 근거 줄이 있는 포인트가 필요
            return json.dumps(b, ensure_ascii=False)
        if meta["concept"].get("kind") == "question":
            return json.dumps(_question_bundle(meta["concept"]), ensure_ascii=False)
        return json.dumps(_task_bundle(meta["concept"]), ensure_ascii=False)
    if base in ("bundle", "bundle_regen", "bundle_request") and meta.get("mode") == "prereq":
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
    if base in ("bundle", "bundle_regen", "bundle_request"):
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
