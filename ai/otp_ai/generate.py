"""[4] 개념 추출 · [5][6] 번들 생성 · [7] 검증 · 부분 재생성."""
from __future__ import annotations

import collections
import json
import re
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from .config import settings
from .ingest.source import Source
from .ingest.todos import TodoSite, _def_spans, covered, find_questions, find_todos
from .llm import LLM, PRIORITY_GENERATE, LLMError
from . import prompts as P
from .jsonfix import JSONExtractError, extract_json
from .validate import (LANG_REASON_PREFIX, PROOF_LEAK_PREFIX, redact_derivations, Verdict, _is_cjk_ideograph, _merge_ranges, normalize_concepts, similarity,
                       text_slots, validate_bundle)
from .genres import genre_of, rule_genre

SYSTEM_OVERHEAD = 2500
JSON_SYNTAX_REASON = ("JSON 문법 오류: 괄호 짝이 맞지 않거나 문자열 안에 이스케이프하지 않은 큰따옴표가 있습니다. "
                      "문자열 안에서는 큰따옴표 대신 작은따옴표(')를 쓰고, 모든 괄호를 닫으세요")   # 시스템 프롬프트 + 지시문 여유


def estimate_tokens(text: str) -> int:
    ascii_n = sum(1 for ch in text if ord(ch) < 128)
    return int(ascii_n / 3.2 + (len(text) - ascii_n) * 1.0) + 1


# ------------------------------------------------------------------ JSON 호출 (직접 / 2단계)

@dataclass
class JSONCall:
    obj: dict | None
    raw: str
    error: str | None = None
    fixes: list[str] = field(default_factory=list)
    finish_reason: str = ""


async def call_json(llm: LLM, system: str, user: str, *, purpose: str, schema_hint: str, max_tokens: int,
                    temperature: float, reasoning: str, priority: int = PRIORITY_GENERATE,
                    job_id: str | None = None, concept_id: str | None = None, attempt: int | None = None,
                    fake_meta: dict | None = None) -> JSONCall:
    common = dict(max_tokens=max_tokens, temperature=temperature, reasoning=reasoning, priority=priority,
                  job_id=job_id, concept_id=concept_id, attempt=attempt, fake_meta=fake_meta)
    if settings.json_mode == "two_stage" and llm.provider != "fake":
        free = await llm.chat([{"role": "system", "content": system + P.FREE_TEXT_NOTE},
                               {"role": "user", "content": user}], purpose=purpose + ":free", **common)
        if not free.content.strip():
            return JSONCall(None, "", f"빈 출력 (finish={free.finish_reason})", finish_reason=free.finish_reason)
        res = await llm.chat([{"role": "system", "content": P.TO_JSON_SYSTEM},
                              {"role": "user", "content": P.to_json_user(schema_hint, free.content)}],
                             purpose=purpose + ":to_json", **{**common, "reasoning": "none", "temperature": 0.0})
    else:
        res = await llm.chat([{"role": "system", "content": system}, {"role": "user", "content": user}],
                             purpose=purpose, **common)
    if not res.content.strip():
        return JSONCall(None, "", f"빈 출력 (생각만 하다 끝남, finish={res.finish_reason})",
                        finish_reason=res.finish_reason)
    try:
        obj, fixes = extract_json(res.content)
        return JSONCall(obj, res.content, None, fixes, res.finish_reason)
    except JSONExtractError as e:
        trunc = " — 출력이 길이 한도에서 잘렸습니다. 더 짧게 쓰세요" if res.finish_reason == "length" else ""
        return JSONCall(None, res.content, f"JSON 파싱 불가: {e}{trunc}", finish_reason=res.finish_reason)


# ------------------------------------------------------------------ [4] 개념 추출

class ExtractError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


CONCEPT_SCHEMA = ('{"title": str, "concepts": [{"name": str, "summary": str, "kind": "todo|done|theory", '
                  '"role": "task|prereq (과제 해결 모드)", "ranges": [[int, int]], "needs": [str]}]}')


def context_budget(provider: str | None = None) -> int:
    """원문 예산: 로컬은 settings.context_tokens(128k), 외부 API와 가짜 LLM은 api_context_tokens(32k)."""
    from .llm import active_provider
    return settings.context_tokens if (provider or active_provider()) == "local" else settings.api_context_tokens


def _source_budget(instructions: str | None) -> int:
    return context_budget() - settings.max_tokens_extract - SYSTEM_OVERHEAD - estimate_tokens(instructions or "")


def plan_parts(src: Source, budget: int) -> list[tuple[int, int]]:
    """청크를 예산 단위로 묶어 [(start, end)] 부분 목록을 만든다."""
    if estimate_tokens(src.numbered()) <= budget:
        return [(1, src.n_lines)]
    parts: list[tuple[int, int]] = []
    cur_s, cur_e, cur_tok = None, None, 0
    pieces: list[tuple[int, int]] = []
    by_file = len(src.documents) >= settings.file_list_min_docs   # v3-2: 폴더 과제는 파일 경계로 자름 (파일 하나가 예산보다 크면 그 파일만 청크로)
    big_docs = [d for d in src.documents if estimate_tokens(src.numbered(d.start, d.end)) > budget] if by_file else []
    if by_file:
        pieces += [(d.start, d.end) for d in src.documents if d not in big_docs]
    for c in src.chunks:  # 아주 큰 청크(긴 줄)는 줄 단위로 다시 쪼갬
        if by_file and not any(d.start <= c.start <= d.end for d in big_docs):
            continue
        tok = estimate_tokens(src.numbered(c.start, c.end))
        if tok <= budget:
            pieces.append((c.start, c.end))
            continue
        s = c.start
        while s <= c.end:
            e, acc = s, 0
            while e <= c.end:
                t = estimate_tokens(src.numbered(e, e))
                if acc + t > budget and e > s:
                    break
                acc += t
                e += 1
            pieces.append((s, e - 1))
            s = e
    for s, e in sorted(pieces):
        tok = estimate_tokens(src.numbered(s, e))
        if cur_s is not None and cur_tok + tok > budget:
            parts.append((cur_s, cur_e))
            cur_s, cur_tok = None, 0
        if cur_s is None:
            cur_s = s
        cur_e, cur_tok = e, cur_tok + tok
    if cur_s is not None:
        parts.append((cur_s, cur_e))
    return parts


