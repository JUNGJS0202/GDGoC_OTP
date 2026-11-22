"""D단계: 설계 과제의 결정적 점검 — SQL DDL 읽기(의존성 없음)와 불 함수 검산.

- parse_ddl: CREATE TABLE … ( 열 타입 제약, PRIMARY KEY(...), FOREIGN KEY(...) REFERENCES t(c), UNIQUE(...) ) 를 읽는다.
  학생 답안 수준의 DDL용 (괄호 안 쉼표, 따옴표 이름, 인라인 REFERENCES 지원). 방언 전체를 다루지는 않는다.
- spec_functions: 문제 글의 "f(A,B,C,D) = Σm(1,3,5) + d(0,2)" / "F = ∏M(…)" 를 읽는다.
- parse_expr / truth: 학생의 불 식(AB' + C, A·B̄, ~A&B|C, A ⊕ B, (A+B)(C+D)) 을 모든 입력에 대해 계산한다.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

# ------------------------------------------------------------------ DDL


@dataclass
class Table:
    name: str
    columns: list[str] = field(default_factory=list)
    pk: list[str] = field(default_factory=list)
    fks: list[tuple[list[str], str, list[str]]] = field(default_factory=list)   # (열, 대상 테이블, 대상 열)
    unique: list[list[str]] = field(default_factory=list)


_CREATE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\"\[]?[\w.]+[`\"\]]?)\s*\(", re.I)


def _name(s: str) -> str:
    return s.strip().strip('`"[]').split(".")[-1].lower()


def _cols(s: str) -> list[str]:
    return [_name(x) for x in s.split(",") if x.strip()]


def _split_top(body: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [x.strip() for x in out if x.strip()]


def parse_ddl(text: str) -> dict[str, Table]:
    """CREATE TABLE 문들 → {테이블 이름(소문자): Table}. 없으면 {}."""
    text = re.sub(r"--[^\n]*", "", text or "")
    tables: dict[str, Table] = {}
    for m in _CREATE.finditer(text):
        i, depth = m.end(), 1
        j = i
        while j < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            j += 1
        body = text[i:j - 1]
        t = Table(_name(m.group(1)))
        for item in _split_top(body):
            u = item.upper()
            if u.startswith(("PRIMARY KEY", "CONSTRAINT")) and "PRIMARY KEY" in u:
                t.pk += _cols(re.search(r"PRIMARY\s+KEY\s*\(([^)]*)\)", item, re.I).group(1))
            elif "FOREIGN KEY" in u:
                fm = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([`\"\[]?[\w.]+[`\"\]]?)\s*(?:\(([^)]*)\))?", item, re.I)
                if fm:
                    t.fks.append((_cols(fm.group(1)), _name(fm.group(2)), _cols(fm.group(3) or "")))
            elif u.startswith(("UNIQUE", "CONSTRAINT")) and "UNIQUE" in u:
                um = re.search(r"UNIQUE\s*(?:KEY\s*\w*\s*)?\(([^)]*)\)", item, re.I)
                if um:
                    t.unique.append(_cols(um.group(1)))
            elif u.startswith(("INDEX", "KEY ", "CHECK")):
                continue
            else:
                col = _name(item.split()[0])
                t.columns.append(col)
                if re.search(r"PRIMARY\s+KEY", item, re.I):
                    t.pk.append(col)
                if re.search(r"\bUNIQUE\b", item, re.I):
                    t.unique.append([col])
                rm = re.search(r"REFERENCES\s+([`\"\[]?[\w.]+[`\"\]]?)\s*(?:\(([^)]*)\))?", item, re.I)
                if rm:
                    t.fks.append(([col], _name(rm.group(1)), _cols(rm.group(2) or "")))
        tables[t.name] = t
    return tables


def ddl_problems(tables: dict[str, Table]) -> list[tuple[str, str]]:
    """(점검 id, 문제) 목록: 기본 키 없음, 외래 키 대상 테이블·열 없음, 외래 키 열이 테이블에 없음."""
    out = []
    for t in tables.values():
        if not t.pk:
            out.append(("ddl_pk", f"{t.name} 테이블에 기본 키가 없어요"))
        for cols, ref, rcols in t.fks:
            if ref not in tables:
                out.append(("ddl_fk", f"{t.name}의 외래 키가 없는 테이블 {ref}를 가리켜요"))
                continue
            target = tables[ref]
            for c in rcols:
                if c not in target.columns:
                    out.append(("ddl_fk", f"{t.name}의 외래 키가 {ref}에 없는 열 {c}를 가리켜요"))
            for c in cols:
                if c not in t.columns:
                    out.append(("ddl_fk", f"{t.name}의 외래 키 열 {c}가 테이블에 없어요"))
    return out


# ------------------------------------------------------------------ 불 함수

_SPEC = re.compile(r"([A-Za-z]\w*)\s*\(\s*([A-Za-z](?:\s*,\s*[A-Za-z])*)\s*\)\s*=\s*"
                   r"(Σ|∑|\\Sigma|\\sum|sum|∏|Π|\\Pi|\\prod|prod)\s*_?\s*\{?(m|M)?\}?\s*\(([\d,\s]*)\)"
                   r"(?:\s*[+*·]\s*(?:Σ|∑|\\Sigma|∏|Π|\\Pi)?\s*_?\s*\{?[dD]\}?\s*\(([\d,\s]*)\))?", re.I)


@dataclass
class Spec:
    name: str
    vars: list[str]
    on: set[int]
    dc: set[int]


def spec_functions(problem: str) -> list[Spec]:
    """문제 글의 함수 명세. Σm(…) = 1인 줄, ∏M(…) = 0인 줄(나머지가 1), + d(…) = 무관."""
    out = []
    for m in _SPEC.finditer(problem or ""):
        vs = [v.strip() for v in m.group(2).split(",")]
        nums = {int(x) for x in re.findall(r"\d+", m.group(5))}
        dc = {int(x) for x in re.findall(r"\d+", m.group(6) or "")}
        if m.group(3).lower().lstrip("\\") in ("∏", "π", "prod", "pi"):
            nums = set(range(2 ** len(vs))) - nums - dc
        out.append(Spec(m.group(1), vs, nums, dc))
    return out


class ExprError(ValueError):
    pass


def parse_expr(expr: str, variables: list[str]):
    """불 식 → (환경 dict → bool) 함수. 지원: ' ¯ ̄ (뒤에 붙는 NOT), ~ ! ¬ (앞 NOT), + | ∨ OR, · * & ∧ 또는 붙여 쓰기 AND, ⊕ ^ XOR, 괄호, 0·1."""
    s = expr.replace("’", "'").replace("′", "'").replace("\u0304", "'").replace("\u0305", "'")
    s = re.sub(r"\\overline\{([^}]*)\}", r"(\1)'", s)
    s = re.sub(r"\\bar\{?([A-Za-z])\}?", r"\1'", s)
    s = s.replace("\\cdot", "·").replace("\\oplus", "⊕").replace("\\lor", "+").replace("\\land", "·").replace("$", "")
    vs = sorted(variables, key=len, reverse=True)
    toks, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        v = next((v for v in vs if s.startswith(v, i)), None)
        if v:
            toks.append(("v", v))
            i += len(v)
        elif ch in "01":
            toks.append(("c", ch == "1"))
            i += 1
        elif ch in "+|∨":
            toks.append(("or", ch))
            i += 1
        elif ch in "·*&∧.":
            toks.append(("and", ch))
            i += 1
        elif ch in "⊕^":
            toks.append(("xor", ch))
            i += 1
        elif ch in "~!¬":
            toks.append(("not", ch))
            i += 1
        elif ch == "'":
            toks.append(("post", ch))
            i += 1
        elif ch in "()":
            toks.append((ch, ch))
            i += 1
        else:
            raise ExprError(f"식에서 읽을 수 없는 글자: {ch!r}")
    pos = 0

    def peek():
        return toks[pos][0] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def p_or():
        left = p_xor()
        while peek() == "or":
            take()
            r, lf = p_xor(), left
            left = lambda e, a=lf, b=r: a(e) or b(e)   # noqa: E731
        return left

    def p_xor():
        left = p_and()
        while peek() == "xor":
            take()
            r, lf = p_and(), left
            left = lambda e, a=lf, b=r: a(e) != b(e)   # noqa: E731
        return left

    def p_and():
        left = p_unary()
        while peek() in ("and", "v", "c", "(", "not"):
            if peek() == "and":
                take()
            r, lf = p_unary(), left
            left = lambda e, a=lf, b=r: a(e) and b(e)   # noqa: E731
        return left

    def p_unary():
        if peek() == "not":
            take()
            x = p_unary()
            return lambda e, a=x: not a(e)
        x = p_atom()
        while peek() == "post":
            take()
            x = (lambda a: lambda e: not a(e))(x)
        return x

    def p_atom():
        k = peek()
        if k == "v":
            name = take()[1]
            return lambda e, n=name: e[n]
        if k == "c":
            val = take()[1]
            return lambda e, v=val: v
        if k == "(":
            take()
            x = p_or()
            if peek() != ")":
                raise ExprError("괄호가 닫히지 않았어요")
            take()
            return x
        raise ExprError("식이 끊겼어요")
    f = p_or()
    if pos != len(toks):
        raise ExprError("식 끝에 남는 글자가 있어요")
    return f


