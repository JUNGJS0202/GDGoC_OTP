"""[6] 1차 채점 · [7] 추가 질문 · [8] 2차 채점 · 레슨 중 질문 · 제출 피드백 · 힌트."""
from __future__ import annotations

import ast
import builtins
import re
import textwrap

from .config import CORE_SHARE, HINT_PENALTY, PASS_THRESHOLD, settings
from .ingest import langs as LG
from .ingest.source import Source
from .llm import LLM, PRIORITY_INTERACTIVE
from . import prompts as P
from .genres import genre_of
from .generate import call_json, estimate_tokens
from .validate import _INLINE, _STMT, CATEGORY_LABEL, _is_cjk_ideograph, code_leak_lines, normalize_grade  # noqa: F401

SCORE = {"met": 1.0, "partial": 0.5, "missing": 0.0}
GRADE_SCHEMA = '{"points": [{"id": "p1", "result": "met|partial|missing", "reason": str}], "misconceptions_hit": [str]}'


class GradeError(Exception):
    pass


async def _rag(llm: LLM, src: Source, concept: dict, query: str, budget: int) -> tuple[int, list[tuple[int, int]] | None]:
    """v3-3: 질문 답·점검의 원문 맥락에 넣을 검색 조각 → cited_text(budget, extra) 인자. 검색을 안 쓰면 (6000, None) — 요청 그대로."""
    from .generate import retrieve_context
    r = await retrieve_context(llm, src, concept, budget=budget, query=query)
    if r is None or not r.pieces:
        return 6000, None
    return 6000 + budget, r.ranges()


def cited_text(src: Source, concept: dict, rubric: dict | None, budget: int = 6000, extra: list[tuple[int, int]] | None = None) -> str:
    """개념 범위 + 루브릭 근거 줄 (+ v3-3 검색 조각 extra) 를 줄 번호와 함께. budget 토큰까지."""
    ranges = [tuple(r) for r in concept["ranges"]] + [tuple(r) for r in extra or []]
    if rubric:
        ranges += [tuple(p["lines"]) for p in rubric.get("points", [])]
    if genre_of(concept).name in ("reading", "case"):   # C단계: 요약·비평·사례는 원문 글 전체와 대조해야 함 (루브릭 줄만 주면 '원문에 없다' 오판)
        ranges += [(d.start, d.end) for d in src.documents if d.kind == "text"]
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


def base_score(points: list[dict], core_share: float = CORE_SHARE) -> float:
    """힌트 감점 전 점수 0~100. 핵심(core) 포인트 묶음이 core_share, 디테일 묶음이 나머지를 가져가고 묶음 안에서는 평균.
    한쪽 묶음이 비었거나 core 표시가 없는 예전 루브릭이면 전체 평균(동등 배점)."""
    if not points:
        return 0.0
    def mean(ps):
        return sum(SCORE[p["result"]] for p in ps) / len(ps)
    core = [p for p in points if p.get("core")]
    rest = [p for p in points if not p.get("core")]
    if not core or not rest:
        return 100.0 * mean(points)
    return 100.0 * (core_share * mean(core) + (1 - core_share) * mean(rest))


def compute_score(points: list[dict], hints_used: int) -> float:
    if not points:
        return 0.0
    return max(0.0, round(base_score(points) - HINT_PENALTY * hints_used, 1))


def passed(score: float, goal: str) -> bool:
    return score >= PASS_THRESHOLD.get(goal, 70)