def outline(src: Source) -> str:
    return "\n".join(f"- L{c.start}-L{c.end} {c.kind} {c.name}" for c in src.chunks[:400])


@dataclass
class ExtractResult:
    concepts: list[dict]
    title: str | None
    scope: str                      # 실제로 적용된 범위 (solve | full)
    note: str | None = None         # 사용자에게 보여줄 안내 (예: TODO가 없어 전체로 전환)
    todo_sites: list[dict] = field(default_factory=list)
    rule_added: int = 0             # LLM이 놓쳐 규칙으로 추가한 TODO 개념 수


async def extract_concepts(llm: LLM, src: Source, instructions: str | None, job_id: str,
                           on_note: Callable[[str], Awaitable[None]] | None = None,
                           scope: str = "full") -> ExtractResult:
    sites = [t.as_dict() for t in find_todos(src)]
    if not sites:   # 2단계: 코드 TODO가 없으면 글 문서의 문제들이 과제 위치
        sites = [t.as_dict() for t in find_questions(src)]
    if scope == "solve":
        res = await _extract(llm, src, instructions, job_id, on_note, "solve", sites)
        if res.concepts:
            return _number(res)
        res = await _extract(llm, src, instructions, job_id, on_note, "full", sites)
        res.note = "이 파일에서 풀어야 할 TODO를 찾지 못해 파일 전체를 학습 범위로 바꿨어요."
        return _number(res)
    return _number(await _extract(llm, src, instructions, job_id, on_note, "full", sites))


def _number(res: ExtractResult) -> ExtractResult:
    """학습 순서를 order(1부터)로도 적는다. 목록 순서와 같다 (프론트가 정렬·진행 표시에 씀)."""
    for i, c in enumerate(res.concepts, 1):
        c["order"] = i
    return res


async def _extract(llm: LLM, src: Source, instructions: str | None, job_id: str,
                   on_note: Callable[[str], Awaitable[None]] | None, scope: str, sites: list[dict]) -> ExtractResult:
    solve = scope == "solve"
    budget = max(2000, _source_budget(instructions) - (estimate_tokens(P.todo_sites_text(sites)) if solve else 0)
                 - estimate_tokens(P.file_list_note(src)))   # v3-2: 파일 목록도 시스템 프롬프트에 들어감 (5개 이하는 0)
    parts = plan_parts(src, budget)
    maxc = settings.max_concepts
    fake_meta = {"chunks": [c.__dict__ for c in src.chunks], "n_lines": src.n_lines, "filename": src.filename,
                 "lines": src.lines, "scope": scope, "sites": sites}
    system = P.with_docs(P.with_lang(P.SOLVE_EXTRACT_SYSTEM if solve else P.EXTRACT_SYSTEM, src.lang), src)
    if solve and sites and all(x["kind"] == "question" for x in sites):
        system += P.QUESTION_EXTRACT_NOTE + P.genre_note()
    elif solve and not sites and any(d.kind == "text" for d in src.documents):
        system += P.QUESTION_FIND_NOTE + P.genre_note()   # 2단계 LLM 대체: 번호 없는 글 과제는 문제 경계를 추출 호출에서 받음
        fake_meta["find_questions"] = True
    no_todo_votes = 0

    async def one(part_idx: int, s: int, e: int, retry_note: str | None) -> tuple[list[dict], str | None, str | None]:
        nonlocal no_todo_votes
        part = (part_idx + 1, len(parts), s, e) if len(parts) > 1 else None
        if solve:
            psites = [x for x in sites if x["start"] <= e and x["end"] >= s]
            user = P.solve_extract_user(src.numbered(s, e), instructions, psites, maxc, part, retry_note)
        else:
            user = P.extract_user(src.numbered(s, e), instructions, maxc, part, retry_note)
        last_err = None
        for attempt in range(1, 4):
            res = await call_json(llm, system, user, purpose="extract", schema_hint=CONCEPT_SCHEMA,
                                  max_tokens=settings.max_tokens_extract, temperature=0.3,
                                  reasoning=settings.reasoning_gen, job_id=job_id, attempt=attempt,
                                  fake_meta={**fake_meta, "part": [s, e]})
            if res.obj is None:
                last_err = res.error
                if on_note:
                    await on_note(f"extract part {part_idx + 1} attempt {attempt}: {res.error}")
                continue
            if solve and res.obj.get("no_todo") is True:
                no_todo_votes += 1
            cs, title, notes = normalize_concepts(res.obj, src.n_lines, maxc)
            # 부분 추출이면 그 부분 밖 범위는 버림
            for c in cs:
                c["ranges"] = [r for r in c["ranges"] if r[1] >= s and r[0] <= e] or c["ranges"]
            if on_note and notes:
                await on_note(f"extract absorbed: {notes[:10]}")
            return cs, title, None
        return [], None, last_err

    all_cs: list[dict] = []
    title = None
    errors = []
    for i, (s, e) in enumerate(parts):
        cs, t, err = await one(i, s, e, None)
        if err:
            errors.append(err)
        all_cs.extend(cs)
        title = title or t

    if not all_cs and not errors and not (solve and not sites):
        # 0개 → 지시 완화 후 1회 재시도. (과제 해결 모드인데 TODO가 규칙으로도 안 보이면 재시도 없이 전체 모드로 넘어감)
        note = ("앞선 시도에서 개념을 하나도 찾지 못했습니다. 코드가 짧거나 단순해도, 학생이 이해해야 할 "
                "가장 중요한 동작 1~3개를 개념으로 뽑으세요.") if not solve else \
               "앞선 시도에서 task 개념을 하나도 찾지 못했습니다. 규칙으로 찾은 TODO 위치마다 task 개념을 만드세요."
        s, e = parts[0]
        cs, t, err = await one(0, s, e if len(parts) == 1 else parts[-1][1], note)
        all_cs, title = cs, title or t
        if err:
            errors.append(err)

    if len(parts) > 1 and all_cs:
        candidates = [{"name": c["name"], "summary": c["summary"], "kind": c["kind"],
                       "ranges": [list(r) for r in c["ranges"]],
                       **({"role": c.get("role"), "needs": c.get("needs", [])} if solve else {})} for c in all_cs]
        res = await call_json(llm, P.with_docs(P.with_lang(P.SOLVE_MERGE_SYSTEM if solve else P.MERGE_SYSTEM, src.lang), src),
                              P.merge_user(candidates, outline(src), instructions, maxc),
                              purpose="extract_merge", schema_hint=CONCEPT_SCHEMA,
                              max_tokens=settings.max_tokens_extract, temperature=0.2,
                              reasoning=settings.reasoning_gen, job_id=job_id,
                              fake_meta={**fake_meta, "candidates": candidates})
        if res.obj is not None:
            merged, t2, _ = normalize_concepts(res.obj, src.n_lines, maxc)
            if merged:
                all_cs, title = merged, t2 or title
        else:
            # 병합 실패 → 규칙 기반 중복 제거만 적용한 후보를 그대로 사용
            all_cs, _, _ = normalize_concepts({"concepts": candidates}, src.n_lines, maxc)
            if on_note:
                await on_note(f"merge failed, rule-based fallback: {res.error}")

    rule_added = 0
    if solve:
        all_cs, rule_added = finalize_solve(all_cs, sites, src, maxc)
        if on_note and rule_added:
            await on_note(f"solve: LLM이 놓친 TODO {rule_added}곳을 규칙으로 추가")
        if not any(c["role"] == "task" for c in all_cs):
            return ExtractResult([], title, "solve", todo_sites=sites)
    else:
        for c in all_cs:
            c["role"], c["needs"] = None, []

    if not all_cs:  # LLM 연결 실패는 LLMError로 위에서 이미 올라감
        raise ExtractError("E_NO_CONCEPTS", "학습할 개념을 찾지 못했습니다." + (f" ({errors[-1]})" if errors else ""))
    if not solve:
        for i, c in enumerate(all_cs, 1):
            c["id"] = f"c{i}"
    for c in all_cs:
        c["ranges"] = [list(r) for r in c["ranges"]]
    return ExtractResult(all_cs, title, scope, todo_sites=sites, rule_added=rule_added)