def truth(f, variables: list[str]) -> set[int]:
    """f가 1인 입력 번호 (첫 변수가 최상위 비트)."""
    on = set()
    for k, bits in enumerate(itertools.product([False, True], repeat=len(variables))):
        if f(dict(zip(variables, bits))):
            on.add(k)
    return on


_ASSIGN = re.compile(r"(?:^|(?<=[\s,;:(]))([A-Za-z]\w*)\s*(?:\([^)]*\))?\s*=\s*([^=\n;]+?)(?=\s+[A-Za-z]\w*\s*(?:\([^)]*\))?\s*=|[\n;]|$)")


_EXPR_OK = re.compile(r"^[\sA-Za-z0-9'’′()+·*&|∧∨⊕^~!¬\u0304\u0305\\{}$]+")


def _expr_prefix(t: str) -> str:
    """'W'X' + X'Y'. (b) 무관 …' → "W'X' + X'Y'" (식에 쓰는 글자까지, 문장 끝 마침표 앞까지)."""
    t = re.split(r"\.(?:\s|$)|。", t)[0]
    m = _EXPR_OK.match(t)
    return m.group().strip() if m else ""


def check_expressions(problem: str, answer: str) -> list[tuple[bool, str]]:
    """문제의 함수 명세마다 학생 답의 같은 이름 식을 검산 → [(맞음 여부, 설명)]. 식이 없거나 못 읽으면 건너뜀."""
    out = []
    for sp in spec_functions(problem):
        cands = [_expr_prefix(m.group(2)) for m in _ASSIGN.finditer(answer) if m.group(1).lower() == sp.name.lower()]
        cands = [c for c in cands if c]
        for expr in cands[-1:]:   # 마지막으로 쓴 식 (중간 과정 다음의 최종 답)
            if re.search(r"Σ|∑|∏|Π|\bm\s*\(", expr):
                continue
            try:
                got = truth(parse_expr(expr, sp.vars), sp.vars)
            except ExprError:
                continue
            care = set(range(2 ** len(sp.vars))) - sp.dc
            ok = (got & care) == (sp.on & care)
            out.append((ok, f"{sp.name}의 식이 명세와 {'같아요' if ok else '다른 입력이 있어요'}"))
    return out