async def grade(llm: LLM, src: Source, concept: dict, rubric: dict, goal: str, explanation: str, *,
                job_id: str, followup: dict | None = None, answer: str | None = None) -> tuple[list[dict], list[str], list[str]]:
    """→ (포인트별 결과 [{id, result, reason}], 흡수 내역, 오해)."""
    user = P.grade_user(concept, rubric, cited_text(src, concept, rubric), goal, explanation, followup, answer,
                        plan=concept.get("role") == "task")
    last = None
    for attempt in (1, 2):
        res = await call_json(llm, P.with_docs(P.with_lang(P.GRADE_SYSTEM, src.lang), src), user, purpose="grade2" if followup else "grade1",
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
    """추가 질문할 포인트: 핵심(core)의 빠짐 → 핵심의 부분 → 디테일의 빠짐 → 디테일의 부분 순."""
    for core in (True, False):
        for want in ("missing", "partial"):
            for p in points:
                if bool(p.get("core")) == core and p["result"] == want:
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
        elif t == "goals":
            out.append("[보여야 할 것] " + " → ".join(str(s) for s in b.get("steps") or []))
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


# 코드 유출 판정(_INLINE, _STMT, code_leak_lines)은 힌트 검증에도 쓰므로 validate.py에 있다.


ASK_LEAK_LIMIT = 3   # TODO 개념 답변에서 코드 줄이 이만큼 이상이면 다시 생성


async def ask(llm: LLM, src: Source, concept: dict, lesson: dict, question: str, *, job_id: str) -> str:
    g = genre_of(concept)
    task_like = concept.get("kind") in ("todo", "question")   # 이해용 개념(done·theory)은 규칙 없이
    rule = "\n" + getattr(P, g.ask_rule) if task_like and g.ask_rule else ""
    todo = task_like and g.ask_code_leak
    system = P.with_docs(P.with_lang(P.ASK_SYSTEM + rule, src.lang), src)
    rag = await _rag(llm, src, concept, f"{question}\n{concept.get('name', '')}", settings.retrieve_budget_qa)   # v3-3
    user = P.ask_user(concept, lesson_plaintext(lesson), cited_text(src, concept, None, *rag), question)
    meta = {"question": question}
    ans = await _chat_text(llm, system, user, "ask", job_id, concept["id"], meta)
    if todo and code_leak_lines(ans) >= ASK_LEAK_LIMIT:
        ans2 = await _chat_text(llm, system, user + "\n\n" + P.ASK_LEAK_RETRY, "ask_retry", job_id, concept["id"], meta)
        ans = ans2 if code_leak_lines(ans2) < code_leak_lines(ans) else ans
        if code_leak_lines(ans) >= ASK_LEAK_LIMIT:   # 그래도 많으면 코드 블록만이라도 지운다
            ans = _nocode(ans)
    if g.name == "language":   # 일본어·중국어 과제는 예문의 한자·가나를 고치지 않는다
        from .checkers import _problem_text
        from .genres import target_lang
        if target_lang(_problem_text(src, concept)) in ("ja", "zh"):
            return ans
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
    return await _chat_text(llm, P.with_lang(P.SUBMIT_SYSTEM, src.lang), P.submit_user(concept, rubric, cited_text(src, concept, rubric), text),
                            "submit", job_id, concept["id"], {"text": text})


HINT_LEVELS = ["방향", "도구", "의사코드"]           # 호환용 (genres.GENRES["code"].hint_levels)
HINT_LEVELS_Q = ["방향", "개념", "풀이 단계"]        # 호환용 (genres.GENRES["question"].hint_levels)


def hint_levels(concept: dict) -> list[str]:
    return list(genre_of(concept).hint_levels)


def next_hint(concept: dict, bundle: dict, used: int) -> str | None:
    """todo → 생성된 단계별 힌트(과제 해결 모드는 방향/도구/의사코드 라벨). 그 외(또는 힌트 소진) → 루브릭 포인트를 하나씩 공개."""
    hints = bundle.get("hints") or []
    staged = concept.get("kind") in ("todo", "question")
    if staged and used < len(hints):
        levels = hint_levels(concept)
        if concept.get("role") == "task" and used < len(levels):
            return f"[{levels[used]}] {hints[used]}"
        return hints[used]
    k = used - (len(hints) if staged else 0)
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


_IMPORT_LINE = re.compile(r"^\s*(import\s+[\w.]|from\s+[\w.]+\s+import\s)")
_BUILTINS = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__builtins__", "__spec__", "__class__",
                                  "get_ipython", "display", "In", "Out", "_"}   # 노트북 전역


def _parse_py(text: str) -> ast.AST | None:
    """파이썬 조각을 파싱. 함수 본문만 있는 경우 함수로 감싸 다시 본다."""
    text = textwrap.dedent(text.replace("\t", "    "))
    for t in (text, "def _f():\n" + textwrap.indent(text, "    ")):
        try:
            return ast.parse(t)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
    return None


