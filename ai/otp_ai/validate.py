"""개념 정규화와 번들 검증 (운영.md §4.1). 반려 / 흡수 2등급.

LLM 출력이 어떤 모양이든 예외 없이 결과를 돌려준다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .genres import LANG_NAME, TRANSLATE_PAT, genre_of, norm_genre, target_lang

BLOCK_TYPES = {"explain", "code_ref", "math", "pitfall", "check",
               "requirement", "io", "tools", "approach", "link",          # 과제 해결 모드
               "strategy", "goals"}                                       # A단계: 증명 (증명 전략, 보여야 할 것)
ROLES = {"task", "prereq"}
CATEGORIES = ("requirement", "io", "steps", "caution")       # 코드 task (genres.GENRES["code"].rubric_cats와 같음)
CATEGORY_LABEL = {"requirement": "요구사항", "io": "입출력", "steps": "핵심 단계", "caution": "주의점", "concept": "핵심 개념",
                  "setup": "가정·기호", "completeness": "빠짐없음", "conclusion": "결론",
                  "method": "분석 방법", "assumption": "가정 확인", "interpret": "결과 해석", "limit": "한계",
                  "structure": "보고서 구성", "result": "결과·비교", "error": "오차 분석",
                  "claim": "핵심 주장", "evidence": "근거", "accuracy": "정확성", "evaluation": "평가",
                  "issue": "쟁점", "rule": "기준", "application": "적용",
                  "constraint": "제약·최적화", "rationale": "설계 이유", "coverage": "요구 항목", "feasibility": "실현 가능성", "clarity": "구성·메시지"}
#   setup·completeness·conclusion: 증명(A단계), method·assumption·interpret·limit: 데이터 분석(B단계)
CATEGORIES_Q = ("requirement", "concept", "steps", "caution")   # 2단계: 글 문제 (genres.GENRES["question"]과 같음, 호환용)
GENERAL_MAX_RATIO = 2 / 3                                         # 글 문제에서 일반 지식(basis=general) 포인트 상한 (유형별: Genre.general_max)
_CAT_ALIAS = {"concept": "concept", "concepts": "concept", "핵심 개념": "concept", "개념": "concept", "theory": "concept",
              "requirement": "requirement", "requirements": "requirement", "요구사항": "requirement", "요구": "requirement",
              "goal": "requirement", "io": "io", "입출력": "io", "shape": "io", "input_output": "io", "inputs": "io",
              "steps": "steps", "step": "steps", "핵심 단계": "steps", "단계": "steps", "approach": "steps", "algorithm": "steps",
              "caution": "caution", "주의점": "caution", "주의": "caution", "pitfall": "caution", "pitfalls": "caution",
              "edge_case": "caution", "warning": "caution",
              "setup": "setup", "가정": "setup", "가정·기호": "setup", "assumption": "setup", "assumptions": "setup",
              "definitions": "setup", "notation": "setup", "completeness": "completeness", "빠짐없음": "completeness",
              "완전성": "completeness", "base_case": "completeness", "기저": "completeness", "cases": "completeness",
              "conclusion": "conclusion", "결론": "conclusion",
              "method": "method", "분석 방법": "method", "interpret": "interpret", "interpretation": "interpret",
              "결과 해석": "interpret", "해석": "interpret", "limit": "limit", "limitation": "limit", "limitations": "limit", "한계": "limit",
              "structure": "structure", "보고서 구성": "structure", "구성": "structure", "result": "result", "results": "result",
              "결과": "result", "error": "error", "errors": "error", "오차": "error", "오차 분석": "error",
              "claim": "claim", "claims": "claim", "핵심 주장": "claim", "주장": "claim", "evidence": "evidence", "근거": "evidence",
              "accuracy": "accuracy", "정확성": "accuracy", "evaluation": "evaluation", "평가": "evaluation", "critique": "evaluation",
              "비평": "evaluation", "issue": "issue", "issues": "issue", "쟁점": "issue", "rule": "rule", "rules": "rule", "기준": "rule",
              "원칙": "rule", "application": "application", "analysis": "application", "적용": "application",
              "constraint": "constraint", "constraints": "constraint", "제약": "constraint", "normalization": "constraint",
              "rationale": "rationale", "이유": "rationale", "근거 이유": "rationale", "coverage": "coverage", "항목": "coverage",
              "feasibility": "feasibility", "실현 가능성": "feasibility", "clarity": "clarity", "구성": "clarity", "명확성": "clarity"}


def _cat(raw: object, concept: dict) -> str | None:
    """루브릭 범주 이름 → 표준 이름. 이 유형의 범주 이름이면 그대로(데이터 분석의 assumption은 증명의 setup이 아님)."""
    t = _txt(raw).lower().strip()
    if t in genre_of(concept).rubric_cats:
        return t
    return _CAT_ALIAS.get(t)
_FENCE_CODE = re.compile(r"```[^\n]*\n(.*?)```", re.S)
KINDS = {"todo", "done", "theory", "question"}
_RANGE_STR = re.compile(r"L?\s*(\d+)\s*(?:[-~–:,]|to)\s*L?\s*(\d+)|L?\s*(\d+)")


# ------------------------------------------------------------------ 줄 범위

def parse_range(v: Any) -> tuple[int, int] | None:
    """[s,e] / [n] / n / "L12-L30" / {"start":..,"end":..} → (s,e) 정렬됨. 해석 불가면 None."""
    try:
        if isinstance(v, bool):
            return None
        if isinstance(v, (int, float)):
            n = int(v)
            return (n, n)
        if isinstance(v, str):
            m = _RANGE_STR.search(v)
            if not m:
                return None
            if m.group(1):
                a, b = int(m.group(1)), int(m.group(2))
            else:
                a = b = int(m.group(3))
            return (min(a, b), max(a, b))
        if isinstance(v, dict):
            a = v.get("start", v.get("from", v.get("s")))
            b = v.get("end", v.get("to", v.get("e", a)))
            if a is None:
                return None
            a, b = int(a), int(b)
            return (min(a, b), max(a, b))
        if isinstance(v, (list, tuple)):
            if not v:
                return None
            if len(v) == 1:
                return parse_range(v[0])
            if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v[:2]):
                a, b = int(v[0]), int(v[1])
                return (min(a, b), max(a, b))
            if isinstance(v[0], str) and isinstance(v[1], str) and v[0].strip().lstrip("L").isdigit():
                a, b = int(v[0].strip().lstrip("L")), int(v[1].strip().lstrip("L"))
                return (min(a, b), max(a, b))
    except (ValueError, TypeError, OverflowError):
        return None
    return None


def parse_ranges(v: Any) -> list[tuple[int, int]]:
    """여러 범위. [[1,2],[5,9]] / [1,2] / "L1-L2, L5-L9" 모두 허용."""
    if isinstance(v, str):
        out = []
        for part in re.split(r"[;,/]|\band\b", v):
            r = parse_range(part)
            if r:
                out.append(r)
        return out
    if isinstance(v, (list, tuple)) and v and all(isinstance(x, (list, tuple, dict, str)) for x in v):
        return [r for x in v if (r := parse_range(x))]
    r = parse_range(v)
    return [r] if r else []


def clamp(r: tuple[int, int], n: int) -> tuple[tuple[int, int] | None, bool]:
    """원문 [1,n]으로 자름. → (범위 또는 None(완전히 밖), 잘렸는지)."""
    s, e = r
    if e < 1 or s > n:
        return None, True
    s2, e2 = max(1, s), min(n, e)
    return (s2, e2), (s2, e2) != (s, e)


def overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def line_set(ranges: list[tuple[int, int]]) -> set[int]:
    out: set[int] = set()
    for s, e in ranges:
        out.update(range(s, e + 1))
    return out


def _txt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "\n".join(_txt(x) for x in v if _txt(x))
    if isinstance(v, dict):
        for k in ("text", "content", "body", "value", "note", "latex", "description"):
            if k in v:
                return _txt(v[k])
    return ""


_LATEX_NOISE = re.compile(r"\\(left|right|big|Big|bigg|Bigg|displaystyle|,|;|!|:|quad|qquad)(?![A-Za-z])|[${}]")


def latex_norm(s: str) -> str:
    """v2-0-5: 유출·중복 비교용 수식 정규화. `$x^{2}$`와 `x^2`, `\\left(`와 `(`를 같게 본다.
    수식 표기($·역슬래시)가 없는 글은 그대로 (v1 비교 결과가 바뀌지 않게)."""
    if "$" not in s and "\\" not in s:
        return s
    s = _LATEX_NOISE.sub("", s)
    return s.replace("\\cdot", "*").replace("\\times", "*").replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")


def _grams(s: str) -> set[str]:
    s = re.sub(r"\s+", "", latex_norm(s).lower())
    return {s[i:i + 3] for i in range(max(0, len(s) - 2))} or {s}


def similarity(a: str, b: str) -> float:
    ga, gb = _grams(a), _grams(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / len(ga | gb)


# ------------------------------------------------------------------ 개념 정규화

def normalize_concepts(obj: Any, n_lines: int, max_concepts: int) -> tuple[list[dict], str | None, list[str]]:
    """LLM 개념 추출 출력 → (개념 목록[id 없음], 제목, 흡수 내역)."""
    notes: list[str] = []
    if isinstance(obj, list):
        obj = {"concepts": obj}
    if not isinstance(obj, dict):
        return [], None, ["not_object"]
    title = _txt(obj.get("title"))[:60] or None
    raw = obj.get("concepts") or obj.get("tasks") or obj.get("items") or []
    if isinstance(raw, dict):
        raw = list(raw.values())
    if not isinstance(raw, list):
        return [], title, ["concepts_not_list"]
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            notes.append("drop_non_object")
            continue
        name = _txt(item.get("name") or item.get("title") or item.get("concept"))[:80]
        if not name:
            notes.append("drop_no_name")
            continue
        ranges_raw = item.get("ranges", item.get("lines", item.get("range", item.get("source_range"))))
        ranges = []
        for r in parse_ranges(ranges_raw):
            c, cut = clamp(r, n_lines)
            if cut:
                notes.append(f"clamp:{name}")
            if c:
                ranges.append(c)
        if not ranges:
            notes.append(f"drop_no_range:{name}")
            continue
        ranges = _merge_ranges(ranges)[:4]
        kind = _txt(item.get("kind") or item.get("type")).lower()
        if kind not in KINDS:
            kind = "todo" if "todo" in kind or "미완" in kind else "done"
        role = _txt(item.get("role")).lower()
        role = role if role in ROLES else ("task" if role in ("todo", "tasks") else ("prereq" if "pre" in role else None))
        needs = item.get("needs") or item.get("depends_on") or []
        needs = [t for x in (needs if isinstance(needs, list) else [needs]) if (t := _txt(x))][:4]
        c = {"name": name, "summary": _txt(item.get("summary") or item.get("description"))[:200],
             "kind": kind, "ranges": ranges, "role": role, "needs": needs}
        if (g := norm_genre(item.get("genre"))):   # v2-0-2: 글 문제의 과제 유형 (목록 밖 값은 버리고 나중에 규칙으로)
            c["genre"] = g
        ops = item.get("ops")
        if ops:   # B단계: 데이터 분석 문항이 원하는 연산 (읽을 수 있는 것만, 최대 4개)
            from .stats import StatsError, parse_op
            good = []
            for o in (ops if isinstance(ops, list) else [ops]):
                try:
                    parse_op(_txt(o))
                    good.append(_txt(o))
                except StatsError:
                    continue
            if good:
                c["ops"] = good[:4]
        out.append(c)
    out = dedupe_concepts(out, notes)
    if len(out) > max_concepts:
        notes.append(f"truncate:{len(out)}->{max_concepts}")
        out = out[:max_concepts]
    return out, title, notes


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    rs = sorted(ranges)
    merged: list[list[int]] = []
    for s, e in rs:
        if merged and s <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged]


def dedupe_concepts(cs: list[dict], notes: list[str]) -> list[dict]:
    """이름이 같거나, 줄 범위가 거의 같은 개념은 하나로 합친다."""
    out: list[dict] = []
    for c in cs:
        lines_c = line_set(c["ranges"])
        dup = None
        for o in out:
            if o["name"].strip().lower() == c["name"].strip().lower():
                dup = o
                break
            lines_o = line_set(o["ranges"])
            inter = len(lines_c & lines_o)
            if inter and inter / max(1, min(len(lines_c), len(lines_o))) > 0.9 \
                    and similarity(o["name"], c["name"]) > 0.3:
                dup = o
                break
        if dup:
            dup["ranges"] = _merge_ranges(dup["ranges"] + c["ranges"])[:4]
            if c.get("role") == "task" or c.get("kind") == "todo":   # 과제 쪽을 우선
                dup["role"], dup["kind"] = c.get("role") or dup.get("role"), "todo"
            dup["needs"] = list(dict.fromkeys((dup.get("needs") or []) + (c.get("needs") or [])))[:4]
            notes.append(f"merge_dup:{c['name']}->{dup['name']}")
        else:
            out.append(c)
    return out


# ------------------------------------------------------------------ 번들 검증

@dataclass
class Verdict:
    ok: bool
    reasons: list[str] = field(default_factory=list)      # 반려 사유 (모델에 다시 보낼 문장)
    absorbed: list[str] = field(default_factory=list)     # 흡수 내역 (로그용)
    failed_parts: set[str] = field(default_factory=set)   # lesson / rubric
    lang_chars: set[str] = field(default_factory=set)     # 섞인 한자 (언어 수리용)
    bundle: dict | None = None


def normalize_lesson(obj: Any, concept: dict, n_lines: int, level: str, v: Verdict, mode: str = "default") -> dict:
    if not isinstance(obj, dict):
        obj = {"blocks": obj} if isinstance(obj, list) else {}
    blocks_raw = obj.get("blocks") or obj.get("content") or []
    if not isinstance(blocks_raw, list):
        blocks_raw = [blocks_raw]
    blocks: list[dict] = []
    for b in blocks_raw:
        if isinstance(b, str):
            b = {"type": "explain", "text": b}
        if not isinstance(b, dict):
            v.absorbed.append("drop_block_non_object")
            continue
        t = _txt(b.get("type")).lower().replace("-", "_")
        if t in ("code", "coderef", "code_reference", "source"):
            t = "code_ref"
        if t in ("latex", "equation", "formula"):
            t = "math"
        if t in ("warning", "caution", "mistake"):
            t = "pitfall"
        if t in ("question", "quiz", "self_check"):
            t = "check"
        if t in ("requirements", "goal", "task", "요구사항"):
            t = "requirement"
        if t in ("input_output", "inputs_outputs", "shape", "signature", "입출력"):
            t = "io"
        if t in ("tool", "functions", "apis", "도구", "definitions", "definition", "정의"):
            t = "tools"
        if t in ("steps", "plan", "solution_direction", "풀이", "풀이_방향"):
            t = "approach"
        if t in ("usage", "used_in", "connection"):
            t = "link"
        if t in ("proof_strategy", "method", "전략", "증명 전략"):
            t = "strategy"
        if t in ("show", "to_show", "must_show", "보여야 할 것", "목표"):
            t = "goals"
        if t not in BLOCK_TYPES:
            v.absorbed.append(f"unknown_block:{t or '?'}")
            text = _txt(b)
            if text:
                blocks.append({"type": "explain", "text": text})
            continue
        if t == "code_ref":
            r = parse_range(b.get("lines", b.get("range", b.get("line"))))
            if not r:
                v.absorbed.append("drop_code_ref_no_lines")
                continue
            c, cut = clamp(r, n_lines)
            if c is None or (cut and level == "strict"):
                v.reasons.append(f"code_ref 줄 범위 L{r[0]}-L{r[1]}가 원문(1~{n_lines}줄) 밖입니다.")
                v.failed_parts.add("lesson")
                continue
            if cut:
                v.absorbed.append(f"clamp_code_ref:{r}->{c}")
            blocks.append({"type": "code_ref", "file": b.get("file") if isinstance(b.get("file"), str) else None,
                           "lines": list(c), "note": _txt(b.get("note") or b.get("text"))})
        elif t == "io":
            def rows(x: Any) -> list[dict]:
                if isinstance(x, dict):
                    x = [x]
                if not isinstance(x, list):
                    return []
                out_rows = []
                for r in x:
                    if isinstance(r, str):
                        r = {"desc": r}
                    if isinstance(r, dict):
                        row = {k: _txt(r.get(k)) for k in ("name", "type", "shape", "desc")}
                        if any(row.values()):
                            out_rows.append(row)
                return out_rows[:8]
            blk = {"type": "io", "inputs": rows(b.get("inputs")), "outputs": rows(b.get("outputs")),
                   "note": _txt(b.get("note") or b.get("text"))}
            if not (blk["inputs"] or blk["outputs"] or blk["note"]):
                v.absorbed.append("drop_empty_io")
                continue
            blocks.append(blk)
        elif t == "tools":
            items = b.get("items") or b.get("tools") or []
            items = items if isinstance(items, list) else [items]
            rows_t = []
            for it in items:
                if isinstance(it, str):
                    it = {"name": it}
                if isinstance(it, dict) and _txt(it.get("name")):
                    rows_t.append({"name": _txt(it.get("name"))[:80], "why": _txt(it.get("why") or it.get("desc"))})
            text = _txt(b.get("text"))
            if not rows_t and not text:
                v.absorbed.append("drop_empty_tools")
                continue
            blocks.append({"type": "tools", "items": rows_t[:8], "text": text})
        elif t in ("approach", "goals"):
            steps = b.get("steps") or b.get("items")
            if not isinstance(steps, list):
                steps = [x for x in re.split(r"\n+|(?<=[.!?다요])\s+(?=\d+[.)])", _txt(steps or b.get("text")))]
            steps = [re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", t2) for x in steps if (t2 := _txt(x))]
            if not steps:
                v.absorbed.append(f"drop_empty_{t}")
                continue
            blocks.append({"type": t, "steps": steps[:8]})
        elif t == "math":
            latex = _txt(b.get("latex") or b.get("text") or b.get("math"))
            if not latex:
                v.absorbed.append("drop_empty_math")
                continue
            blocks.append({"type": "math", "latex": latex.strip().strip("$").strip()})
        else:
            text = _txt(b.get("text") or b.get("content"))
            if not text:
                v.absorbed.append(f"drop_empty_{t}")
                continue
            blocks.append({"type": t, "text": text})
    have = {b["type"] for b in blocks}
    if mode == "task":   # v2-0: 필수 블록은 유형 프로파일 (코드: io 포함, 글 문제: io 없음)
        g = genre_of(concept)
        need = list(g.lesson_need) + (["tools", "pitfall"] if level == "strict" else [])
        missing = [t for t in need if t not in have]
        if missing:
            v.reasons.append(f"{g.lesson_label}에 필수 블록이 없습니다: {', '.join(missing)} "
                             f"(순서: {g.lesson_order}).")
            v.failed_parts.add("lesson")
        for t in ("tools", "pitfall"):
            if t not in have and level != "strict":
                v.absorbed.append(f"missing_block:{t}")
    elif not have & {"explain", "requirement"}:
        v.reasons.append("lesson.blocks에 내용이 있는 explain 블록이 하나도 없습니다.")
        v.failed_parts.add("lesson")
    if mode == "prereq" and "link" not in have:
        v.absorbed.append("missing_block:link")
    if level == "strict" and not any(b["type"] == "code_ref" for b in blocks):
        v.reasons.append("lesson에 원문을 가리키는 code_ref 블록이 없습니다.")
        v.failed_parts.add("lesson")
    title = _txt(obj.get("title"))[:80] or concept["name"]
    return {"concept_id": concept["id"], "title": title, "blocks": blocks}


def _is_core(x: Any) -> bool:
    return x is True or _txt(x).lower() in ("true", "yes", "1", "core", "핵심")


def max_core(n: int) -> int:
    """핵심(core) 포인트 상한: 1~2개, 전체의 절반 이하 (포인트 3개면 1개)."""
    return min(2, max(1, n // 2))


def fix_core(points: list[dict], absorbed: list[str]) -> None:
    """core 표시 정리 (반려하지 않고 흡수): 없으면 첫 포인트(= 무엇을 하는지), 상한을 넘으면 앞에서부터 상한까지만."""
    if not points:
        return
    flagged = [p for p in points if p.get("core")]
    if not flagged:
        points[0]["core"] = True
        absorbed.append("default_core")
    elif len(flagged) > max_core(len(points)):
        for p in flagged[max_core(len(points)):]:
            p["core"] = False
        absorbed.append(f"trim_core:{len(flagged)}")
    for p in points:
        p["core"] = bool(p.get("core"))


def normalize_rubric(obj: Any, concept: dict, lesson: dict, n_lines: int, level: str, v: Verdict,
                     extra_allowed: list[tuple[int, int]] | None = None, mode: str = "default") -> dict:
    if not isinstance(obj, dict):
        obj = {}
    task = _txt(obj.get("task") or obj.get("prompt") or obj.get("question"))
    if not task:
        if level == "strict":
            v.reasons.append("rubric.task(설명 과제 문장)가 없습니다.")
            v.failed_parts.add("rubric")
        task = f"{concept['name']}을(를) 자기 말로 설명해 보세요."
        v.absorbed.append("default_task")
    allowed = [tuple(b["lines"]) for b in lesson.get("blocks", []) if b["type"] == "code_ref"]
    allowed += [tuple(r) for r in concept["ranges"]]
    allowed += [tuple(r) for r in (extra_allowed or [])]   # 예: 노트북에서 개념 바로 앞의 마크다운 안내 셀
    pts_raw = obj.get("points") or obj.get("key_points") or []
    if not isinstance(pts_raw, list):
        pts_raw = [pts_raw]
    points: list[dict] = []
    for p in pts_raw:
        if isinstance(p, str):
            p = {"text": p}
        if not isinstance(p, dict):
            continue
        text = _txt(p.get("text") or p.get("point"))
        if not text:
            v.absorbed.append("drop_empty_point")
            continue
        r = parse_range(p.get("lines", p.get("range", p.get("line"))))
        question = mode == "task" and genre_of(concept).general_basis
        if question and (_txt(p.get("basis")).lower() == "general" or r is None):
            # 2단계: 원문 밖 일반 지식. 줄은 문제 진술(개념 첫 범위)에 묶어 두고 basis로 구분한다
            pt = {"text": text, "lines": list(concept["ranges"][0]), "basis": "general"}
            pt["core"] = _is_core(p.get("core"))
            cat = _cat(p.get("category") or p.get("type"), concept)
            if cat:
                pt["category"] = cat
            points.append(pt)
            continue
        if r is None:
            if level == "lenient":
                r = tuple(concept["ranges"][0])
                v.absorbed.append("point_default_lines")
            else:
                v.reasons.append(f"루브릭 포인트 '{text[:30]}'에 근거 줄 범위(lines)가 없습니다.")
                v.failed_parts.add("rubric")
                continue
        c, cut = clamp(r, n_lines)
        if c is None or (cut and level == "strict"):
            v.reasons.append(f"루브릭 포인트 '{text[:30]}'의 줄 범위 L{r[0]}-L{r[1]}가 원문 밖입니다.")
            v.failed_parts.add("rubric")
            continue
        if not any(overlaps(c, a) for a in allowed):
            if level == "lenient":
                v.absorbed.append(f"drop_point_outside:{c}")
                continue
            v.reasons.append(f"루브릭 포인트 '{text[:30]}'의 줄 범위 L{c[0]}-L{c[1]}가 레슨의 code_ref 범위나 개념 범위와 겹치지 않습니다.")
            v.failed_parts.add("rubric")
            continue
        pt = {"text": text, "lines": list(c)}
        pt["core"] = _is_core(p.get("core"))
        if question:
            pt["basis"] = "source"
        cat = _cat(p.get("category") or p.get("type"), concept)
        if cat:
            pt["category"] = cat
        points.append(pt)
    if mode == "task":
        lo, hi = (4, 6) if level == "strict" else (3, 7)
    elif mode == "prereq":
        lo, hi = (2, 4) if level == "strict" else (2, 6)
    else:
        lo, hi = (3, 5) if level == "strict" else (2, 6)
    if len(points) > hi and level != "strict":
        v.absorbed.append(f"truncate_points:{len(points)}")
        points = points[:hi]
    if not (lo <= len(points) <= hi) and "rubric" not in v.failed_parts:
        v.reasons.append(f"유효한 루브릭 포인트가 {len(points)}개입니다. {max(lo, 3)}~5개가 필요합니다.")
        v.failed_parts.add("rubric")
    g = genre_of(concept)
    cats = g.rubric_cats
    if mode == "task" and points:
        if len(points) == 4 and not any("category" in p for p in points):
            for p, cat in zip(points, cats):   # 범주 없이 4개면 순서대로 붙임
                p["category"] = cat
            v.absorbed.append("category_by_order")
        for p in points:
            p.setdefault("category", "steps")
            if p["category"] not in cats:   # 글 문제에 io, 코드 TODO에 concept → 가까운 범주로 (유형 프로파일)
                p["category"] = g.cat_remap.get(p["category"], "steps")
        missing = [CATEGORY_LABEL[c] for c in cats if c not in g.optional_cats and not any(p["category"] == c for p in points)]
        if missing and "rubric" not in v.failed_parts:
            v.reasons.append(f"루브릭에 다음 범주의 포인트가 없습니다: {', '.join(missing)}. "
                             f"{' / '.join(c for c in cats if c not in g.optional_cats)} 범주가 모두 1개 이상 있어야 합니다.")
            v.failed_parts.add("rubric")
    if mode == "task" and g.general_basis and points and "rubric" not in v.failed_parts:
        n_gen = sum(p.get("basis") == "general" for p in points)
        if n_gen == len(points):
            v.reasons.append("모든 포인트가 일반 지식(basis=general)입니다. 문제 진술 줄을 근거로 하는 source 포인트가 1개 이상 있어야 합니다.")
            v.failed_parts.add("rubric")
        elif n_gen > len(points) * g.general_max:
            v.reasons.append(f"일반 지식(basis=general) 포인트가 {n_gen}/{len(points)}개로 너무 많습니다. 원문(문제 진술·지시문)을 근거로 하는 포인트를 늘리세요.")
            v.failed_parts.add("rubric")
    for i, p in enumerate(points, 1):
        p["id"] = f"p{i}"
    fix_core(points, v.absorbed)
    mis = obj.get("misconceptions") or []
    if not isinstance(mis, list):
        mis = [mis]
    mis = [t for m in mis if (t := _txt(m))][:3]
    return {"concept_id": concept["id"], "task": task, "points": points, "misconceptions": mis}


def normalize_hints(obj: Any) -> list[str]:
    if isinstance(obj, str):
        obj = [obj]
    if not isinstance(obj, list):
        return []
    return [t for h in obj if (t := _txt(h))][:3]


def text_slots(bundle: dict) -> list[tuple[Any, Any]]:
    """번들 안의 모든 사람용 문자열 위치 (holder, key). holder[key]가 str. 언어 검사·수리·유출 검사에 사용."""
    slots: list[tuple[Any, Any]] = []

    def add_dict(d: dict, keys: tuple[str, ...]) -> None:
        for k in keys:
            if isinstance(d.get(k), str) and d[k]:
                slots.append((d, k))
    for b in (bundle.get("lesson") or {}).get("blocks", []):
        add_dict(b, ("text", "note"))
        for k in ("inputs", "outputs", "items"):
            for row in b.get(k, []) or []:
                if isinstance(row, dict):
                    add_dict(row, ("desc", "why"))
        steps = b.get("steps")
        if isinstance(steps, list):
            slots += [(steps, i) for i, x in enumerate(steps) if isinstance(x, str)]
    r = bundle.get("rubric") or {}
    add_dict(r, ("task",))
    for p in r.get("points", []):
        add_dict(p, ("text",))
    mis = r.get("misconceptions")
    if isinstance(mis, list):
        slots += [(mis, i) for i, x in enumerate(mis) if isinstance(x, str)]
    h = bundle.get("hints")
    if isinstance(h, list):
        slots += [(h, i) for i, x in enumerate(h) if isinstance(x, str)]
    return slots


LANG_REASON_PREFIX = "한국어 문장에 중국어 한자가 섞여 있습니다"


def _is_cjk_ideograph(ch: str) -> bool:
    o = ord(ch)
    return 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF or 0x3040 <= o <= 0x30FF


_INLINE = re.compile(r"`([^`\n]+)`")
# 대입(`a = b`, `x += 1`, 키워드 인자 `p=0.5`는 제외), 제어문(`for i in ...`, `return x`), 인자가 있는 호출(`f(x)`; `f()`·`f(...)`는 제외)
_ASSIGN_CTRL = re.compile(r"[\w\])]\s*(?:[-+*/@%]|//)?=\s(?!=)|[\w\])]\s+(?:[-+*/@%]|//)?=(?!=)"
                          r"|^\s*(?:return\s+\S|for\s+.+\s+in\s|while\s+\S|if\s+.+:)"
                          r"|^\s*(?:if|for|while|switch)\s*\(|\w(?:\+\+|--)|\)\s*=>")   # 1단계: C 계열·JS
_CALL = re.compile(r"\w\((?!\s*(?:\.\.\.)?\s*\))[^)]")
_STMT = re.compile(f"{_ASSIGN_CTRL.pattern}|{_CALL.pattern}")


def inline_code_kinds(text: str) -> tuple[int, int]:
    """코드 블록 밖 인라인 코드 중 (문장처럼 보이는 것 수, 그중 대입·제어문 수). 호출만 있는 것은 뒤 숫자에 안 셈."""
    rest = re.sub(r"```.*?```", " ", text, flags=re.S)
    n = heavy = 0
    for m in _INLINE.finditer(rest):
        c = m.group(1)
        if _ASSIGN_CTRL.search(c):
            n += 1
            heavy += 1
        elif _CALL.search(c):
            n += 1
    return n, heavy


def inline_code_statements(text: str) -> int:
    """코드 블록 밖에서 문장처럼 보이는 인라인 코드 수 (대입·호출·제어문)."""
    return inline_code_kinds(text)[0]


def hint_leaks(text: str, limit: int) -> int:
    """힌트가 정답 코드를 주는지: 문장 같은 인라인 코드가 limit개 이상이고 그중 대입·제어문이 있거나,
    호출만이라도 limit+1개 이상이면 그 개수를 돌려준다 (아니면 0). 호출 이름 두어 개(`model(x)`, `.argmax(dim=1)`)는
    무엇을 쓸지 알려 주는 정도라 통과시킨다. limit<=0이면 검사 안 함."""
    if limit <= 0:
        return 0
    n, heavy = inline_code_kinds(text)
    return n if (n >= limit and heavy >= 1) or n >= limit + 1 else 0


def code_leak_lines(text: str) -> int:
    """답변에 드러난 '코드 줄' 수: 코드 블록의 비어 있지 않은 줄 + 문장처럼 보이는 인라인 코드(대입·호출·제어문)."""
    n = 0
    for m in re.finditer(r"```[^\n]*\n?(.*?)```", text, re.S):
        n += len([ln for ln in m.group(1).splitlines() if ln.strip()])
    return n + inline_code_statements(text)


def validate_bundle(obj: Any, concept: dict, n_lines: int, level: str,
                    ok_bundles: list[dict] | None = None, keep: dict | None = None,
                    source_chars: set[str] | None = None,
                    extra_allowed: list[tuple[int, int]] | None = None, mode: str = "default",
                    hint_leak_limit: int = 0, problem: str = "", calc: list[dict] | None = None,
                    source_text: str = "", strict: bool = False) -> Verdict:
    """obj: 파싱된 LLM 출력. keep: 부분 재생성 시 이미 통과한 구성요소 {"lesson":..} 또는 {"rubric":..,"hints":..},
    v3-0 학생 요청 재생성은 {"lesson":..,"rubric":..}(힌트만 새로)도. strict: 구성요소를 남겨 둔 재생성에서도 정답 문장 유출을 봄.
    problem: 문제 진술 글 (A단계 유출 규칙이 명제·과제 문장을 빼고 비교할 때 씀).
    hint_leak_limit: 미완성 과제의 힌트 하나에 문장 같은 인라인 코드가 이만큼 이상(그중 대입·제어문 포함)이거나
    호출만 limit+1개 이상이면 반려 (0이면 검사 안 함, hint_leaks 참고)."""
    v = Verdict(ok=False)
    if not isinstance(obj, dict):
        v.reasons.append("출력이 JSON 객체가 아닙니다.")
        v.failed_parts |= {"lesson", "rubric"}
        return v
    keep = keep or {}
    if "lesson" in keep:
        lesson = keep["lesson"]
    else:
        lesson_raw = obj.get("lesson")
        if lesson_raw is None and "blocks" in obj:
            lesson_raw = obj
            v.absorbed.append("lesson_flat")
        lesson = normalize_lesson(lesson_raw, concept, n_lines, level, v, mode)
    if "rubric" in keep:
        rubric = keep["rubric"]
        hints = keep.get("hints", []) if "hints" in keep or "lesson" not in keep else normalize_hints(obj.get("hints"))   # v3-0: 힌트만 새로
        if "hints" not in keep and "lesson" in keep:
            keep = {**keep, "hints_new": True}
    else:
        rubric = normalize_rubric(obj.get("rubric"), concept, lesson, n_lines, level, v, extra_allowed, mode)
        hints = normalize_hints(obj.get("hints"))
    new_hints = "rubric" not in keep or "hints_new" in keep   # 이번 출력에서 힌트를 새로 받았는가
    if concept.get("kind") in ("todo", "question") and not hints:
        v.absorbed.append("no_hints")
    if mode == "task" and 0 < len(hints) < 3:
        v.absorbed.append(f"hints_{len(hints)}")

    # 정답 유출: 미완성 과제(todo)의 레슨·힌트에 3줄 이상 코드 블록이 있으면 반려
    if concept.get("kind") == "todo" or mode == "task":
        bundle_tmp = {"lesson": lesson if "lesson" not in keep else {"blocks": []},
                      "rubric": {"points": []}, "hints": hints if new_hints else []}
        for holder, key in text_slots(bundle_tmp):
            for m in _FENCE_CODE.finditer(holder[key]):
                if len([ln for ln in m.group(1).splitlines() if ln.strip()]) >= 3:
                    v.reasons.append("레슨이나 힌트에 정답이 될 수 있는 코드 블록(```)이 있습니다. 코드는 쓰지 말고 말로 안내하세요.")
                    v.failed_parts.add("lesson" if holder is not bundle_tmp["hints"] else "rubric")
                    break
            else:
                continue
            break
        # 인라인 코드로 정답 줄을 그대로 주는 힌트 (예: `dx = probs / N`). 코드 블록 검사로는 못 잡는다.
        if hint_leak_limit > 0 and new_hints and "rubric" not in v.failed_parts:
            for i, ht in enumerate(hints, 1):
                n = hint_leaks(ht, hint_leak_limit)
                if n:
                    v.reasons.append(f"힌트 {i}에 정답 코드처럼 보이는 인라인 코드가 {n}개 있습니다 (예: `x = ...`). "
                                     "코드 대신 무엇을 어떤 순서로 계산할지 말로 안내하세요.")
                    v.failed_parts.add("rubric")
                    break

    # 2단계: 글 문제의 정답 유출 = 레슨·힌트에 채점 포인트(답의 핵심 문장)와 아주 비슷한 문장
    g = genre_of(concept)
    if mode == "task" and "answer_sentence" in g.leak_rules and rubric["points"] and (not keep or strict):
        leak = answer_leaks(lesson, hints, rubric["points"], g.leak_cats)
        if leak:
            v.reasons.append(f"레슨이나 힌트에 채점 포인트와 거의 같은 문장이 있습니다 (\"{leak[:40]}…\"). "
                             "답의 핵심 문장은 쓰지 말고 무엇을 생각할지만 안내하세요.")
            v.failed_parts.add("lesson")
    # A단계: 증명의 식 변형 (등호·부등호가 이어진 식이 두 개 이상, 또는 세 번 이상 이어진 식 하나)
    lk = leak_texts(lesson if "lesson" not in keep else {"blocks": []}, hints if new_hints else [])
    lk_part = "lesson" if "lesson" not in keep else "rubric"
    if mode == "task" and "proof_steps" in g.leak_rules:
        der = derivations(leak_texts(lesson if "lesson" not in keep else {"blocks": []}, hints if new_hints else [],
                                     skip=("tools",)), problem)   # 쓰는 정의·정리(tools)는 식이 있어도 됨
        if len(der) >= 2 or any(n >= 2 for _, n in der):
            v.reasons.append(f"레슨이나 힌트에 증명의 식 변형이 있습니다 (${der[0][0][:40]}$). 식 변형은 학생이 하게 하고, "
                             "무엇을 보여야 하는지와 쓸 정의만 안내하세요.")
            v.failed_parts.add(lk_part)
    # B단계: 데이터 분석의 계산 값 (계수·상관·p값·평균 …). 문제·데이터 요약에 이미 있는 수는 빼고 비교
    if mode == "task" and "data_values" in g.leak_rules and calc:
        req = [b.get("text", "") for b in (lesson if "lesson" not in keep else {"blocks": []}).get("blocks", [])
               if b.get("type") == "requirement" and isinstance(b.get("text"), str)]   # 데이터는 문제 진술에도 결과 값이 없음
        hit = calc_value_leaks(lk + req, calc, problem)
        if hit:
            v.reasons.append(f"레슨이나 힌트에 데이터로 계산한 결과 값이 있습니다 ({hit[0]} ≈ {hit[1]}). 값과 결론은 학생이 계산하게 하고, "
                             "방법과 순서만 안내하세요.")
            v.failed_parts.add(lk_part)
    # D단계: 설계 — 완성 스키마(CREATE TABLE 2개 이상), 최종 논리식(문제 명세와 같은 식)
    if mode == "task" and "full_schema" in g.leak_rules:
        texts = lk + [b.get("text", "") for b in (lesson if "lesson" not in keep else {"blocks": []}).get("blocks", [])
                      if b.get("type") == "requirement" and isinstance(b.get("text"), str)]
        n_create = sum(len(re.findall(r"CREATE\s+TABLE", t, re.I)) for t in texts)
        from .design import check_expressions, check_sequence
        sol = [ok for t in texts for ok, _ in check_expressions(problem, t) if ok]
        sol += [ok for t in texts for cid, ok, _ in check_sequence(problem, t) if cid == "logic_seq" and ok]   # 맞는 다음 상태 식 전부
        if n_create >= 2 or sol:
            v.reasons.append("레슨이나 힌트에 완성된 설계가 있습니다 (" + ("CREATE TABLE 여러 개" if n_create >= 2 else "정답 논리식")
                             + "). 설계 방법과 순서만 안내하세요.")
            v.failed_parts.add(lk_part)
    # C단계: 사례 분석 — 원문에 없는 법령 조문 번호 (지어낸 조문 위험)
    if mode == "task" and "law_cite" in g.leak_rules:
        bad = law_cites([b.get("text", "") for b in (lesson if "lesson" not in keep else {"blocks": []}).get("blocks", [])
                         if isinstance(b.get("text"), str)] + lk
                        + [p.get("text", "") for p in (rubric if "rubric" not in keep else {"points": []}).get("points", [])],
                        source_text)
        if bad:
            v.reasons.append(f"원문에 없는 법령 조문 번호가 있습니다 ({bad[0]}). 조문 번호는 원문에 있는 것만 쓰고, 일반 지식은 '원칙' 수준으로 쓰세요.")
            v.failed_parts.add(lk_part)
    # A단계: 외국어 과제의 목표 언어 글 (번역문·빈칸 답·모범 문단)
    if mode == "task" and "target_text" in g.leak_rules:
        tl = target_lang(problem)
        bad = target_text_leak(lk, problem, tl)
        if bad:
            v.reasons.append(f"레슨이나 힌트에 {LANG_NAME.get(tl, tl)} 문장이 너무 깁니다 (\"{bad[:50]}\"). 과제 문장의 번역·모범 문장은 쓰지 말고, "
                             "예시는 과제와 다른 내용의 6단어 이하 짧은 구로 쓰세요.")
            v.failed_parts.add(lk_part)

    # 번들 간 중복 (새로 생성/재생성된 번들만 대상; 이미 노출된 번들은 수정하지 않음)
    if level != "lenient" and ok_bundles and rubric["points"] and "rubric" not in v.failed_parts:
        my_lines = line_set([tuple(p["lines"]) for p in rubric["points"]])
        for ob in ok_bundles:
            other = ob.get("rubric") or {}
            ops = other.get("points") or []
            if not ops:
                continue
            sims = [max(similarity(p["text"], q["text"]) for q in ops) for p in rubric["points"]]
            o_lines = line_set([tuple(q["lines"]) for q in ops])
            line_ov = len(my_lines & o_lines) / max(1, len(my_lines))
            if sum(sims) / len(sims) > 0.55 and line_ov > 0.7:
                v.reasons.append(f"루브릭이 이미 만든 개념 {other.get('concept_id', '?')}의 루브릭과 거의 같습니다. 이 개념만의 포인트를 쓰세요.")
                v.failed_parts.add("rubric")
                break

    # 언어 섞임 (Qwen 계열이 가끔 중국어 한자를 섞음): 원문에 없는 한자가 있으면 반려
    lang_check = level != "lenient" and not (g.name == "language" and target_lang(problem) in ("ja", "zh"))   # 일본어·중국어 예시 허용
    if lang_check:
        part_bundle = {"lesson": lesson if "lesson" not in keep else {"blocks": []},
                       "rubric": rubric if "rubric" not in keep else {"points": []},
                       "hints": hints if new_hints else []}
        texts = [holder[key] for holder, key in text_slots(part_bundle)]
        bad = sorted({ch for t in texts for ch in t if _is_cjk_ideograph(ch)} - (source_chars or set()))
        if bad:
            part = "rubric" if "lesson" in keep else "lesson" if "rubric" in keep else None
            v.reasons.append(f"{LANG_REASON_PREFIX}({''.join(bad[:8])}). 한국어로만 쓰세요.")
            v.lang_chars = set(bad)
            v.failed_parts |= {part} if part else {"lesson", "rubric"}

    v.bundle = {"lesson": lesson, "rubric": rubric, "hints": hints}
    v.ok = not v.reasons
    return v


# ------------------------------------------------------------------ 채점 출력

RESULT_MAP = {"met": "met", "충족": "met", "yes": "met", "full": "met", "pass": "met", "true": "met",
              "partial": "partial", "부분": "partial", "partially": "partial", "half": "partial",
              "missing": "missing", "누락": "missing", "no": "missing", "none": "missing", "fail": "missing",
              "false": "missing", "absent": "missing", "wrong": "missing", "incorrect": "missing"}


def normalize_grade(obj: Any, rubric: dict) -> tuple[list[dict] | None, list[str], list[str]]:
    """→ (포인트별 결과 또는 None(사용 불가), 흡수 내역, 오해 목록)."""
    notes: list[str] = []
    if not isinstance(obj, dict):
        return None, ["not_object"], []
    raw = obj.get("points") or obj.get("results") or obj.get("grades") or []
    if isinstance(raw, dict):
        raw = [{"id": k, **(val if isinstance(val, dict) else {"result": val})} for k, val in raw.items()]
    if not isinstance(raw, list):
        return None, ["points_not_list"], []
    by_id: dict[str, dict] = {}
    ids = [p["id"] for p in rubric["points"]]
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            continue
        pid = _txt(r.get("id") or r.get("point_id"))
        if pid.isdigit():
            pid = f"p{pid}"
        if pid not in ids and i < len(ids):
            pid = ids[i]
            notes.append("id_by_position")
        res = RESULT_MAP.get(_txt(r.get("result") or r.get("status") or r.get("grade")).lower())
        if pid in ids and res and pid not in by_id:
            by_id[pid] = {"id": pid, "result": res, "reason": _txt(r.get("reason") or r.get("evidence"))[:300]}
    missing_ids = [pid for pid in ids if pid not in by_id]
    if len(missing_ids) > len(ids) // 2:
        return None, notes + [f"too_many_missing:{missing_ids}"], []
    for pid in missing_ids:
        by_id[pid] = {"id": pid, "result": "missing", "reason": "채점기가 이 포인트를 판정하지 않아 누락으로 처리했습니다."}
        notes.append(f"default_missing:{pid}")
    mis = obj.get("misconceptions_hit") or []
    mis = [t for m in (mis if isinstance(mis, list) else [mis]) if (t := _txt(m))][:3]
    out = [by_id[pid] for pid in ids]
    if any("core" in p for p in rubric["points"]):   # 핵심/디테일 배점용 (core 없는 예전 루브릭은 표시 없음 → 동등 배점)
        core = {p["id"]: bool(p.get("core")) for p in rubric["points"]}
        out = [{**p, "core": core[p["id"]]} for p in out]
    return out, notes, mis


ANSWER_LEAK_SIM = 0.72
_SENT_SPLIT = re.compile(r"(?<=[.!?。])\s+|(?<=다\.)\s*|(?<=요\.)\s*|\n+")


def answer_leaks(lesson: dict, hints: list[str], points: list[dict], cats: tuple[str, ...] | None = None) -> str | None:
    """2단계: 레슨·힌트 문장 중 루브릭 포인트(채점 기준 = 답의 핵심)와 아주 비슷한 것이 있으면 그 문장.
    requirement 범주(무엇을 묻는지)는 레슨의 requirement 블록과 겹치는 게 정상이라 제외.
    cats: 비교할 범주 (증명은 steps만: 가정·기저·결론은 레슨의 '보여야 할 것'과 겹치는 게 정상)."""
    pts = [p["text"] for p in points if (p.get("category") in cats if cats else p.get("category") != "requirement")
           and len(p["text"]) >= 15]
    if not pts:
        return None
    texts: list[str] = []
    for b in lesson.get("blocks", []):
        if b.get("type") == "requirement":
            continue
        for k in ("text", "note"):
            if isinstance(b.get(k), str):
                texts.append(b[k])
        for st in b.get("steps") or []:
            texts.append(str(st))
        for it in b.get("items") or []:
            if isinstance(it, dict):
                texts.append(str(it.get("why") or ""))
    texts += [str(h) for h in hints]
    for t in texts:
        for sent in _SENT_SPLIT.split(t):
            sent = sent.strip()
            if len(sent) < 15:
                continue
            if any(similarity(sent, q) >= ANSWER_LEAK_SIM for q in pts):
                return sent
    return None




# ------------------------------------------------------------------ A단계: 유형별 유출 규칙

def leak_texts(lesson: dict, hints: list[str], skip: tuple[str, ...] = ()) -> list[str]:
    """유출 검사 대상 글: requirement 블록(문제를 다시 말함)과 skip 블록을 뺀 레슨 글 + 힌트."""
    out: list[str] = []
    for b in lesson.get("blocks", []):
        if b.get("type") in ("requirement", "code_ref") + tuple(skip):
            continue
        if b.get("type") == "math":
            out.append(f"$${b.get('latex', '')}$$")
        for k in ("text", "note"):
            if isinstance(b.get(k), str):
                out.append(b[k])
        out += [str(x) for x in b.get("steps") or []]
        for it in b.get("items") or []:
            if isinstance(it, dict):
                out += [str(it.get("name") or ""), str(it.get("why") or "")]
    return out + [str(h) for h in hints]


_MATH_SEG = re.compile(r"\$\$(.+?)\$\$|\$([^$\n]+)\$", re.S)
_REL = re.compile(r"(?<![<>=!:\\])=(?!=)|≤|≥|≠|≡|(?<![<\-])<(?![=\-])|(?<![>\-])>(?!=)|"
                  r"\\(?:leq?|geq?|lt|gt|neq|equiv|approx)(?![A-Za-z])")
_SUBSUP = re.compile(r"[_]\{[^{}]*\}|[_]\\?\w")       # 아래첨자 속 k=1 은 관계가 아님
# 식을 '주장 단위'로 나누는 곳: 함의 화살표, 접속어, 글(\text·한글), 쉼표·세미콜론(괄호 밖)
_SEP = re.compile(r"\\(?:Longrightarrow|Rightarrow|implies|iff|Leftrightarrow|Longleftrightarrow|quad|qquad|forall|exists|"
                  r"text\{[^}]*[가-힣 ][^}]*\}|mbox\{[^}]*\}|wedge|land|lor)|⟹|⇒|⇔|→|↦|(?<!\\);|"
                  r"\b(?:whenever|when|if|for|and|or|where|since|then|iff|implies|with|all|such|that)\b|[가-힣]+")
# 원자: 수, 수^수(2^0), 계수·변수(2m), 변수±상수(n-1, |V|+1), 이름·함수 적용·첨자(A[i], det(A), P(S), x_i), |…|, (…), {…}
_ATOM = re.compile(r"^\(?(?:-?\d+(?:\.\d+)?(?:\^\{?\d+\}?)?|\d*[A-Za-z]\w*|\|?[A-Za-z]\w*\|?[+-]\d+|"
                   r"[A-Za-z]+(?:\[[^\]]*\]|\([^()]*\)|_\{?\w+\}?|')+|\|[^|]+\||\([^()]*\)|\{[^{}]*\}|[A-Za-z]+\{[^}]*\})\)?$")
_SUP = str.maketrans({"⁰": "^0", "¹": "^1", "²": "^2", "³": "^3", "⁴": "^4", "ⁿ": "^n", "ᵏ": "^k", "⁺": "+", "−": "-", "·": "*",
                      "×": "*", "…": "\\cdots", "⋯": "\\cdots"})


def _split_top(seg: str) -> list[str]:
    """쉼표(괄호·대괄호·중괄호 밖)와 _SEP으로 나눈 조각."""
    out, depth, cur = [], 0, []
    for ch in seg:
        depth += ch in "([{" or 0
        depth -= ch in ")]}" or 0
        if ch == "," and depth <= 0:
            out.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [x for part in out for x in _SEP.split(part) if x and x.strip()]


_TEX_REL = {"\\geq": "≥", "\\ge": "≥", "\\leq": "≤", "\\le": "≤", "\\neq": "≠", "\\ne": "≠", "\\cdot": "*", "\\times": "*"}


_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉ₐₑₒₓₖₙₘₜᵢⱼ", "0123456789aeoxknmtij")


def _light(s: str) -> str:
    """비교용 가벼운 정규화: 위첨자 글자, \\ge·\\le, 띄어쓰기·\\text·\\, 끝 구두점."""
    s = s.translate(_SUP).translate(_SUB)
    # v2 최종: 아래첨자·모자 표기 통일 (q₀ = q_0 = q_{0}, δ̂ = \hat{\delta}) — 문제가 유니코드, 레슨이 LaTeX로 같은 명제를 쓰면 다른 식으로 보던 것
    s = re.sub(r"\\hat\{\s*([^{}]*)\}", r"\1^", s).replace("\u0302", "^").replace("\\delta", "δ")
    s = re.sub(r"_\{([^{}]*)\}", r"\1", s).replace("_", "")
    for k, v in _TEX_REL.items():
        s = re.sub(re.escape(k) + r"(?![A-Za-z])", v, s)
    s = re.sub(r"\\(?:text|mathrm|operatorname)\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\(?:left|right|,|;|!|quad)|\s+|\$", "", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    return s.strip(".,:\\")


def _canon(s: str) -> str:
    return _light(s).replace("{", "").replace("}", "").replace("(", "").replace(")", "")


def _vars(c: str) -> str:
    c = re.sub(r"(?<![A-Za-z\\])[nkmt][+-]1(?![\d])", "V", c)
    return re.sub(r"(?<![A-Za-z\\])[nkmt](?![A-Za-z])", "V", c)


def _claims(problem: str) -> set[str]:
    """문제 진술 속 관계식(보일 명제)의 모양. 변수 n·k·k+1은 V로 (P(k), P(k+1) 같은 대입은 명제와 같은 것)."""
    out = set()
    for seg in [m.group(1) or m.group(2) for m in _MATH_SEG.finditer(problem)] + re.split(r"[가-힣]+", _MATH_SEG.sub(" ", problem)):
        for piece in _split_top(seg):
            if _REL.search(piece):
                out.add(_vars(_canon(piece)))
    return out


def _is_claim(piece: str, claims: set[str]) -> bool:
    cv = _vars(_canon(piece))
    if cv in claims:
        return True
    for d in set(re.findall(r"\d+", cv)):   # 기저 사례 대입 (2^4 ≥ 4^2 = 명제의 n=4)
        if re.sub(rf"(?<![\d.]){d}(?![\d.])", "V", cv) in claims:
            return True
    return False


def derivations(texts: list[str], problem: str = "") -> list[tuple[str, int]]:
    """증명 유출 후보 (A단계 proof_steps): 레슨·힌트 속 관계식 중
    - 원자끼리의 비교(n ≥ 4, A[i] ≤ A[j], 1 ≤ i ≤ n, lo = 0), 한쪽이 원자인 관계 하나(정의·표기), 보일 명제와 그 대입
      (P(k), P(k+1), 기저 n=4)은 뺀다.
    - 남은 것이 '중간 식'(양쪽 모두 식인 변형, 예: 2^{k+1} = 2·2^k, p² = 2q²). 관계 기호가 두 개 이상 이어진 식은 변형 연결.
    → [(식, 관계 기호 수)]. 반려 기준은 validate_bundle: 이어진 식 하나 또는 중간 식 둘 이상."""
    claims = _claims(problem)
    out: list[tuple[str, int]] = []
    for t in texts:
        segs = [m.group(1) or m.group(2) for m in _MATH_SEG.finditer(t)]
        segs += [x for x in re.split(r"[가-힣]+", _MATH_SEG.sub(" ", t)) if _REL.search(x)]   # $ 없이 쓴 식
        for seg in segs:
            for piece in _split_top(seg):
                core = _SUBSUP.sub("", piece)
                parts = [x.strip() for x in _REL.split(core)]
                n = len(parts) - 1
                if n < 1 or any(x in ("\\cdots", "\\dots", "\\ldots", "⋯", "…") for x in parts) \
                        or "\\cdots" in piece or "⋯" in piece or "…" in piece:
                    continue
                atoms = [bool(_ATOM.match(_light(x))) for x in parts]
                if not all(_light(x) for x in parts) or all(atoms):   # 원자끼리 비교·조각
                    continue
                if n == 1 and any(atoms):   # 한쪽이 원자인 관계 하나 = 정의·표기 (e = {u, v}, a = bq + r, det(AB) = det(A)det(B))
                    continue
                if _is_claim(piece, claims):
                    continue
                out.append((piece.strip(), n))
    return out


_LW = r"[A-Za-zÀ-ÿñÑ]+(?:['’\-][A-Za-zÀ-ÿñÑ]+)*"            # 낱말 (it's, well-known)
_LATIN_SPAN = re.compile(_LW + r"(?:[ ,;:]+" + _LW + r")*")   # 따옴표는 구간을 끊는다 ('since', 'already' 같은 낱말 목록은 문장이 아님)
_CJK_SPAN = re.compile(r"[぀-ヿ一-鿿ー、]+")


def target_spans(text: str, lang: str) -> list[tuple[str, int]]:
    """글 속 목표 언어 구간과 단어 수. 라틴 문자 언어는 단어, 일본어·중국어는 글자 수/2. 인라인 코드·수식은 뺀다."""
    t = re.sub(r"`[^`]*`|\$[^$]*\$", " ", text or "")
    if lang in ("ja", "zh"):
        return [(m.group(0), len(m.group(0)) // 2) for m in _CJK_SPAN.finditer(t)]
    if lang == "ko":
        return []
    return [(m.group(0).strip(" ,;:-"), len(re.findall(r"[A-Za-zÀ-ÿñÑ’']+", m.group(0)))) for m in _LATIN_SPAN.finditer(t)]


def target_text_leak(texts: list[str], problem: str, lang: str) -> str | None:
    """외국어 과제 유출: 번역 과제는 문제에 없는 7단어 이상 목표 언어 구간 하나, 작문·문법은 12단어 이상 하나나
    7단어 이상 셋 (모범 문장·문단). 목표 언어가 한국어면(외→한 번역) 검사하지 않는다(한계: 프롬프트 규칙만)."""
    pnorm = re.sub(r"\s+", " ", problem or "").lower()
    translate = bool(TRANSLATE_PAT.search(problem or ""))
    long_ = []
    for t in texts:
        for span, n in target_spans(t, lang):
            if n < 7 or span.lower() in pnorm:
                continue
            if translate or n >= 12:
                return span
            long_.append(span)
    return long_[0] if len(long_) >= 3 else None


PROOF_LEAK_PREFIX = "레슨이나 힌트에 증명의 식 변형이 있습니다"
REDACTED = "(이 식은 직접 세워 보세요)"


def redact_derivations(bundle: dict, problem: str) -> dict:
    """마지막 시도까지 식 변형 유출로만 반려되면, 그 식(수식 구간)을 지운 번들 (레슨이 아예 없는 것보다 낫다).
    tools(정의·정리)와 requirement는 건드리지 않는다."""
    import copy
    b = copy.deepcopy(bundle)
    bad = {piece for piece, _ in derivations(leak_texts(b["lesson"], b["hints"], skip=("tools",)), problem)}

    def fix(t: str) -> str:
        if not isinstance(t, str):
            return t
        t = _MATH_SEG.sub(lambda m: REDACTED if any(x in (m.group(1) or m.group(2)) for x in bad) else m.group(0), t)
        for x in bad:   # $ 없이 쓴 식
            t = t.replace(x, REDACTED)
        return t
    blocks = []
    for blk in b["lesson"]["blocks"]:
        if blk.get("type") in ("requirement", "code_ref", "tools"):
            blocks.append(blk)
            continue
        if blk.get("type") == "math" and any(x in blk.get("latex", "") for x in bad):
            continue
        for k in ("text", "note"):
            if k in blk:
                blk[k] = fix(blk[k])
        if "steps" in blk:
            blk["steps"] = [fix(x) for x in blk["steps"]]
        blocks.append(blk)
    b["lesson"]["blocks"] = blocks
    b["hints"] = [fix(h) for h in b["hints"]]
    return b



# ------------------------------------------------------------------ B단계: 계산 값 유출

_NUM = re.compile(r"(?<![A-Za-z0-9_.])[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
                  r"(?:\s*[×x*]\s*10\^?\{?[-−]?\d+\}?|[eE][-+]?\d+)?(?![A-Za-z0-9_])")   # 한국어 조사가 바로 붙음 (1.98이에요)


def numbers_in(text: str) -> list[float]:
    """글 속 수: 천 단위 쉼표(1,234), 음수 기호 −, 지수(1.2e-5, 1.2 × 10^-5)."""
    out = []
    for m in _NUM.finditer(text or ""):
        t = m.group().replace("−", "-").replace(",", "")
        t = re.sub(r"\s*[×x*]\s*10\^?\{?(-?\d+)\}?", r"e\1", t)
        try:
            out.append(float(t))
        except ValueError:
            continue
    return out


def close(a: float, b: float, rel: float = 0.005) -> bool:
    """반올림 차이 허용: 상대 0.5% 또는 표기 자릿수 차이 (2.13 vs 2.1347)."""
    if a == b:
        return True
    if abs(b) < 1e-12:
        return abs(a) < 1e-6
    return abs(a - b) <= max(rel * abs(b), 0.5 * 10 ** _decimals_floor(a))


def _decimals_floor(x: float) -> int:
    s = f"{x}"
    if "e" in s or "E" in s:
        return -12
    return -(len(s.split(".")[1]) if "." in s else 0)


def calc_value_leaks(texts: list[str], calc: list[dict], problem: str = "") -> tuple[str, str] | None:
    """레슨·힌트 글의 수 중 계산 표의 '의미 있는 값'과 같은 것 → (값 이름, 글의 수). 정수 개수(n·df)와 문제·데이터 요약에 있는 수는 뺀다."""
    seen = set(round(x, 6) for x in numbers_in(problem))
    vals = [(c["label"], float(c["value"])) for e in calc for c in e.get("values") or []
            if isinstance(c.get("value"), (int, float)) and c["value"] == c["value"]
            and not (float(c["value"]).is_integer() and abs(c["value"]) < 1000) and not c["label"].startswith(("n", "df"))]
    for t in texts:
        for x in numbers_in(t):
            if round(x, 6) in seen or (x.is_integer() and abs(x) < 100):
                continue
            for lab, v in vals:
                if close(x, v, 0.01) and (abs(v) >= 1e-3 or abs(x) < 1e-2):
                    return lab, f"{x:g}"
    return None



# ------------------------------------------------------------------ C단계: 법령 조문 번호
_LAW_CITE = re.compile(r"제\s*\d+\s*조(?:\s*(?:제\s*)?\d+\s*항)?|Article\s+\d+|§\s*\d+", re.I)


def law_cites(texts: list[str], source_text: str) -> list[str]:
    """글 속 조문 번호(제27조, 제2조 4항, Article 51) 중 원문에 없는 것."""
    src = re.sub(r"\s+", "", source_text or "")
    out = []
    for t in texts:
        for m in _LAW_CITE.finditer(t or ""):
            key = re.sub(r"\s+", "", m.group())
            core = re.match(r"제\d+조|Article\d+|§\d+", key, re.I)
            if core and core.group() not in src:
                out.append(m.group())
    return out