# ------------------------------------------------------------------ 순서 회로 (카운터): 문제의 세는 순서 ↔ 학생 다음 상태 식
_SEQ = re.compile(r"(?<![\d.])[01]{2,5}(?:\s*(?:,|→|->)\s*[01]{2,5}){2,}(?![\d.])")
_BIT = re.compile(r"\b([A-Z])(\d)\b")


@dataclass
class SeqSpec:
    seq: list[str]          # 세는 순서 (마지막 다음은 처음)
    state: list[str]        # 상태 비트 이름, 첫 비트가 최상위 (예: Q2 Q1 Q0)
    self_start: bool        # 문제가 자가 시작 확인을 요구
    self_start_mode: str = "require"   # require(자가 시작해야 함: "verify that … is self-starting") | analyze("whether or not", "worry about")


def sequence_spec(problem: str) -> SeqSpec | None:
    """'state bits Q2 Q1 Q0 … counts in the following sequence: 000, 010, 111, …' → SeqSpec. 없으면 None."""
    m = _SEQ.search(problem or "")
    if not m:
        return None
    seq = re.findall(r"[01]{2,5}", m.group())
    n = len(seq[0])
    if any(len(s) != n for s in seq) or len(set(seq)) != len(seq) or len(seq) < 3:
        return None
    by_letter: dict[str, list[str]] = {}
    for b in _BIT.finditer(problem):
        names = by_letter.setdefault(b.group(1), [])
        if b.group() not in names:
            names.append(b.group())
    state = next((v for v in by_letter.values() if len(v) == n and {x[1:] for x in v} == {str(i) for i in range(n)}), None)
    if state is None:
        state = [f"Q{i}" for i in reversed(range(n))]
    if [int(x[1:]) for x in state] != sorted((int(x[1:]) for x in state), reverse=True):
        state = sorted(state, key=lambda x: -int(x[1:]))   # 첫 비트가 최상위 (Q2 Q1 Q0)
    ss = bool(re.search(r"self[- ]?start|자가\s*시작|자기\s*시동", problem, re.I))
    analyze = bool(re.search(r"whether or not|worry about|check whether|인지 아닌지|여부를|걱정해야", problem, re.I))
    return SeqSpec(seq, state, ss, "analyze" if analyze else "require")