def _bound_names(tree: ast.AST) -> tuple[set[str], bool]:
    """조각 안에서 정의·대입·import된 이름 (범위는 구분하지 않음). 두 번째 값: star import가 있는지."""
    out: set[str] = set()
    star = False
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            out.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                if a.name == "*":
                    star = True
                else:
                    out.add(a.asname or a.name.split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            out.update(n.names)
        elif isinstance(n, ast.MatchAs) and n.name:
            out.add(n.name)
        elif isinstance(n, ast.MatchStar) and n.name:
            out.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            out.add(n.rest)
    return out, star


def _source_trees(src: Source) -> list[ast.AST]:
    trees = []
    for s, e in src.code_blocks():
        t = _parse_py(src.text(s, e))
        if t is not None:
            trees.append(t)
    return trees


def file_imports(src: Source) -> list[str]:
    """원문 코드 구역의 import 문 (파이썬은 ast로, 파싱 못 한 구역은 줄 패턴으로). 중복 제거, 최대 40개.
    다른 언어는 import/#include/use 줄 (langs.file_imports)."""
    out: list[str] = []
    for s, e in src.code_blocks():
        lang = src.lang_at(s)
        if lang != "python":
            out += [x for x in LG.file_imports(lang, src.lines, s, e) if x not in out]
            continue
        t = _parse_py(src.text(s, e))
        if t is not None:
            found = [ast.unparse(n) for n in ast.walk(t) if isinstance(n, (ast.Import, ast.ImportFrom))]
        else:
            found = [src.lines[i - 1].strip() for i in range(s, e + 1) if _IMPORT_LINE.match(src.lines[i - 1])]
        out += [x for x in found if x not in out]
    return out[:40]


def match_files(src: Source, concept: dict, files: list[tuple[str, str]]) -> dict:
    """v3-2: 학생이 폴더로 낸 파일들을 원문 문서와 짝짓는다 (같은 경로, 아니면 이름이 하나뿐인 같은 이름).
    → {"main": (경로, 글) | None — 개념(TODO)이 있는 파일, "changed": [(경로, 글)] — 원문에 있는 다른 파일,
       "new": [(경로, 글)] — 원문에 없는 새 파일, "files": [{path, status: todo|changed|new}]}"""
    d0 = src.document_of(concept["ranges"][0][0]) if concept.get("ranges") else None
    names: dict[str, list] = {}
    for d in src.documents:
        names.setdefault(d.name, []).append(d)
    out = {"main": None, "changed": [], "new": [], "files": []}
    for path, text in files:
        base = path.replace("\\", "/").split("/")[-1]
        hit = next((d for d in src.documents if d.path and (d.path == path or d.path.endswith("/" + path) or path.endswith("/" + d.path))), None)
        if hit is None and len(names.get(base, [])) == 1:
            hit = names[base][0]
        if hit is not None and d0 is not None and hit.id == d0.id and out["main"] is None:
            out["main"] = (path, text)
            out["files"].append({"path": path, "status": "todo"})
        elif hit is not None:
            out["changed"].append((path, text))
            out["files"].append({"path": path, "status": "changed"})
        else:
            out["new"].append((path, text))
            out["files"].append({"path": path, "status": "new"})
    return out


EXTRA_FILES_TOKENS = 8000   # 점검에 함께 보내는 다른 파일(새 파일·바꾼 파일) 글의 최대 토큰


def extra_files_text(m: dict) -> str | None:
    from .generate import estimate_tokens
    blocks, used = [], 0
    for tag, group in (("새 파일", m["new"]), ("원문에 있는 파일(학생이 고침)", m["changed"])):
        for path, text in group:
            t = f"# === {path} ({tag}) ===\n{text}"
            k = estimate_tokens(t)
            if used + k > EXTRA_FILES_TOKENS:
                blocks.append(f"# === {path} ({tag}) === (길어서 뺌)")
                continue
            blocks.append(t)
            used += k
    return "\n\n".join(blocks) or None


def import_check(src: Source, code: str, extra_codes: list[str] | None = None) -> dict:
    """제출 코드가 쓰는 이름이 원문 파일(같은 파일 안에 들어간다고 가정)이나 제출 코드에 정의·import돼 있는지 본다.
    실행하지 않는 정적 검사라 범위(scope)는 구분하지 않는다. 확실히 없는 이름만 undefined로 낸다."""
    imports = file_imports(src)
    if src.lang != "python":   # 다른 언어는 이름 검사를 하지 않고, 원문 import만 AI에게 함께 보낸다
        return {"checked": False, "file_imports": imports, "used_imports": [], "undefined": [],
                "note": f"{LG.label(src.lang)}는 이름 검사를 하지 않아요 (원문의 import는 AI 점검에 함께 보내요)."}
    st = _parse_py(code)
    if st is None:
        return {"checked": False, "file_imports": imports, "used_imports": [], "undefined": [], "note": "문법 오류로 이름 검사를 건너뛰었어요."}
    mine, star1 = _bound_names(st)
    known, star2 = set(mine), False
    for ex in extra_codes or []:   # v3-2: 학생이 함께 낸 다른 파일(새 파일)에 정의한 이름
        t = _parse_py(ex)
        if t is not None:
            known |= _bound_names(t)[0]
            known |= {n.name for n in ast.walk(t) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    for t in _source_trees(src):
        b, sflag = _bound_names(t)
        known |= b
        star2 = star2 or sflag
    loads = [n.id for n in ast.walk(st) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)]
    used = list(dict.fromkeys(loads))
    if star1 or star2:
        return {"checked": False, "file_imports": imports, "used_imports": [], "undefined": [],
                "note": "`import *`가 있어 이름 검사를 건너뛰었어요."}
    undefined = [n for n in used if n not in known and n not in _BUILTINS]
    # 원문 import 중 제출 코드가 실제로 쓰는 것 (제출 코드가 스스로 import한 이름은 제외)
    file_bound = {}
    for line in imports:
        t = _parse_py(line)
        if t is not None:
            for n in _bound_names(t)[0]:
                file_bound.setdefault(n, line)
    used_imports = list(dict.fromkeys(file_bound[n] for n in used if n in file_bound and n not in mine))
    return {"checked": True, "file_imports": imports, "used_imports": used_imports, "undefined": undefined[:10], "note": None}


def import_note(chk: dict) -> str:
    if not chk["checked"]:
        return chk["note"] or "이름 검사를 하지 않았어요."
    if chk["undefined"]:
        return "정의·import되지 않은 이름: " + ", ".join(chk["undefined"]) + " (원문 파일과 제출 코드 어디에도 없음)"
    return "제출 코드가 쓰는 이름은 모두 원문 파일이나 제출 코드에 정의·import돼 있음"


def _nocode(t: str) -> str:
    return _FENCE.sub("(코드 생략)", t).strip()


_FENCE_LANG = re.compile(r"^```\s*([A-Za-z0-9+#]+)")
_CODE_HEAD = re.compile(r"^Code\s*\(([^)]+)\)", re.I)
_LANG_ALIAS = {"cpp": "cpp", "c++": "cpp", "cxx": "cpp", "cc": "cpp", "c": "c", "java": "java", "python": "python",
               "python3": "python", "py": "python", "js": "javascript", "javascript": "javascript", "ts": "typescript",
               "typescript": "typescript", "go": "go", "golang": "go", "rust": "rust", "rs": "rust"}


def _syntax(lang: str, code: str) -> tuple[bool | None, str]:
    return syntax_check(code) if lang == "python" else LG.syntax_check(lang, code)


# 다른 언어로 낸 코드 알아보기: 그 언어로 문법 오류 없이 읽히고, 그 언어에만 있는 문법이 보일 때만 (깐깐하게)
_ONLY_MARKS = {
    "python": re.compile(r"^\s*def \w+\(.*\)\s*(->\s*[\w\[\], .]+)?:\s*$|^\s*elif\b|^\s*(for|while|if|with|try|except|else|class)\b[^{;]*:\s*$", re.M),
    "go": re.compile(r"^\s*func\b|:=|^\s*package\s+\w+", re.M),
    "rust": re.compile(r"^\s*(pub\s+)?fn\s+\w+|\blet\s+mut\b|\bimpl\b|->\s*\w+\s*\{", re.M),
    "java": re.compile(r"\b(public|private|protected)\s+(static\s+)?[\w<>\[\]]+\s+\w+\s*\(|System\.out\.|\bnew\s+\w+(<[^>]*>)?\s*\("),
    "javascript": re.compile(r"\bfunction\s+\w+\s*\(|=>|\b(const|let)\s+\w+\s*=|console\.log"),
    "typescript": re.compile(r":\s*(number|string|boolean)\b|\binterface\s+\w+|\bfunction\s+\w+\s*\([^)]*:\s*\w+"),
    "c": re.compile(r"#\s*include\s*<\w+\.h>|\bprintf\s*\(|\bmalloc\s*\("),
    "cpp": re.compile(r"\bstd::|#\s*include\s*<\w+>|\btemplate\s*<|\bcout\s*<<|\bclass\s+\w+\s*\{|\bauto\b|&\s*\w+\s*[,)]"),
}


def other_lang(code: str, allowed: list[str]) -> str | None:
    """허용 언어로는 안 읽히는 제출 코드가 '확실히' 다른 언어인지. 정확히 한 언어만 맞을 때 그 언어, 아니면 None.
    (JavaScript·TypeScript가 둘 다 맞으면 JavaScript로 본다. `a = b + c;`처럼 여러 언어에 공통인 코드는 해당 없음)"""
    hits = []
    for lg, mark in _ONLY_MARKS.items():
        if lg in allowed or not mark.search(code):
            continue
        if _syntax(lg, code)[0]:
            hits.append(lg)
    if set(hits) == {"javascript", "typescript"}:
        hits = ["javascript"]
    return hits[0] if len(hits) == 1 else None


def task_lang(src: Source, concept: dict, code: str) -> tuple[str, bool, str]:
    """구현 점검의 언어 → (언어, 글 문서 속 코드 조각인지, 정한 방법).
    - 코드 문서: 그 문서의 언어 ("file")
    - 글 문서(알고리즘 문제·지시문) 속 함수: ① 문제 글에 언어 제약("C++로만 제출", "사용 언어: C, C++",
      "Allowed languages: Java" …)이 있으면 그 언어들로만 검사 ("constraint") — 제출 코드가 읽히는 언어를 고르고,
      어느 것으로도 안 읽히면 첫 언어 기준으로 문법 오류를 낸다 ② 제약이 하나도 없을 때만 추측: 범위와 그 위 40줄의
      ``` 언어 표시나 "Code (C++)" 머리를 후보로 ("hint"), 그것도 없으면 제출 코드로 추측 ("guess")."""
    s, e = concept["ranges"][0]
    d = src.document_of(s)
    if d is None or d.kind == "code":
        return (src.lang_at(s) if d else src.lang), False, "file"
    allowed = LG.allowed_langs(src.lines[d.start - 1:d.end])
    if allowed:
        for lg in allowed:
            if _syntax(lg, code)[0]:
                return lg, True, "constraint"
        no_parser = next((lg for lg in allowed if not LG.has_parser(lg) and lg != "python"), None)
        return (no_parser or allowed[0]), True, "constraint"
    cands: list[str] = []
    for ln in range(max(d.start, s - 40), e + 1):
        t = src.lines[ln - 1].strip()
        m = _FENCE_LANG.match(t) or _CODE_HEAD.match(t)
        if m and (lg := _LANG_ALIAS.get(m.group(1).lower().strip())) and lg not in cands:
            cands.append(lg)
    how = "hint" if cands else "guess"
    if not cands:
        cands = [LG.guess_lang(code)]
    for lg in cands:
        if _syntax(lg, code)[0]:
            return lg, True, how
    return cands[0], True, how


async def check_implementation(llm: LLM, src: Source, concept: dict, rubric: dict, code: str, *, job_id: str,
                               files: list[tuple[str, str]] | None = None) -> dict:
    """files(v3-2): 학생이 폴더로 낸 파일 [(경로, 글)]. TODO가 있는 원문 파일과 짝지은 것을 점검하고, 나머지(새 파일·고친 파일)는
    근거로 함께 보낸다 (새 파일에 만든 함수를 TODO에서 불러도 '없는 이름'이 아님)."""
    m = match_files(src, concept, files) if files else None
    extra = None
    if m is not None:
        if m["main"] is not None:
            code = m["main"][1]
        else:   # TODO 파일과 짝이 없으면 낸 파일을 모두 이어서 본다
            code = "\n\n".join(f"# === {p} ===\n{t}" for p, t in m["new"] + m["changed"])
            m = {**m, "new": [], "changed": []}
        extra = extra_files_text(m)
    lang, in_text, how = task_lang(src, concept, code)
    ok, note = _syntax(lang, code)
    if in_text:   # 글 문서 속 함수 틀: 원문 파일의 import가 없어 이름 검사가 오탐하므로 하지 않음 (예: LeetCode 틀의 List)
        wrong_lang = None
        if how == "constraint":
            allowed = LG.allowed_langs(src.lines[src.document_of(concept["ranges"][0][0]).start - 1:
                                                 src.document_of(concept["ranges"][0][0]).end])
            note = f"{note} (문제에서 정한 언어 {'·'.join(LG.label(x) for x in allowed)} 중 {LG.label(lang)} 기준)"
            if ok is False and (wrong_lang := other_lang(code, allowed)):
                note += (f" — 제출한 코드는 {LG.label(wrong_lang)}로 작성된 것 같아요. "
                         f"이 문제는 {'·'.join(LG.label(x) for x in allowed)}로만 제출할 수 있어요.")
        else:
            note = f"{note} ({LG.label(lang)}로 {'봄' if how == 'hint' else '추측'})"
        imp = {"checked": False, "file_imports": [], "used_imports": [], "undefined": [],
               "note": "문제 글 속 코드 조각이라 이름 검사는 하지 않아요 (문제에 주어진 선언·import는 있다고 봐요)."}
    else:
        imp = import_check(src, code, [t for _, t in (m["new"] + m["changed"])] if m else None)
    res = await call_json(llm, P.with_docs(P.with_lang(P.IMPL_CHECK_SYSTEM, lang), src),
                          P.impl_check_user(concept, rubric, cited_text(src, concept, rubric, *await _rag(
                              llm, src, concept, f"{concept.get('name', '')}\n{code[:3000]}", settings.retrieve_budget_check)), code, note,
                                            file_imports=imp["file_imports"], name_note=import_note(imp), extra_files=extra),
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
    if in_text and wrong_lang:   # 문제에서 정한 언어가 아닌 언어로 낸 코드 (깐깐하게 판정한 경우만)
        issues.insert(0, {"line": None, "text": f"제출한 코드는 {LG.label(wrong_lang)}로 작성된 것 같아요. 이 문제에서 정한 언어로 다시 작성해 보세요."})
        issues = issues[:5]
    if imp["undefined"]:   # 정적 검사로 확실한 누락은 맨 앞에 (실행하면 NameError)
        issues.insert(0, {"line": None, "text": "원문 파일과 제출 코드 어디에도 정의·import되지 않은 이름이 있어요: "
                          + ", ".join(imp["undefined"]) + ". 실행하면 NameError가 나요. import 문이나 정의를 확인해 보세요."})
        issues = issues[:5]
        if verdict == "looks_correct":
            verdict = "needs_work"
    if ok is False and verdict == "looks_correct":
        verdict = "needs_work"
    return {"syntax_ok": ok, "syntax": note, "imports": imp, "items": items, "issues": issues, "verdict": verdict,
            "next_step": _nocode(str(obj.get("next_step") or ""))[:300] or None,
            "llm_ok": res.obj is not None, **({"files": m["files"]} if m else {})}



# ------------------------------------------------------------------ v2-0-4: 제출물 점검 (코드가 아닌 유형)

def _severity(v) -> str:
    """이슈 심각도: major(핵심) | minor(사소). 빠지거나 모르는 값은 major (틀린 답을 통과시키지 않는 쪽으로)."""
    t = str(v or "").strip().lower()
    return "minor" if t in ("minor", "사소", "low", "trivial", "suggestion", "minor issue") else "major"


ISSUE_TYPES = {"grammar", "vocabulary", "spelling", "meaning", "style", "logic",   # A단계: 이슈 종류 (외국어 오류 종류 등)
               "number", "interpretation", "method", "assumption",                  # B단계: 데이터 분석
               "structure", "error", "unit", "conclusion",                          # B단계: 실험 보고서
               "distortion", "omission", "citation", "evidence", "issue", "rule",   # C단계: 읽기·사례 분석
               "requirement", "constraint", "normalization", "coverage", "feasibility", "clarity"}   # D단계: 설계·기획서
SUBMIT_LEAK_HITS = 5     # 댓글 한 문장에 '답에만 있는 3-gram'이 이만큼 이상이면 정답을 옮긴 것으로 봄
_QUOTED = re.compile(r"(?:^|(?<=[\s(（:：,]))[\'‘\"“「]([^\'’\"”」]{12,})[\'’\"”」]")   # 여는 따옴표는 줄 처음·공백·괄호 뒤만


def _answer_grams(rubric: dict, problem: str, student: str) -> set[str]:
    """루브릭 포인트(= 답의 핵심)에만 있고 문제 글·학생 답안에는 없는 3-gram. 요구사항 범주도 넣는다
    (문제를 다시 말한 부분은 문제 글에서 빠지고, 정의·결론처럼 답을 담은 부분만 남는다)."""
    from .validate import _grams
    pts = [p["text"] for p in rubric.get("points", [])]
    ag: set[str] = set()
    for x in pts:
        ag |= _grams(x)
    return ag - _grams(problem) - _grams(student)


def scrub_leaks(text: str, ag: set[str], student: str, fallback: str, fix_words: int = 0, hits: int = SUBMIT_LEAK_HITS) -> str:
    """점검 댓글에서 정답을 옮긴 문장과, 학생 글에 없는 고쳐 쓴 문장·예시 문장(따옴표 속 4단어 이상)을 뺀다.
    fix_words: 외국어처럼 '고친 표현'을 짧게 허용하는 유형은 그 단어 수까지 둔다. 다 빠지면 fallback."""
    from .validate import _SENT_SPLIT, _grams
    st = re.sub(r"\s+", " ", student)

    def quote(m: re.Match) -> str:   # 학생 글에 없는 4단어 이상 인용 = 고쳐 쓴 문장·예시 → 문장을 나누기 전에 지움 ("2 a.m." 같은 마침표)
        q = re.sub(r"\s+", " ", m.group(1)).strip()
        return "[예시 생략]" if len(q.split()) >= max(4, fix_words + 1) and q not in st else m.group(0)
    text = _QUOTED.sub(quote, text or "")
    keep = [s.strip() for s in _SENT_SPLIT.split(text) if s.strip() and not _leaky(s, ag, hits)]
    return " ".join(keep) or fallback


def _leaky(sent: str, ag: set[str], hits: int) -> bool:
    """정답을 옮긴 문장: '답에만 있는 3-gram'이 hits개 이상이고, 문장 3-gram의 25% 이상이거나 12개 이상.
    공급자 보정(2026-11-23): 개수만 보던 규칙은 '근거가', '으므로' 같은 흔한 글자 조각 때문에 정답이 없는 지적
    ('기저 사례의 확인이 빠져 있으므로 보완하세요')까지 지워, 못 갖춘 항목 댓글의 GPT 29%·Claude 19%·로컬 60%가 일반 안내만 남았다.
    지워진 GPT 원문 댓글은 비율 25% 미만이 57/58, 정답 문장을 넣은 합성 댓글 924개는 916개를 여전히 잡음 (eval/scrub_probe.py)."""
    from .validate import _grams
    g = _grams(sent)
    h = len(g & ag)
    return h >= hits and (h >= 0.25 * len(g) or h >= 12)


_PLACEHOLDER = "[예시 생략]"
HOLLOW_RETRY = ("\n\n[다시 점검] 직전 점검의 지적 중 일부가 정답 문장이나 따옴표 속 고친 문장·예시를 담고 있어 지우고 나니 내용이 남지 않았습니다. "
                "정답·고친 문장·예시를 쓰지 말고, 답안의 어느 부분이 무엇 때문에 부족하거나 틀렸는지 말로 설명하세요.")
HOLLOW_FALLBACK = "이 부분에 고칠 곳이 있어요. 레슨의 해당 부분을 다시 보고 직접 고쳐 보세요."
ITEM_FALLBACK = "이 항목이 빠졌거나 정확하지 않아요. 레슨의 해당 부분을 다시 보세요."
GENERIC_COMMENTS = {HOLLOW_FALLBACK, ITEM_FALLBACK}   # 내용 없이 일반 안내만 남은 지적 (이의 제기 → 다시 점검)


def is_hollow(text: str) -> bool:
    """예시를 지운 뒤 내용이 남지 않은 지적 ('문제에서 [예시 생략]을 요구했다.'). 자리표시자를 빼고 남은 글자(문자·숫자)가
    15자 미만이거나, 자리표시자가 둘 이상인데 25자 미만이면 빈 지적으로 본다."""
    n = (text or "").count(_PLACEHOLDER)
    if not n:
        return False
    body = len(re.sub(r"[\W_]", "", (text or "").replace(_PLACEHOLDER, "")))
    return body < 15 or (n >= 2 and body < 25)


def _unhollow(text: str, fallback: str) -> str:
    return fallback if is_hollow(text) else text


def _hollow_texts(obj: dict, ag: set[str], student: str, fix_words: int, hits: int) -> list[str]:
    """모델 출력에서 학생에게 보일 지적 글(못 갖춘 항목 댓글·이슈·단계 댓글·다음 할 일) 중, 예시·정답 문장을 지운 뒤 빈 것."""
    raw = [str(it.get("comment") or "") for it in (obj.get("items") if isinstance(obj.get("items"), list) else [])
           if isinstance(it, dict) and str(it.get("status", "")).lower().strip() not in ("ok", "met", "충족", "맞음")]
    raw += [str(it.get("text") or "") if isinstance(it, dict) else str(it)
            for it in (obj.get("issues") if isinstance(obj.get("issues"), list) else [])[:5]]
    raw += [str(it.get("comment") or "") for it in (obj.get("steps") if isinstance(obj.get("steps"), list) else []) if isinstance(it, dict)]
    raw.append(str(obj.get("next_step") or ""))
    out = []
    for t in raw:
        if t.strip():
            left = scrub_leaks(t, ag, student, "", fix_words, hits)
            if not left or is_hollow(left):   # 통째로 지워짐(정답을 옮김)도 학생에게는 빈 지적
                out.append(t)
    return out


async def check_submission(llm: LLM, src: Source, concept: dict, rubric: dict, text: str, *, job_id: str) -> dict:
    """글 답안(초안) 점검: 결정적 점검(분량 등, 유형별 checker) + 루브릭 항목별 판정. 점수는 없고 정답은 주지 않는다.
    코드 과제(genre=code)는 check_implementation을 쓴다."""
    from .checkers import _problem_text, data_numbers, hide_calc, proof_steps, run_checks
    from .genres import LANG_NAME, target_lang
    g = genre_of(concept)
    det = run_checks(g.checker, src, concept, text)
    calc = rubric.get("calc") or []
    if g.checker in ("data_numbers", "lab_report") and text.strip():   # B단계: 학생 수치 ↔ 계산 표 (값은 보여 주지 않음)
        from .validate import numbers_in
        given = {x for d in src.documents if d.kind != "data" for ln in src.lines[d.start - 1:d.end] for x in numbers_in(ln)}
        det += data_numbers(text, calc, given)   # 과제 글에 주어진 수(이론값 등)는 비교하지 않음
    if (rubric.get("verify") or {}).get("ok") and text.strip():   # v3-1: 검산 값과 학생 최종 값 (값은 보여 주지 않음)
        from .verify import as_calc, calc_verify
        det += await calc_verify(llm, src, concept, rubric["verify"], text, job_id=job_id)
        calc = calc + as_calc(rubric["verify"])   # 점검 댓글에서 검산 값을 지움 (hide_calc)
    note, shown = None, text
    steps_src: list[str] = []
    if g.submit_note:
        note = getattr(P, g.submit_note)
        if g.name == "language":
            note = note.format(target=LANG_NAME.get(target_lang(_problem_text(src, concept)), "영어"))
        if g.name == "proof":   # 증명은 단계 번호를 붙여 보여 주고 단계별 판정을 받는다
            steps_src = proof_steps(text)
            shown = "\n".join(f"[{i}] {t}" for i, t in enumerate(steps_src, 1))
    # 유형 안내는 시스템 프롬프트 끝에 (출력 형식에 steps·type을 더하므로 사용자 메시지에 두면 모델이 무시함 — A1 실측 steps 0건)
    system = P.SUBMISSION_CHECK_SYSTEM + ("\n\n" + note if note else "")
    ag = _answer_grams(rubric, _problem_text(src, concept), text)
    rag = await _rag(llm, src, concept, f"{concept.get('name', '')}\n{text[:3000]}", settings.retrieve_budget_check)   # v3-3
    user = P.submission_check_user(concept, rubric, cited_text(src, concept, rubric, *rag), shown, det, g.label)
    for attempt in range(1 + settings.submit_hollow_retries):   # v3-0: 예시를 지운 뒤 빈 지적이 나오면 다시 점검
        res = await call_json(llm, P.with_docs(P.with_lang(system, src.lang), src), user + (HOLLOW_RETRY if attempt else ""),
                              purpose="submission_check" if not attempt else "submission_check:retry",
                              schema_hint='{"items": [...], "issues": [...], ' + ('"steps": [...], ' if steps_src else "") + '"verdict": str, "next_step": str}',
                              max_tokens=settings.max_tokens_grade, temperature=settings.temp_grade,
                              reasoning=settings.reasoning_grade, priority=PRIORITY_INTERACTIVE, job_id=job_id,
                              concept_id=concept["id"], fake_meta={"rubric": rubric, "text": text, "genre": g.name})
        obj = res.obj or {}
        if not _hollow_texts(obj, ag, text, g.fix_words, g.submit_leak_hits):
            break
    ids = {p["id"]: p for p in rubric.get("points", [])}
    items = []
    for i, it in enumerate(obj.get("items") if isinstance(obj.get("items"), list) else []):
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id") or "")
        pid = f"p{pid}" if pid.isdigit() else pid
        if pid not in ids and i < len(ids):
            pid = list(ids)[i]
        if pid in ids and not any(x["id"] == pid for x in items):
            st = _STATUS.get(str(it.get("status", "")).lower().strip(), "unknown")
            items.append({"id": pid, "category": ids[pid].get("category"), "text": "", "status": st,
                          "severity": _severity(it.get("severity")) if st == "issue" else None,
                          "comment": str(it.get("comment") or "")[:400]})
    for pid, p in ids.items():
        if not any(x["id"] == pid for x in items):
            items.append({"id": pid, "category": p.get("category"), "text": "", "status": "unknown", "severity": None,
                          "comment": "점검 결과가 없어요."})
    items.sort(key=lambda x: list(ids).index(x["id"]))
    # 정답 보호: 루브릭 포인트 문장은 답의 핵심이라 보여 주지 않고 "범주 n" 이름만. 아직 못 갖춘 항목의 댓글·이슈·다음 할 일에서
    # 답을 옮긴 문장, 고쳐 쓴 문장·예시 문장을 뺀다 (갖춘 항목은 학생이 이미 쓴 내용이라 그대로)
    from .validate import CATEGORY_LABEL
    for n, x in enumerate(items, 1):
        x["text"] = f"{CATEGORY_LABEL.get(x.get('category') or '', '항목')} {n}"
        if x["status"] != "ok":
            x["comment"] = scrub_leaks(x["comment"], ag, text, ITEM_FALLBACK,
                                       g.fix_words, g.submit_leak_hits)
            if is_hollow(x["comment"]):   # 다시 점검해도 빈 지적 → 판정은 두고 글만 일반 안내로
                x["comment"] = HOLLOW_FALLBACK
    issues = []
    for it in (obj.get("issues") if isinstance(obj.get("issues"), list) else [])[:5]:
        if isinstance(it, dict) and str(it.get("text") or "").strip():
            q = it.get("quote")
            body = scrub_leaks(str(it["text"]), ag, text, "", g.fix_words, g.submit_leak_hits)
            body = HOLLOW_FALLBACK if is_hollow(body) else body
            if body:
                typ = str(it.get("type") or "").strip().lower()
                issues.append({"quote": str(q)[:40] if isinstance(q, str) and q.strip() and q.strip() in text else None,
                               "text": body[:400], "type": typ if typ in ISSUE_TYPES else None,
                               "severity": _severity(it.get("severity"))})
        elif isinstance(it, str) and it.strip() and (body := scrub_leaks(it, ag, text, "")):
            issues.append({"quote": None, "text": (HOLLOW_FALLBACK if is_hollow(body) else body)[:400], "type": None, "severity": "major"})
    verdict = str(obj.get("verdict") or "").strip()
    if verdict not in VERDICTS:
        st = [x["status"] for x in items]
        verdict = "looks_correct" if st and all(x == "ok" for x in st) else "needs_work" if "issue" in st or "ok" in st else "incomplete"
    # A단계: 증명의 단계별 판정 (근거 있는 단계는 받지 않음 → 문제 있는 단계만)
    steps = []
    for it in (obj.get("steps") if isinstance(obj.get("steps"), list) else []) if steps_src else []:
        if not isinstance(it, dict):
            continue
        try:
            n = int(str(it.get("n") or it.get("step") or "").strip("[] "))
        except ValueError:
            continue
        st = str(it.get("status") or "").lower().strip()
        st = {"비약": "gap", "틀림": "wrong", "error": "wrong", "missing": "gap"}.get(st, st)
        if 1 <= n <= len(steps_src) and st in ("gap", "wrong") and not any(x["n"] == n for x in steps):
            steps.append({"n": n, "quote": steps_src[n - 1][:60], "status": st,
                          "severity": "major" if st == "wrong" else _severity(it.get("severity")),
                          "comment": _unhollow(scrub_leaks(str(it.get("comment") or ""), ag, text, "이 단계의 근거를 다시 보세요."),
                                               "이 단계의 근거를 다시 보세요.")[:300]})
    steps = sorted(steps, key=lambda x: x["n"])[:5]
    # v2 판정 (한 규칙): 핵심(major) 문제가 없으면 맞음. 핵심 = 결정적 점검 미달, major 단계·이슈·항목.
    # 유형별 '남은 지적이 트집뿐이면 맞음' 예외는 없애고, 무엇이 major인지는 유형 안내(prompts의 [심각도])로 모델이 매긴다.
    major = (any(d["ok"] is False for d in det) or any(x["severity"] == "major" for x in steps)
             or any(x["severity"] == "major" for x in issues) or any(x["status"] == "issue" and x["severity"] == "major" for x in items))
    if res.obj is not None:
        verdict = "looks_correct" if not major else ("incomplete" if verdict == "incomplete" else "needs_work")
    elif major and verdict == "looks_correct":
        verdict = "needs_work"
    if any(d["id"] == "target_lang" and d["ok"] is False for d in det):   # 목표 언어로 쓰지 않음
        verdict = "incomplete"
    if not text.strip():
        verdict = "incomplete"
    if calc:   # B단계: 점검 글에 계산 값이 새어 나가지 않게
        for x in items:
            x["comment"] = hide_calc(x["comment"], calc, text)
        for x in issues:
            x["text"] = hide_calc(x["text"], calc, text)
        if obj.get("next_step"):
            obj["next_step"] = hide_calc(str(obj["next_step"]), calc, text)
    return {"checker": g.name, "deterministic": det, "items": items, "issues": issues, "steps": steps, "verdict": verdict,
            "next_step": (_unhollow(scrub_leaks(str(obj.get("next_step") or ""), ag, text, "레슨의 풀이 방향을 다시 보고 빠진 항목을 채워 보세요."),
                                    "레슨의 풀이 방향을 다시 보고 빠진 항목을 채워 보세요.")[:300]
                          if obj.get("next_step") else None),
            "llm_ok": res.obj is not None}