def _match_name(name: str, cands: list[dict]) -> dict | None:
    n = name.strip().lower()
    for c in cands:
        if c["name"].strip().lower() == n:
            return c
    for c in cands:
        cn = c["name"].strip().lower()
        if n and (n in cn or cn in n):
            return c
    best = max(cands, key=lambda c: similarity(c["name"], name), default=None)
    return best if best is not None and similarity(best["name"], name) > 0.5 else None


_MARK_WORDS = re.compile(r"your\s+implementation\s+here|your\s+code\s+here|complete\s+the\s+code|implement\s+here|todo:?|fixme:?", re.I)


def _block_key(src: Source, ln: int) -> str:
    """함수 밖(module code) TODO를 묶는 단위: 노트북 셀이면 셀, 아니면 감싸는 청크."""
    seg = src.segment_of(ln)
    if seg is not None and seg.index is not None:
        return f"cell{seg.index}"
    ch = next((c for c in src.chunks if c.start <= ln <= c.end), None)
    return f"chunk{ch.start}" if ch else f"L{ln}"


def _site_span(spans: list[tuple[int, int, str]], site: dict) -> tuple[int, int, str] | None:
    """TODO 위치를 감싸는 함수. 데코레이터 줄부터 잡힌 위치도 있으므로 이름이 같고 범위가 겹치면 같은 함수."""
    return next((sp for sp in spans if sp[2] == site["where"] and sp[0] <= site["end"] and sp[1] >= site["start"]), None)


def _site_key(src: Source, site: dict, span: tuple[int, int, str] | None) -> str:
    if site["where"] != "module code":
        return f"{site['where']}@{span[0] if span else site['start']}"
    return f"module@{_block_key(src, site['start'])}"


def _marker_title(src: Source, ln: int) -> str | None:
    """`#### Your implementation here. Call train() and get loss ####` → `Call train() and get loss`."""
    t = src.lines[ln - 1] if 1 <= ln <= src.n_lines else ""
    if "#" not in t:
        return None
    t = _MARK_WORDS.sub(" ", t[t.index("#"):].strip("# \t"))
    t = re.sub(r"\s+", " ", t.strip("#.:- \t"))
    return t[:48] if len(t) >= 8 else None


def _task_name(src: Source, where: str, start: int, base: str | None = None) -> str:
    if where != "module code":
        return f"{where} 구현"
    title = _marker_title(src, start)
    if base:
        return f"{base} — {title}" if title else f"{base} (L{start})"
    return title or f"TODO (L{start})"