_CLAIM_NOT_SS = re.compile(r"자가 ?시작하지 (않|못)|자가 ?시작이 (안|되지 않|아니)|자기 ?시동이 (안|되지 않)|not self-starting|isn't self-starting|"
                           r"is not self-starting|갇(힌|히|혀)|빠져나오지 못|정상 순서로 (돌아오지|들어가지) (않|못)", re.I)
_CLAIM_SS = re.compile(r"자가 ?시작한다|자가 ?시작(을|이) (한다|된다|보장)|자가 ?시작(을|이) 걱정할 필요(가|는)? 없|걱정할 필요(가|는)? 없|"
                       r"is self-starting|self-starting이다|정상 순서로 (들어간다|돌아온다|들어가므로)", re.I)


def self_start_claim(text: str) -> bool | None:
    """학생이 '자가 시작한다'고 했는지(True) '하지 않는다'고 했는지(False), 알 수 없음(None)."""
    no, yes = bool(_CLAIM_NOT_SS.search(text)), bool(_CLAIM_SS.search(text))
    return False if no and not yes else True if yes and not no else None


def _next_state_exprs(spec: SeqSpec, answer: str) -> dict[str, str] | None:
    """학생 답의 다음 상태 식 {상태 비트 이름: 식}. 이름은 상태와 다른 글자 + 같은 번호 (N2, D2 …). 상수만 쓴 줄(검산 결과)은 뺀다."""
    letter = spec.state[0][0]
    found: dict[str, dict[str, str]] = {}
    for m in _ASSIGN.finditer(answer):
        name = m.group(1)
        if not re.fullmatch(r"[A-Z]\d", name) or name[0] == letter:
            continue
        expr = _expr_prefix(m.group(2))
        if not expr or not any(v in expr for v in spec.state):
            continue
        found.setdefault(name[0], {})[f"{letter}{name[1:]}"] = expr   # 마지막에 쓴 식
    full = [d for d in found.values() if set(d) == set(spec.state)]
    return full[-1] if full else None


def check_sequence(problem: str, answer: str) -> list[tuple[str, bool, str]]:
    """[(점검 id, 맞음 여부, 설명)]: logic_seq(순서대로 세는지), logic_selfstart(쓰지 않는 상태가 순서로 들어가는지). 정답 식은 보여 주지 않는다."""
    spec = sequence_spec(problem)
    if not spec:
        return []
    exprs = _next_state_exprs(spec, answer)
    if not exprs:
        return []
    try:
        fs = {q: parse_expr(e, spec.state) for q, e in exprs.items()}
    except ExprError:
        return []

    def step(s: str) -> str:
        env = {q: s[i] == "1" for i, q in enumerate(spec.state)}
        return "".join("1" if fs[q](env) else "0" for q in spec.state)
    bad = [s for i, s in enumerate(spec.seq) if step(s) != spec.seq[(i + 1) % len(spec.seq)]]
    out = [("logic_seq", not bad, "다음 상태 식이 세는 순서와 " + ("맞아요" if not bad else f"상태 {', '.join(bad[:3])}에서 달라요"))]
    if spec.self_start and not bad:
        n = len(spec.state)
        unused = [format(k, f"0{n}b") for k in range(2 ** n) if format(k, f"0{n}b") not in spec.seq]
        stuck = []
        for s in unused:
            cur, seen = s, set()
            while cur not in spec.seq and cur not in seen:
                seen.add(cur)
                cur = step(cur)
            if cur not in spec.seq:
                stuck.append(s)
        if spec.self_start_mode == "require":
            out.append(("logic_selfstart", not stuck, "자가 시작: " + ("쓰지 않는 상태도 정상 순서로 들어가요" if not stuck
                                                                   else f"쓰지 않는 상태 {', '.join(stuck)}에서 정상 순서로 들어가지 않아요")))
        else:   # 문제가 '자가 시작인지 판단하라'고 묻는 경우: 학생의 결론이 학생 식의 실제 동작과 맞는지만 (결과는 알려 주지 않음)
            claim = self_start_claim(answer)
            out.append(("logic_selfstart", None if claim is None else claim == (not stuck),
                        "자가 시작 판단: " + ("결론을 찾지 못했어요" if claim is None else
                                         "식의 실제 동작과 맞아요" if claim == (not stuck) else "식의 실제 동작과 달라요. 쓰지 않는 상태에서 한 클록씩 따라가 보세요")))
    return out
