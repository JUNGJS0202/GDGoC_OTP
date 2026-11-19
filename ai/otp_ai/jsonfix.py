"""LLM 출력에서 JSON 객체를 최대한 살려 꺼낸다 (운영.md §4.2)."""
from __future__ import annotations

import json
import re

_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE = re.compile(r"```(?:json|JSON)?\s*\n?(.*?)```", re.S)
_TRAILING_COMMA = re.compile(r",(\s*[}\]])")
_VALID_ESC = set('"\\/bfnrtu')
_LATEX_BFNRT = re.compile(r"(nabla|neq|nu|frac|beta|bar|bf|bm|binom|boldsymbol|bigl|bigr|big|theta|tau|times|top|text|tilde|tanh|rho|right|rangle|rm|forall|fbox)(?![a-zA-Z])")
# JSON에서는 유효한 \f \b \n \r \t 이지만 실제로는 LaTeX 명령인 경우 (\frac, \nabla, \theta ...)
_KNOWN_LATEX = re.compile(r"(?<!\\)\\(?=(?:nabla|neq|nu|frac|beta|bar|bf|bm|binom|boldsymbol|bigl|bigr|big|theta|tau|times|top|text|tilde|tanh|rho|right|rangle|rm|forall|fbox|bullet|bot|ne)(?![a-zA-Z]))")


class JSONExtractError(ValueError):
    pass


def _balanced_object(s: str, start: int) -> str | None:
    """s[start]=='{' 부터 짝이 맞는 '}'까지. 문자열 안의 괄호는 무시."""
    depth, in_str, esc = 0, False, False
    for i in range(start, len(s)):
        c = s[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[start:i + 1]
    return None


def _fix_escapes(s: str) -> str:
    """JSON 문자열 안의 잘못된 역슬래시(LaTeX \\alpha 등)를 이중화. \\b \\f \\t \\n \\r 뒤에 글자가 이어지면 LaTeX로 본다."""
    out, in_str, i = [], False, 0
    while i < len(s):
        c = s[i]
        if not in_str:
            if c == '"':
                in_str = True
            out.append(c)
            i += 1
            continue
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            latexy = n in "bfnrt" and _LATEX_BFNRT.match(s, i + 1) is not None
            if n in _VALID_ESC and not latexy:
                out.append(s[i:i + 2])
                i += 2
                continue
            out.append("\\\\")
            i += 1
            continue
        if c == '"':
            in_str = False
        elif c == "\n":
            out.append("\\n")
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _fix_inner_quotes(s: str) -> str:
    """문자열 안의 이스케이프 안 된 큰따옴표를 \\" 로. 닫는 따옴표는 뒤에 , } ] : 가 오는 것으로 본다."""
    out, in_str, esc = [], False, False
    n = len(s)
    for i, c in enumerate(s):
        if not in_str:
            out.append(c)
            if c == '"':
                in_str = True
            continue
        if esc:
            esc = False
            out.append(c)
            continue
        if c == "\\":
            esc = True
            out.append(c)
            continue
        if c == '"':
            j = i + 1
            while j < n and s[j] in " \t\r\n":
                j += 1
            if j >= n or s[j] in ",}]:":
                in_str = False
                out.append(c)
            else:
                out.append('\\"')
            continue
        out.append(c)
    return "".join(out)


def _close_truncated(s: str) -> str:
    """잘린 JSON을 닫아본다 (출력 토큰 한도에 걸린 경우)."""
    stack, in_str, esc = [], False, False
    for c in s:
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c in "{[":
            stack.append("}" if c == "{" else "]")
        elif c in "}]" and stack:
            stack.pop()
    t = s
    if in_str:
        t += '"'
    t = re.sub(r",\s*$", "", t.rstrip())
    t = re.sub(r":\s*$", ": null", t)
    return t + "".join(reversed(stack))


def _try(s: str):
    try:
        v = json.loads(s)
        return v if isinstance(v, dict) else None
    except Exception:
        return None


def extract_json(text: str) -> tuple[dict, list[str]]:
    """→ (obj, 적용한 복구 목록). 실패 시 JSONExtractError."""
    fixes: list[str] = []
    if not text or not text.strip():
        raise JSONExtractError("빈 출력")
    s = _THINK.sub("", text)
    if "</think>" in s:  # 여는 태그 없이 닫는 태그만 있는 경우
        s = s.split("</think>")[-1]
        fixes.append("think_tail")
    if _KNOWN_LATEX.search(s):
        s = _KNOWN_LATEX.sub(r"\\\\", s)
        fixes.append("latex_known")
    v = _try(s.strip())
    if v is not None:
        return v, fixes
    candidates = [m.group(1) for m in _FENCE.finditer(s)]
    if candidates:
        fixes.append("fence")
    candidates.append(s)
    for cand in candidates:
        starts = [m.start() for m in re.finditer(r"\{", cand)][:20]
        for k, st in enumerate(starts):  # 바깥 객체부터: 한 시작점에서 모든 복구를 시도한 뒤 다음으로
            obj = _balanced_object(cand, st)
            if obj is not None:
                for name, fn in (("none", lambda x: x),
                                 ("trailing_comma", lambda x: _TRAILING_COMMA.sub(r"\1", x)),
                                 ("escapes", lambda x: _TRAILING_COMMA.sub(r"\1", _fix_escapes(x)))):
                    v = _try(fn(obj))
                    if v is not None:
                        return v, fixes + ([name] if name != "none" else [])
            # 문자열 안 큰따옴표 (Qwen이 자주 냄): 이 { 부터 마지막 } 까지
            if "}" in cand[st:]:
                body = cand[st:cand.rindex("}") + 1]
                for name, fn in (("inner_quotes", _fix_inner_quotes),
                                 ("inner_quotes+escapes", lambda x: _fix_escapes(_fix_inner_quotes(x)))):
                    v = _try(_TRAILING_COMMA.sub(r"\1", fn(body)))
                    if v is not None:
                        return v, fixes + [name]
            if k == 0 and obj is None:  # 잘린 출력 (첫 객체만)
                tail = cand[st:]
                for name, fn in (("truncated", _close_truncated),
                                 ("truncated+quotes", lambda x: _close_truncated(_fix_inner_quotes(x))),
                                 ("truncated+escapes", lambda x: _close_truncated(_fix_escapes(_fix_inner_quotes(x))))):
                    v = _try(_TRAILING_COMMA.sub(r"\1", fn(tail)))
                    if v is not None:
                        return v, fixes + [name]
    raise JSONExtractError("JSON 객체를 찾지 못함")