def finalize_solve(cs: list[dict], sites: list[dict], src: Source, maxc: int) -> tuple[list[dict], int]:
    """과제 해결 모드 후처리: 역할 정리 → TODO 누락 보충 → 선행 개념 연결·제한 → 순서·id."""
    for c in cs:
        if c.get("role") not in ("task", "prereq"):
            c["role"] = "task" if c["kind"] in ("todo", "question") else "prereq"
        if c["role"] == "task":
            c["kind"] = "question" if c["kind"] == "question" else "todo"
        elif c["kind"] == "todo":
            c["kind"] = "done"
        elif c["kind"] == "question":
            c["kind"] = "theory"
    tasks = [c for c in cs if c["role"] == "task"]
    prereqs = [c for c in cs if c["role"] == "prereq"]

    # 1) 규칙으로 찾은 TODO 위치가 task에 덮이지 않으면: prereq가 덮고 있으면 task로 승격, 아니면 규칙 개념 추가
    added = 0
    spans = _def_spans(src) if sites else []
    pending: dict[str, dict] = {}
    for site in sites:
        st = TodoSite(site["start"], site["end"], site["kind"], site["where"])
        if any(covered(st, c["ranges"]) for c in tasks):
            continue
        promo = next((c for c in prereqs if covered(st, c["ranges"])), None)
        if promo:
            promo["role"], promo["kind"] = "task", "question" if site["kind"] == "question" else "todo"
            prereqs.remove(promo)
            tasks.append(promo)
            continue
        if site["kind"] == "question":   # 2단계: 글 문제는 문제 범위 그대로 task 하나
            c = {"name": site["where"], "summary": f"원문 L{site['start']}-L{site['end']}의 문제를 푸는 과제",
                 "kind": "question", "role": "task", "ranges": [(site["start"], site["end"])], "needs": [], "origin": "rule"}
            tasks.append(c)
            added += 1
            continue
        span = _site_span(spans, site)
        key = _site_key(src, site, span)   # 같은 함수 안의 여러 구역, 또는 같은 셀의 함수 밖 코드는 하나로 묶음
        if key in pending:
            pending[key]["ranges"].append((site["start"], site["end"]))
            continue
        # 같은 함수(묶음)의 다른 TODO를 이미 덮은 task가 있으면 그 task의 범위를 넓힌다 (같은 함수에 task 2개 방지)
        sib = next((t for t in tasks for o in sites if o is not site
                    and _site_key(src, o, _site_span(spans, o)) == key
                    and covered(TodoSite(o["start"], o["end"], o["kind"], o["where"]), t["ranges"])), None)
        if sib is not None:
            sib["ranges"] = list(sib["ranges"]) + [(site["start"], site["end"])]
            continue
        name = _task_name(src, site["where"], site["start"])
        rng = (site["start"], site["end"])
        if span and span[1] - span[0] < 150:   # 감싸는 함수 전체(시그니처 포함)를 범위로
            rng = (span[0], span[1])
        c = {"name": name, "summary": f"원문 L{site['start']}-L{site['end']}의 미완성 부분을 구현하는 과제",
             "kind": "todo", "role": "task", "ranges": [rng], "needs": [], "origin": "rule"}
        pending[key] = c
        tasks.append(c)
        added += 1
    # 1-a) 글 문제: LLM이 범위를 앞쪽 안내·이전 문제까지 넓게 잡는 경우가 있다 (prob_calc.md 실측: 문제 k의 범위가
    #      [안내 시작, 문제 k 끝]). 규칙으로 찾은 문제 위치를 그것을 덮는 가장 좁은 task에 배정하고, 배정받은 task는
    #      범위를 자기 문제로 줄인다. 배정받지 못한 task(문제 위치를 덮지 않는 것)는 그대로 둔다.
    qsites = [x for x in sites if x["kind"] == "question"]
    if qsites:
        qtasks = [x for x in tasks if x["kind"] == "question"]
        size = lambda c: sum(e - s + 1 for s, e in c["ranges"])
        assigned: dict[int, list[dict]] = {}
        for site in qsites:
            st = TodoSite(site["start"], site["end"], site["kind"], site["where"])
            cov = [x for x in qtasks if covered(st, x["ranges"])]
            if cov:
                assigned.setdefault(id(min(cov, key=size)), []).append(site)
        for x in qtasks:
            if id(x) in assigned:
                x["ranges"] = [(s["start"], s["end"]) for s in assigned[id(x)]]

    # 1-b) 서로 다른 함수의 TODO를 한 task로 묶었으면 함수별로 나눈다 (TODO 하나 = 함수 하나, 결과를 일정하게)
    split_tasks: list[dict] = []
    for t in tasks:
        if t["kind"] == "question":   # 글 문제는 함수 경계가 없으므로 나누지 않음
            split_tasks.append(t)
            continue
        groups: dict[str, list[dict]] = {}
        for site in sites:
            st = TodoSite(site["start"], site["end"], site["kind"], site["where"])
            if covered(st, t["ranges"]):
                sp = _site_span(spans, site)
                groups.setdefault(_site_key(src, site, sp), []).append({**site, "span": sp})
        if len(groups) <= 1:
            split_tasks.append(t)
            continue
        n_module = sum(g[0]["where"] == "module code" for g in groups.values())
        for g in groups.values():
            sp = g[0]["span"]
            if sp and sp[1] - sp[0] < 150:
                rngs = [(sp[0], sp[1])]
            else:   # 함수 밖 코드: 이 묶음의 TODO 줄들 (원문 주변은 번들 생성 때 ±40줄로 들어감)
                rngs = [(x["start"], x["end"]) for x in g]
            if g[0]["where"] == "module code" and n_module == 1:
                name = t["name"]   # 원래 task에서 함수 밖 코드 묶음이 하나뿐이면 LLM이 붙인 이름 그대로
            else:
                name = _task_name(src, g[0]["where"], g[0]["start"], base=t["name"])
            split_tasks.append({"name": name,
                                "summary": t["summary"], "kind": "todo", "role": "task", "ranges": rngs,
                                "needs": list(t.get("needs") or []), "origin": "split"})
    tasks = split_tasks
    tasks.sort(key=lambda c: min(r[0] for r in c["ranges"]))

    # 2) needs(이름) → 선행 개념. 아무 task도 필요로 하지 않는 선행 개념은 버림. 개수 제한
    used: dict[int, dict] = {}
    for t in tasks:
        refs = []
        for nm in t.get("needs") or []:
            m = _match_name(nm, prereqs)
            if m is not None and m not in refs:
                refs.append(m)
        t["_needs"] = refs[:2]
        for m in t["_needs"]:
            used.setdefault(id(m), m)
    # 선행 개념 수: task 수/2+1 이하, 그리고 전체가 maxc를 넘지 않게. task(TODO)는 개수 제한으로 자르지 않는다(누락 0 보장)
    cap = max(0, min(max(2, len(tasks) // 2 + 1), maxc - len(tasks)))
    kept = []
    for t in tasks:
        for m in t["_needs"]:
            if m in kept:
                continue
            if len(kept) < cap:
                kept.append(m)
    for t in tasks:
        t["_needs"] = [m for m in t["_needs"] if m in kept]

    # 3) 순서: task는 원문 순서, 선행 개념은 처음 필요로 하는 task 바로 앞
    ordered: list[dict] = []
    for t in tasks:
        for m in t["_needs"]:
            if m not in ordered:
                ordered.append(m)
        ordered.append(t)
    for i, c in enumerate(ordered, 1):
        c["id"] = f"c{i}"
        rs = _merge_ranges([tuple(r) for r in c["ranges"]])
        # 범위는 최대 4개. 넘으면 자르지 않고 하나로 합친다(잘리면 TODO가 덮이지 않음)
        c["ranges"] = [tuple(r) for r in rs] if len(rs) <= 4 else [(rs[0][0], rs[-1][1])]
    # 이름이 겹치면(예: 서로 다른 셀에 같은 표시 문구) 시작 줄을 붙여 구분
    dup = collections.Counter(c["name"] for c in ordered)
    for c in ordered:
        if dup[c["name"]] > 1:
            c["name"] = f"{c['name']} (L{c['ranges'][0][0]})"
    for c in ordered:
        c["needs"] = [m["id"] for m in c.pop("_needs", []) if "id" in m and m in ordered]
    for c in ordered:
        if c["role"] == "prereq":
            c["used_by"] = [t["id"] for t in ordered if c["id"] in (t.get("needs") or [])]
    assign_genres(ordered, src)
    return ordered, added


def assign_genres(cs: list[dict], src: Source) -> None:
    """v2-0-2: task 개념의 과제 유형. 코드 TODO → code. 글 문제 → 모델이 낸 값, 없으면 문제 글의 규칙 힌트, 그래도 없으면 question.
    선행 개념(prereq)에는 붙이지 않는다 (가르치는 방식은 그것을 쓰는 task를 따름)."""
    for c in cs:
        if c.get("role") != "task":
            c.pop("genre", None)
        elif c["kind"] == "todo":
            c["genre"] = "code"
        elif not c.get("genre"):
            text = "\n".join(ln for s, e in c["ranges"] for ln in src.lines[s - 1:e])
            c["genre"] = rule_genre(text) or "question"
        if c.get("genre") not in ("data", "lab"):   # B단계: 연산 목록은 데이터 분석·실험 보고서 문항에만
            c.pop("ops", None)


# ------------------------------------------------------------------ [5][6] 번들 원문 범위

def bundle_excerpt(src: Source, concept: dict, instructions: str | None,
                   extra: list[list[int]] | None = None, optional: list[tuple[int, int]] | None = None) -> tuple[str, str, int]:
    """optional(v3-3): 검색 조각 범위(순위 순). 예산을 넘으면 뒤(순위 낮은 것)부터 반씩 빼서, 앞에서부터 자르다가 개념 자신의
    범위가 잘리는 일이 없게 함 (호출당 32k인 API에서 xv6 번들 입력이 23k + 검색 8k를 넘을 수 있음). → (글, 설명, 남긴 optional 수)"""
    budget = context_budget() - settings.max_tokens_bundle - SYSTEM_OVERHEAD - estimate_tokens(instructions or "") - 1500
    opt = list(optional or [])
    while opt:
        text, note = _bundle_excerpt(src, concept, budget, list(extra or []) + opt)
        if "(예산 초과로 생략)" not in text:
            return text, note, len(opt)
        opt = opt[:len(opt) // 2]
    return (*_bundle_excerpt(src, concept, budget, extra), 0)


def _bundle_excerpt(src: Source, concept: dict, budget: int, extra: list | None) -> tuple[str, str]:
    if settings.bundle_source == "full":
        full = src.numbered()
        if estimate_tokens(full) <= budget:
            return full, "전체"
    for pad in (40, 15, 0):
        ranges = [(max(1, s), min(src.n_lines, e)) for s, e in (extra or [])]   # 선행 개념 범위는 여유 없이
        for s, e in concept["ranges"]:
            ranges.append((max(1, s - pad), min(src.n_lines, e + pad)))
            for c in src.chunks:  # 개념 범위와 겹치는 청크 전체 포함
                if c.start <= e and s <= c.end and c.end - c.start < 300:
                    ranges.append((c.start, c.end))
        ranges.sort()
        merged: list[list[int]] = []
        for s, e in ranges:
            if merged and s <= merged[-1][1] + 3:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        text = "\n...\n".join(src.numbered(s, e) for s, e in merged)
        if estimate_tokens(text) <= budget or pad == 0:
            if estimate_tokens(text) > budget:  # 그래도 크면 앞에서부터 예산만큼
                lines, acc = [], 0
                for ln in text.split("\n"):
                    acc += estimate_tokens(ln) + 1
                    if acc > budget:
                        lines.append("... (예산 초과로 생략)")
                        break
                    lines.append(ln)
                text = "\n".join(lines)
            note = "개념 범위와 주변, 전체 파일 기준 줄 번호" if len(merged) or pad else "개념 범위"
            return text, note
    return src.numbered(*concept["ranges"][0]), "개념 범위"


async def repair_language(llm: LLM, bundle: dict, allowed: set[str], *, job_id: str, concept_id: str,
                          attempt: int) -> dict | None:
    """한자 섞인 문장만 골라 한국어로 고친다(생각 없음, 짧은 호출). 실패하면 None."""
    bad = lambda t: any(_is_cjk_ideograph(ch) and ch not in allowed for ch in t)  # noqa: E731
    targets = [(h, k) for h, k in text_slots(bundle) if bad(h[k])]
    texts = [h[k] for h, k in targets]
    if not texts:
        return bundle
    res = await call_json(llm, P.LANG_FIX_SYSTEM, P.lang_fix_user(texts), purpose="lang_fix",
                          schema_hint='{"fixed": [str]}', max_tokens=2000, temperature=0.2, reasoning="none",
                          job_id=job_id, concept_id=concept_id, attempt=attempt)
    fixed = (res.obj or {}).get("fixed")
    if not isinstance(fixed, list) or len(fixed) != len(texts) or not all(isinstance(x, str) and x.strip() for x in fixed):
        return None
    for (h, k), new in zip(targets, fixed):
        h[k] = new
    return bundle


async def retrieve_context(llm: LLM, src: Source, concept: dict, *, budget: int, query: str | None = None):
    """v3-3: 개념(또는 질문)과 관련된 원문 조각 검색. 검색을 안 쓰는 입력이면 None. 실패해도 None (job은 그대로)."""
    from .retrieve import enabled, get_reranker, index_for, should_retrieve
    if not should_retrieve(src):
        return None
    try:
        idx = index_for(src)
        q = query or f"{concept.get('name', '')} — {concept.get('summary', '')}"
        rr = get_reranker(llm) if "rerank" in enabled() else None
        return await idx.search(q, [tuple(r) for r in concept.get("ranges") or []], k=8, budget=budget, reranker=rr)
    except Exception as e:   # noqa: BLE001 — 검색은 보조라 실패해도 생성은 계속
        import logging
        logging.getLogger("otp.retrieve").warning("retrieve failed: %s", e)
        return None


def excerpt_ranges(excerpt: str) -> list[tuple[int, int]]:
    """`L0123| ...` 형식 발췌에 실제로 들어 있는 줄 번호를 연속 구간으로."""
    nums = sorted({int(m) for m in re.findall(r"^L(\d+)\|", excerpt, re.M)})
    out: list[tuple[int, int]] = []
    for n in nums:
        if out and n == out[-1][1] + 1:
            out[-1] = (out[-1][0], n)
        else:
            out.append((n, n))
    return out


def context_ranges(src: Source, concept: dict) -> list[tuple[int, int]]:
    """개념 범위 바로 앞(빈 줄·셀 머리 포함 3줄 이내)에 붙은 마크다운 청크 = 과제 안내. 루브릭 근거로 허용."""
    out = []
    for s, _ in concept["ranges"]:
        for c in src.chunks:
            if c.kind == "markdown" and c.end < s and s - c.end <= 3:
                out.append((c.start, c.end))
    return out


BUNDLE_SCHEMA = ('{"lesson": {"title": str, "blocks": [{"type": "explain|code_ref|math|pitfall|check", ...}]}, '
                 '"rubric": {"task": str, "points": [{"text": str, "lines": [int, int]}], "misconceptions": [str]}, '
                 '"hints": [str]}')


@dataclass
class AttemptRecord:
    attempt: int
    verdict: str          # ok | reject
    reasons: list[str]
    absorbed: list[str]
    raw: str


async def generate_bundle(llm: LLM, src: Source, concept: dict, all_concepts: list[dict], goal: str,
                          instructions: str | None, ok_bundles: list[dict], job_id: str,
                          on_attempt: Callable[[AttemptRecord, Verdict | None], Awaitable[None]] | None = None,
                          on_regen: Callable[[int], Awaitable[None]] | None = None,
                          regen: dict | None = None, max_attempts: int | None = None
                          ) -> tuple[dict | None, list[str], int]:
    """→ (bundle 또는 None, 마지막 반려 사유, 시도 횟수).
    concept["role"]이 task/prereq면 과제 해결 모드 번들, 아니면 기존(파일 전체) 번들.
    regen (v3-0 학생 요청 재생성): {"keep": 남길 구성요소, "note": 사용자 메시지 끝에 붙일 재생성 지시}.
    keep은 모든 시도에서 그대로(자동 부분 재생성 대신), 검증은 strict(남긴 루브릭에 대한 정답 문장 유출도 봄)."""
    mode = concept.get("role") if concept.get("role") in ("task", "prereq") else "default"
    by_id = {c["id"]: c for c in all_concepts}
    needs = [by_id[i] for i in concept.get("needs") or [] if i in by_id]
    used_by = [by_id[i] for i in concept.get("used_by") or [] if i in by_id]
    rel = {c["id"] for c in needs + used_by}
    others = [c for c in all_concepts if c["id"] != concept["id"] and c["id"] not in rel]
    extra = [r for c in needs for r in c["ranges"]] if mode == "task" else []
    # 2단계: 여러 문서면 짧은 글 문서(지시문)도 발췌에 넣어 레슨·루브릭이 요구 사항 줄을 인용할 수 있게
    if len(src.documents) > 1:
        extra = list(extra) + [(d.start + 1, d.end) for d in src.documents if d.kind == "text" and d.end - d.start <= 80]
    # v3-3: 큰 원문·폴더 과제는 근거 줄 밖의 관련 조각(다른 파일의 정의·호출 관계·지시문의 해당 절)을 검색해 함께 보여 줌
    rag = await retrieve_context(llm, src, concept, budget=settings.retrieve_budget_bundle)
    excerpt, note, kept = bundle_excerpt(src, concept, instructions, extra, rag.ranges() if rag is not None else None)
    if rag is not None:
        rag.pieces = rag.pieces[:kept]          # 예산 때문에 뺀 조각은 '참고한 곳'에도 넣지 않음
    if rag is not None and rag.pieces:
        note += " + 검색으로 찾은 관련 조각(다른 파일의 정의·호출 관계·지시문 해당 부분, 전역 줄 번호 그대로)"
    base_system = {"task": getattr(P, genre_of(concept).task_system), "prereq": P.PREREQ_SYSTEM}.get(mode, P.BUNDLE_SYSTEM)
    base_system = P.with_docs(base_system, src)
    lnote = P.lang_note(src.lang)
    # 루브릭 근거로 허용할 추가 범위: 앞의 마크다운 안내 셀 + (선행 개념이면) 그것을 쓰는 TODO 범위
    allowed_extra = context_ranges(src, concept) + [tuple(r) for c in used_by for r in c["ranges"]]
    if settings.rubric_grounding == "excerpt":
        # 모델에게 보여 준 줄을 인용한 포인트는 근거가 있는 것으로 본다. CAS 검증에서 '근거 줄이 범위 밖' 반려
        # 74건이 모두 보여 준 줄 안이었다 (번호를 지어낸 경우 0건). 보여 주지 않은 줄은 여전히 반려된다.
        allowed_extra += excerpt_ranges(excerpt)
    keep: dict = {}
    reasons: list[str] = []
    last_v: Verdict | None = None
    total = max_attempts or (1 + max(0, settings.max_regen))
    fake_meta = {"concept": concept, "n_lines": src.n_lines, "lines": src.lines}
    src_chars = {ch for ln in src.lines for ch in ln if ord(ch) > 0x2FFF}  # 원문에 있는 한자는 허용
    problem = "\n".join(ln for s_, e_ in concept["ranges"] for ln in src.lines[s_ - 1:e_])   # A단계 유출 규칙용 문제 진술
    calc = concept_calc(src, concept) if mode == "task" else []   # B단계: 데이터 분석 문항의 계산 표
    verify = None   # v3-1: 계산 글 문제의 검산 (격리 실행기). 학생 요청 재생성은 이전 검산을 그대로 씀
    if mode == "task" and regen is None:
        from .verify import make_verify
        verify = await make_verify(llm, src, concept, problem, job_id=job_id)
    src_text = "\n".join(src.lines)   # C단계: 조문 번호가 원문에 있는지
    if calc:   # 데이터 요약 줄의 수(평균 등)와 과제 글에 주어진 수(이론값·장치 값)는 학생도 보는 값이라 유출로 세지 않음
        problem += "\n" + "\n".join(ln for d in src.documents for ln in src.lines[d.start - 1:d.end])
    for attempt in range(1, total + 1):
        if attempt > 1 and on_regen:
            await on_regen(attempt)
        system = base_system + lnote
        if mode == "default":
            user = P.bundle_user(concept, others, excerpt, note, goal, instructions, reasons or None)
        else:
            user = P.solve_bundle_user(concept, others, needs, used_by, excerpt, note, goal, instructions, reasons or None)
        keep = {}
        if regen is not None:
            keep = dict(regen.get("keep") or {})
            if "lesson" in keep and "rubric" in keep:
                system = base_system + P.HINTS_ONLY_SYSTEM[len(P.BUNDLE_SYSTEM):] + lnote
                user += "\n\n확정된 레슨:\n" + json.dumps(keep["lesson"], ensure_ascii=False)
                user += "\n\n확정된 루브릭:\n" + json.dumps(keep["rubric"], ensure_ascii=False)
            elif "lesson" in keep:
                system = base_system + P.RUBRIC_ONLY_SYSTEM[len(P.BUNDLE_SYSTEM):] + lnote
                user += "\n\n확정된 레슨:\n" + json.dumps(keep["lesson"], ensure_ascii=False)
            elif "rubric" in keep:
                system = base_system + P.LESSON_ONLY_SYSTEM[len(P.BUNDLE_SYSTEM):] + lnote
                user += "\n\n확정된 루브릭:\n" + json.dumps(keep["rubric"], ensure_ascii=False)
            user += "\n\n" + regen["note"]
        elif attempt > 1 and settings.regen_scope == "component" and last_v and last_v.bundle:
            if last_v.failed_parts == {"rubric"}:
                keep = {"lesson": last_v.bundle["lesson"]}
                system = base_system + P.RUBRIC_ONLY_SYSTEM[len(P.BUNDLE_SYSTEM):] + lnote
                user += "\n\n확정된 레슨:\n" + json.dumps(keep["lesson"], ensure_ascii=False)
            elif last_v.failed_parts == {"lesson"}:
                keep = {"rubric": last_v.bundle["rubric"], "hints": last_v.bundle["hints"]}
                system = base_system + P.LESSON_ONLY_SYSTEM[len(P.BUNDLE_SYSTEM):] + lnote
                user += "\n\n확정된 루브릭:\n" + json.dumps(keep["rubric"], ensure_ascii=False)
        res = await call_json(llm, system, user, purpose="bundle_request" if regen is not None else "bundle" if attempt == 1 else "bundle_regen",
                              schema_hint=BUNDLE_SCHEMA, max_tokens=settings.max_tokens_bundle,
                              temperature=settings.temp_gen, reasoning=settings.reasoning_gen,
                              job_id=job_id, concept_id=concept["id"], attempt=attempt,
                              fake_meta={**fake_meta, "attempt": attempt, "mode": mode})
        if res.obj is None:
            reasons = [res.error or "JSON 파싱 불가"]
            last_v = None
            if on_attempt:
                await on_attempt(AttemptRecord(attempt, "reject", reasons, res.fixes, res.raw), None)
            continue
        v = validate_bundle(res.obj, concept, src.n_lines, settings.validation, ok_bundles, keep, src_chars,
                            allowed_extra, mode, settings.hint_leak_limit, problem, calc, src_text, regen is not None)
        if not v.ok and v.bundle and v.reasons and all(x.startswith(LANG_REASON_PREFIX) for x in v.reasons):
            fixed = await repair_language(llm, v.bundle, src_chars, job_id=job_id, concept_id=concept["id"], attempt=attempt)
            if fixed is not None:
                v2 = validate_bundle(fixed, concept, src.n_lines, settings.validation, ok_bundles, keep, src_chars,
                                     allowed_extra, mode, settings.hint_leak_limit, problem, calc, src_text, regen is not None)
                if v2.ok:
                    v2.absorbed = v.absorbed + ["lang_fix"]
                    v = v2
        if not v.ok and attempt == total and v.bundle and v.reasons and all(x.startswith(PROOF_LEAK_PREFIX) for x in v.reasons):
            # A단계: 마지막 시도까지 증명 식 변형 유출로만 반려 → 그 식을 지우고 다시 검증 (A2 실측: p3 '2^{k+1} = 2·2^k'를 매번 씀)
            v2 = validate_bundle(redact_derivations(v.bundle, problem), concept, src.n_lines, settings.validation, ok_bundles, keep,
                                 src_chars, allowed_extra, mode, settings.hint_leak_limit, problem, calc, src_text, regen is not None)
            if v2.ok:
                v2.absorbed = v.absorbed + ["proof_redact"]
                v = v2
        if not v.ok and any(f.startswith("truncated") for f in res.fixes) and res.finish_reason != "length":
            # 잘리지 않았는데 괄호 닫기로만 읽힌 출력이 검증에서 떨어짐 → 중간이 깨진 JSON. 엉뚱한 사유 대신 정확한 사유로 반려
            v.reasons = [JSON_SYNTAX_REASON]
            v.failed_parts = {"lesson", "rubric"}
        if v.ok and verify and verify.get("ok"):   # v3-1: 레슨·힌트에 검산 값(정답)이 있으면 반려
            from .verify import verify_leaks
            texts = [b.get("text") for b in (v.bundle.get("lesson") or {}).get("blocks", []) if isinstance(b.get("text"), str)]
            texts += [h for h in v.bundle.get("hints") or [] if isinstance(h, str)]
            hit = verify_leaks(texts, verify, problem)
            if hit:
                v.ok = False
                v.reasons.append(f"레슨이나 힌트에 최종 답 값이 있습니다 ({hit[0]} ≈ {hit[1]}). 값은 학생이 계산하게 하고, 방법과 순서만 안내하세요.")
                v.failed_parts = {"lesson"}
        if on_attempt:
            await on_attempt(AttemptRecord(attempt, "ok" if v.ok else "reject", v.reasons,
                                           res.fixes + v.absorbed, res.raw), v)
        if v.ok:
            if calc:
                v.bundle["rubric"]["calc"] = calc   # 채점·점검에서만 씀 (레슨에는 없음)
            if verify:
                v.bundle["rubric"]["verify"] = verify   # 학생에게 보여 주지 않음 (calc와 같은 취급)
            if rag is not None and rag.pieces:   # v3-3: 참고한 곳 (화면 "참고한 곳", 규약 Bundle.context)
                v.bundle["context"] = rag.as_context()
            return v.bundle, [], attempt
        reasons, last_v = v.reasons[:8], v
    return None, reasons, total


def concept_calc(src: Source, concept: dict) -> list[dict]:
    """B단계: 개념의 ops를 원본 표로 계산 → [{op, args, values, text, table}] (계산 못 한 연산은 error만).
    표는 ops의 열 이름이 모두 있는 첫 데이터 문서."""
    from .stats import StatsError, compute, expr_columns, parse_op
    tables = getattr(src, "tables", None) or {}
    if concept.get("genre") not in ("data", "lab") or not concept.get("ops") or not tables:
        return []
    out = []
    for o in concept["ops"]:
        try:
            op = parse_op(o)
        except StatsError as e:
            out.append({"op": o, "error": str(e)})
            continue
        cols = [x for k, v in op.args.items() if k not in ("true", "groups") for x in (v if isinstance(v, list) else [v]) if x]

        def has(h, c):   # 열 이름 또는 열로 된 식 (실험 보고서: 4*pi^2*L/T^2)
            try:
                return c.lower() in [x.strip().lower() for x in h] or bool(expr_columns(c, h))
            except StatsError:
                return False
        name = next((n for n, (h, _) in tables.items() if all(has(h, c) for c in cols)), None)
        if name is None:
            out.append({"op": o, "error": "열 이름이 데이터에 없습니다: " + ", ".join(cols)})
            continue
        try:
            r = compute(op, *tables[name])
            r["table"] = name
            out.append(r)
        except StatsError as e:
            out.append({"op": o, "error": str(e)})
    return out


__all__ = ["ExtractResult", "finalize_solve", "extract_concepts", "generate_bundle", "ExtractError", "LLMError", "estimate_tokens", "plan_parts"]
