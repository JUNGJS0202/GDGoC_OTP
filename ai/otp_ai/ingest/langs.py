"""1단계: 파이썬 밖의 코드 언어 (Java, C, C++, JavaScript, TypeScript, Go, Rust).

파이썬은 지금처럼 `ast`로 처리하고(0단계 스냅샷이 바이트 단위로 같아야 함), 다른 언어는 tree-sitter로
함수·클래스 범위를 찾는다. 문법(grammar)은 언어별 공식 PyPI 휠(tree-sitter-java 등, MIT)을 쓴다 — 설치만 하면
오프라인에서 동작한다. 휠이 없거나 파싱이 크게 깨지면 중괄호 짝 맞추기로 대신한다.

여기 있는 것:
- 확장자 → 언어, 화면 표시 이름, highlight.js 이름
- `def_nodes(lang, text)`: 함수·메서드·클래스 (줄 범위, 한정 이름, 본문 노드)
- `top_items(...)`: 청크 단위 (최상위 정의 + 그 사이 모듈 코드), 네임스페이스는 펼침
- `brace_spans(lines)`: 파서가 없거나 깨졌을 때의 대체
- `syntax_check(lang, code)`: 구현 점검용 문법 검사 (본문 조각은 언어별 틀로 감싸 다시 봄)
- `file_imports(lang, lines)`: 원문의 import/include/use 줄
"""
from __future__ import annotations

import importlib
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import PurePath

# ------------------------------------------------------------------ 언어 표

@dataclass(frozen=True)
class Lang:
    id: str
    label: str
    exts: tuple[str, ...]
    module: str | None        # tree-sitter 문법 패키지
    fn: str = "language"
    hljs: str = ""
    sep: str = "."            # 한정 이름 구분자 (Class.method, ns::f)


LANGS: dict[str, Lang] = {l.id: l for l in [
    Lang("python", "Python", (".py",), None, hljs="python"),
    Lang("java", "Java", (".java",), "tree_sitter_java", hljs="java"),
    Lang("c", "C", (".c", ".h"), "tree_sitter_c", hljs="c"),
    Lang("cpp", "C++", (".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx"), "tree_sitter_cpp", hljs="cpp", sep="::"),
    Lang("javascript", "JavaScript", (".js", ".mjs", ".cjs", ".jsx"), "tree_sitter_javascript", hljs="javascript"),
    Lang("typescript", "TypeScript", (".ts", ".mts", ".cts"), "tree_sitter_typescript", "language_typescript", hljs="typescript"),
    Lang("tsx", "TypeScript (TSX)", (".tsx",), "tree_sitter_typescript", "language_tsx", hljs="typescript"),
    Lang("go", "Go", (".go",), "tree_sitter_go", hljs="go"),
    Lang("rust", "Rust", (".rs",), "tree_sitter_rust", hljs="rust", sep="::"),
]}
EXT_LANG = {e: l.id for l in LANGS.values() for e in l.exts}
CODE_EXTS = tuple(sorted(EXT_LANG))      # 업로드 허용 확장자 (+ .ipynb)


def lang_of_filename(name: str | None) -> str | None:
    if not name:
        return None
    return EXT_LANG.get(PurePath(name).suffix.lower())


def label(lang: str | None) -> str:
    return LANGS[lang].label if lang in LANGS else (lang or "")


# 문제 글에 적힌 "사용 가능한 언어" 제약 (구현 점검의 문법 검사 언어를 정할 때. 없으면 추측)
_LANG_TOKENS = [   # (정규식, 언어 id). 순서 중요: C++·C#를 C보다 먼저
    (r"c\s*\+\+\s*\d*|cpp\d*|g\+\+", "cpp"), (r"c#|csharp", "csharp"), (r"objective-?c", "objc"),
    (r"(?<![\w+#])c(?:\s*\d{2})?(?![\w+#])", "c"), (r"java(?!\s*script)", "java"), (r"kotlin", "kotlin"),
    (r"python\s*3?|pypy\s*3?|파이썬", "python"), (r"type\s*script|\bts\b", "typescript"),
    (r"java\s*script|node(?:\.js)?|\bjs\b|자바스크립트", "javascript"), (r"\bgo(?:lang)?\b", "go"), (r"rust|러스트", "rust"),
    (r"자바(?!\s*스크립트)", "java"), (r"씨\s*플\s*플|c언어", "cpp_or_c"),
]
_CONSTRAINT = [
    re.compile(r"(?:사용|제출|풀이|작성)\s*(?:가능한|할\s*수\s*있는)?\s*언어\s*(?:는|은|:|：|-|=)\s*(?P<l>.+)", re.I),
    re.compile(r"언어\s*제한\s*(?:은|는|:|：|-)?\s*(?P<l>.+)", re.I),
    re.compile(r"(?P<l>[\w+#.\s,/·및와과]+?)\s*(?:으로|로)만\s*(?:작성|제출|풀|구현|해결|코딩)", re.I),
    re.compile(r"(?:allowed|supported|accepted|permitted)\s+languages?\s*(?::|are|is|-)?\s*(?P<l>.+)", re.I),
    re.compile(r"^\s*languages?\s*(?::|：|-)\s*(?P<l>.+)", re.I),
    re.compile(r"(?:must|should|have to)\s+be\s+(?:written|implemented|solved|submitted)\s+(?:only\s+)?in\s+(?P<l>.+)", re.I),
    re.compile(r"(?:submit|write|solve|implement)\s+(?:your\s+)?(?:solution|code|answer)?\s*(?:only\s+)?in\s+(?P<l>[\w+#.\s,/]+?)\s+only\b", re.I),
    re.compile(r"\bonly\s+(?P<l>(?:C\+\+|C|Java|Python|JavaScript|TypeScript|Go|Rust|Kotlin)[\w+#.\s,/]*?)\s+(?:is|are)\s+(?:allowed|accepted|supported)", re.I),
]


def allowed_langs(lines: list[str]) -> list[str]:
    """문제 글에 "C++로만 제출", "사용 언어: C, C++", "Allowed languages: Java" 같은 제약이 있으면 그 언어들 (순서 유지).
    없으면 []. "씨플플"처럼 모호한 말은 cpp로 본다."""
    out: list[str] = []
    for ln in lines:
        for rx in _CONSTRAINT:
            m = rx.search(ln)
            if not m:
                continue
            span = m.group("l")[:120]
            hits: list[tuple[int, str]] = []
            taken: list[tuple[int, int]] = []
            for pat, lid in _LANG_TOKENS:
                for mm in re.finditer(pat, span, re.I):
                    if any(a <= mm.start() < b for a, b in taken):
                        continue
                    taken.append((mm.start(), mm.end()))
                    hits.append((mm.start(), "cpp" if lid == "cpp_or_c" else lid))
            for _, lid in sorted(hits):
                if lid not in out:
                    out.append(lid)
            if hits:
                break
    return out


def guess_lang(text: str) -> str:
    """붙여넣은 코드의 언어 추측 (확장자가 없을 때). 애매하면 python (예전 동작)."""
    import ast
    try:
        ast.parse(text)
        return "python"
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        pass
    t = text
    score = {
        "java": len(re.findall(r"\b(public|private|protected)\s+(static\s+)?(class|void|int|String|boolean)\b|System\.out\.|\bimport\s+java\.", t)),
        "cpp": len(re.findall(r"#include\s*<(iostream|vector|string|map|memory|algorithm)>|\bstd::|\btemplate\s*<|\bcout\s*<<|\bnamespace\s+\w+", t)),
        "c": len(re.findall(r"#include\s*<(stdio|stdlib|string|stdbool|math)\.h>|\bprintf\s*\(|\bmalloc\s*\(|\bint\s+main\s*\(", t)),
        "go": len(re.findall(r"^package\s+\w+|\bfunc\s+(\(\w+\s+\*?\w+\)\s*)?\w+\s*\(|:=|\bfmt\.", t, re.M)),
        "rust": len(re.findall(r"\bfn\s+\w+|\blet\s+mut\b|\bimpl\b|->\s*Option<|println!|\buse\s+std::", t)),
        "typescript": len(re.findall(r":\s*(number|string|boolean|void)\b|\binterface\s+\w+\s*\{|\btype\s+\w+\s*=|\bexport\s+(class|function|interface)", t)),
        "javascript": len(re.findall(r"\bfunction\s+\w+\s*\(|\bconst\s+\w+\s*=\s*(\(|async)|=>|console\.log|module\.exports|\brequire\(", t)),
    }
    if score["c"] and score["cpp"]:
        score["c"] = 0
    if score["typescript"]:
        score["javascript"] = max(0, score["javascript"] - 1)
    best = max(score, key=lambda k: score[k])
    return best if score[best] >= 2 else "python"


# ------------------------------------------------------------------ 파서

@lru_cache(maxsize=None)
def _parser(lang: str):
    spec = LANGS.get(lang)
    if not spec or not spec.module:
        return None
    try:
        import tree_sitter as ts
        mod = importlib.import_module(spec.module)
        return ts.Parser(ts.Language(getattr(mod, spec.fn)()))
    except Exception:   # 휠이 없거나 ABI가 안 맞으면 대체 방식
        return None


def has_parser(lang: str) -> bool:
    return _parser(lang) is not None


def parse(lang: str, text: str):
    p = _parser(lang)
    if p is None:
        return None
    try:
        return p.parse(text.encode("utf-8"))
    except Exception:
        return None


def _l0(n) -> int:
    """노드 시작 줄(0부터)."""
    return n.start_point[0]


def _l1(n) -> int:
    """노드 끝 줄(0부터, 포함). 끝이 다음 줄 0열이면(전처리 줄의 줄바꿈) 그 앞 줄."""
    r, c = n.end_point
    return r - 1 if c == 0 and r > n.start_point[0] else r


def error_ratio(tree, n_lines: int) -> float:
    """ERROR 노드가 덮는 줄 비율 (최상위 ERROR만)."""
    if tree is None or not tree.root_node.has_error:
        return 0.0
    bad: set[int] = set()
    stack = [tree.root_node]
    while stack:
        n = stack.pop()
        if n.type == "ERROR":
            bad.update(range(_l0(n), _l1(n) + 1))
            continue
        if n.has_error:
            stack.extend(n.children)
    return len(bad) / max(1, n_lines)


COMMENT_TYPES = {"comment", "line_comment", "block_comment"}


def comment_lines(tree, offset: int = 1) -> set[int]:
    """주석 노드가 있는 줄 (전역 번호 = offset + 0부터 줄)."""
    out: set[int] = set()
    if tree is None:
        return out
    stack = [tree.root_node]
    while stack:
        n = stack.pop()
        if n.type in COMMENT_TYPES:
            out.update(range(_l0(n) + offset, _l1(n) + offset + 1))
            continue
        stack.extend(n.children)
    return out


# ------------------------------------------------------------------ 정의 노드

@dataclass
class DefNode:
    start: int            # 전역 줄 번호(1부터, 포함)
    end: int
    name: str             # 한정 이름 (Class.method, ns::f)
    kind: str             # function | method | class
    short: str = ""       # 마지막 이름 (생성자 판별용)
    owner: str = ""       # 감싸는 클래스 이름
    node: object = field(default=None, repr=False)   # tree-sitter 노드
    body: object = field(default=None, repr=False)   # 본문 블록 노드 (없으면 None: 선언만)


_FUNC = {
    "java": {"method_declaration", "constructor_declaration", "compact_constructor_declaration"},
    "c": {"function_definition"},
    "cpp": {"function_definition"},
    "javascript": {"function_declaration", "generator_function_declaration", "method_definition"},
    "typescript": {"function_declaration", "generator_function_declaration", "method_definition"},
    "go": {"function_declaration", "method_declaration"},
    "rust": {"function_item"},
}
_FUNC["tsx"] = _FUNC["typescript"]
_CLASS = {
    "java": {"class_declaration", "interface_declaration", "enum_declaration", "record_declaration", "annotation_type_declaration"},
    "c": set(),
    "cpp": {"class_specifier", "struct_specifier", "union_specifier"},
    "javascript": {"class_declaration", "class"},
    "typescript": {"class_declaration", "abstract_class_declaration", "interface_declaration", "class"},
    "go": {"type_declaration"},
    "rust": {"impl_item", "trait_item", "struct_item", "enum_item"},
}
_CLASS["tsx"] = _CLASS["typescript"]
# 이름 없이 펼치는(안의 정의를 최상위처럼 보는) 노드
_UNWRAP = {"export_statement", "template_declaration", "decorated_definition", "ambient_declaration"}
# 이름을 붙여 펼치는 노드 (네임스페이스)
_NAMESPACE = {"namespace_definition", "mod_item", "internal_module", "module", "linkage_specification"}
_BODY_TYPES = {"block", "compound_statement", "statement_block", "constructor_body", "function_body"}
_VAR_DECL = {"lexical_declaration", "variable_declaration"}
_FN_VALUES = {"arrow_function", "function_expression", "function", "generator_function"}


def _text(n) -> str:
    return n.text.decode("utf-8", "replace") if n is not None else ""


def _c_declarator_name(n) -> str:
    """C/C++ function_definition의 이름: declarator 사슬을 따라 function_declarator.declarator까지."""
    d = n.child_by_field_name("declarator")
    for _ in range(8):
        if d is None:
            return ""
        if d.type == "function_declarator":
            inner = d.child_by_field_name("declarator")
            return _text(inner).replace(" ", "") if inner is not None else ""
        d = d.child_by_field_name("declarator") or next((c for c in d.named_children if "declarator" in c.type), None)
    return ""


def _name_of(lang: str, n) -> str:
    if lang in ("c", "cpp") and n.type == "function_definition":
        return _c_declarator_name(n)
    if lang == "go" and n.type == "type_declaration":
        spec = next((c for c in n.named_children if c.type in ("type_spec", "type_alias")), None)
        return _text(spec.child_by_field_name("name")) if spec is not None else ""
    if lang == "rust" and n.type == "impl_item":
        t = re.sub(r"<.*>", "", _text(n.child_by_field_name("type"))).strip()
        tr = n.child_by_field_name("trait")
        return f"{t} ({_text(tr)})" if tr is not None else t
    nm = n.child_by_field_name("name")
    return _text(nm)


def _class_body(lang: str, n):
    b = n.child_by_field_name("body")
    if b is not None:
        return b
    return next((c for c in n.children if c.type in ("class_body", "field_declaration_list", "declaration_list",
                                                     "interface_body", "enum_body", "object_type")), None)


def _func_body(n):
    b = n.child_by_field_name("body")
    if b is not None and b.type in _BODY_TYPES | {"expression_statement"}:
        return b
    return next((c for c in n.children if c.type in _BODY_TYPES), None)


def _go_receiver(n) -> str:
    r = n.child_by_field_name("receiver")
    m = re.search(r"\*?\s*([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*\)\s*$", _text(r)) if r is not None else None
    return m.group(1) if m else ""


def def_nodes(lang: str, tree, offset: int = 1) -> list[DefNode]:
    """모든 함수·메서드·클래스 (중첩 포함). offset = 파싱한 텍스트의 첫 줄 전역 번호."""
    out: list[DefNode] = []
    if tree is None:
        return out
    F, C, sep = _FUNC.get(lang, set()), _CLASS.get(lang, set()), LANGS[lang].sep

    def add(n, name, kind, short, owner, body, start_node=None):
        out.append(DefNode(_l0(start_node or n) + offset, _l1(n) + offset, name, kind, short, owner, n, body))

    def walk(node, prefix: str, owner: str, depth: int) -> None:
        if depth > 40:
            return
        for ch in node.named_children:
            t = ch.type
            if t in _UNWRAP:
                walk(ch, prefix, owner, depth + 1)
            elif t in _NAMESPACE:
                nm = _name_of(lang, ch)
                body = ch.child_by_field_name("body") or next((c for c in ch.named_children if c.type == "declaration_list"), None)
                if body is not None:
                    walk(body, f"{prefix}{nm}{sep}" if nm else prefix, owner, depth + 1)
            elif t in F:
                nm = _name_of(lang, ch)
                if lang == "go" and t == "method_declaration":
                    rv = _go_receiver(ch)
                    full = f"{prefix}{rv}.{nm}" if rv else prefix + nm
                    add(ch, full, "method", nm, rv, _func_body(ch))
                else:
                    add(ch, prefix + nm, "method" if owner else "function", nm.split("::")[-1], owner, _func_body(ch))
                body = _func_body(ch)
                if body is not None:   # 함수 안의 함수·클래스
                    walk(body, prefix + nm + sep, "", depth + 1)
            elif t in C and _class_body(lang, ch) is not None or (lang == "go" and t == "type_declaration"):
                nm = _name_of(lang, ch)
                add(ch, prefix + nm, "class", nm, owner, None)
                body = _class_body(lang, ch)
                if body is not None:
                    walk(body, prefix + nm + ("::" if lang == "rust" else sep), nm.split(" (")[0], depth + 1)
            elif t in _VAR_DECL or (t == "field_definition" or t == "public_field_definition"):
                # const f = (x) => {...} / class 필드 f = () => {...}
                decls = [c for c in ch.named_children if c.type == "variable_declarator"] or [ch]
                for d in decls:
                    v = d.child_by_field_name("value")
                    if v is not None and v.type in _FN_VALUES:
                        nm = _text(d.child_by_field_name("name") or d.child_by_field_name("property"))
                        if nm:
                            add(ch, prefix + nm, "method" if owner else "function", nm, owner, _func_body(v))
                            b = _func_body(v)
                            if b is not None:
                                walk(b, prefix + nm + sep, "", depth + 1)
            elif lang in ("c", "cpp") and t in ("declaration", "type_definition", "field_declaration"):
                # struct Foo {...}; / typedef struct {...} Foo; / 클래스 안의 struct
                for c in ch.named_children:
                    if c.type in C and _class_body(lang, c) is not None:
                        nm = _name_of(lang, c) or _text(ch.child_by_field_name("declarator"))
                        add(ch, prefix + nm, "class", nm, owner, None)
                        walk(_class_body(lang, c), prefix + nm + sep, nm, depth + 1)
            elif ch.named_child_count and t not in COMMENT_TYPES and depth < 3 and t in ("expression_statement",):
                # module.exports = class {...} 같은 경우는 무시 (청크는 모듈 코드)
                continue
    walk(tree.root_node, "", "", 0)
    return out


@dataclass
class Item:
    start: int
    end: int
    kind: str      # function | class | module
    name: str
    node: object = field(default=None, repr=False)


def top_items(lang: str, tree, offset: int = 1) -> list[Item]:
    """청크 후보: 최상위 노드 하나씩 (네임스페이스·export는 펼침). 정의면 function/class, 아니면 module."""
    out: list[Item] = []
    if tree is None:
        return out
    F, C, sep = _FUNC.get(lang, set()), _CLASS.get(lang, set()), LANGS[lang].sep

    def walk(node, prefix: str) -> None:
        for ch in node.named_children:
            t = ch.type
            s, e = _l0(ch) + offset, _l1(ch) + offset
            if t in COMMENT_TYPES or t in ("attribute_item", "inner_attribute_item"):   # 주석처럼 다음 정의에 붙임
                continue
            if t in _UNWRAP:
                inner = [c for c in ch.named_children if c.type not in COMMENT_TYPES]
                target = next((c for c in inner if c.type in F | C | _VAR_DECL | _NAMESPACE), None)
                if target is not None:
                    k, nm = _item_kind(lang, target, F, C)
                    out.append(Item(s, e, k, prefix + nm if nm else "module code", target))
                    continue
                out.append(Item(s, e, "module", "module code", ch))
            elif t in _NAMESPACE:
                nm = _name_of(lang, ch)
                body = ch.child_by_field_name("body") or next((c for c in ch.named_children if c.type == "declaration_list"), None)
                if body is not None:
                    before = len(out)
                    walk(body, f"{prefix}{nm}{sep}" if nm else prefix)
                    if len(out) == before:
                        out.append(Item(s, e, "module", nm or "module code", ch))
                    else:   # 네임스페이스 여는 줄·닫는 줄은 첫·마지막 항목에 붙인다
                        out[before].start = min(out[before].start, s)
                        out[-1].end = max(out[-1].end, e)
                else:
                    out.append(Item(s, e, "module", nm or "module code", ch))
            else:
                k, nm = _item_kind(lang, ch, F, C)
                out.append(Item(s, e, k, prefix + nm if nm else "module code", ch))
    walk(tree.root_node, "")
    return out


def _item_kind(lang: str, n, F, C) -> tuple[str, str]:
    t = n.type
    if t in F:
        nm = _name_of(lang, n)
        if lang == "go" and t == "method_declaration":
            rv = _go_receiver(n)
            return "function", f"{rv}.{nm}" if rv else nm
        return "function", nm
    if t in C and (_class_body(lang, n) is not None or lang == "go"):
        return "class", _name_of(lang, n)
    if t in _VAR_DECL:
        d = next((c for c in n.named_children if c.type == "variable_declarator"), None)
        v = d.child_by_field_name("value") if d is not None else None
        if v is not None and v.type in _FN_VALUES:
            return "function", _text(d.child_by_field_name("name"))
        if v is not None and v.type == "class":
            return "class", _text(d.child_by_field_name("name"))
    if lang in ("c", "cpp") and t in ("declaration", "type_definition"):
        for c in n.named_children:
            if c.type in C and _class_body(lang, c) is not None:
                return "class", _name_of(lang, c) or _text(n.child_by_field_name("declarator"))
    return "module", ""


def class_members(lang: str, item: Item, offset: int = 1) -> list[Item]:
    """큰 클래스를 메서드 단위로 나눌 때: 클래스 본문의 함수 정의."""
    out: list[Item] = []
    n = item.node
    if n is None:
        return out
    if lang in ("c", "cpp") and n.type in ("declaration", "type_definition"):
        n = next((c for c in n.named_children if c.type in _CLASS[lang]), n)
    body = _class_body(lang, n)
    if body is None:
        return out
    F = _FUNC.get(lang, set())
    for ch in body.named_children:
        tgt = ch
        if ch.type in _UNWRAP:
            tgt = next((c for c in ch.named_children if c.type in F), ch)
        if tgt.type in F or (tgt.type in ("field_definition", "public_field_definition")
                             and (v := tgt.child_by_field_name("value")) is not None and v.type in _FN_VALUES):
            nm = _name_of(lang, tgt) or _text(tgt.child_by_field_name("property"))
            out.append(Item(_l0(ch) + offset, _l1(ch) + offset, "method", f"{item.name}{LANGS[lang].sep}{nm}", tgt))
    return out


# ------------------------------------------------------------------ 대체: 중괄호 짝 맞추기

_SIG = re.compile(r"([A-Za-z_][\w:]*)\s*(?:<[^<>()]*>)?\s*\([^;]*$|([A-Za-z_]\w*)\s*(?:=|:)\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*=>)")
_CLS = re.compile(r"\b(class|struct|interface|enum|impl|trait|record)\s+([A-Za-z_]\w*)")
_CTRL_KW = {"if", "for", "while", "switch", "catch", "return", "sizeof", "else", "do", "try", "match", "loop", "unsafe"}


def _strip_strings_comments(line: str, in_block: bool) -> tuple[str, bool]:
    """한 줄에서 문자열·주석을 빼고 중괄호 셈용 텍스트를 돌려준다 (여러 줄 주석 상태 유지)."""
    out, i, n = [], 0, len(line)
    while i < n:
        if in_block:
            j = line.find("*/", i)
            if j < 0:
                return "".join(out), True
            i, in_block = j + 2, False
            continue
        c = line[i]
        if line.startswith("//", i):
            break
        if line.startswith("/*", i):
            in_block, i = True, i + 2
            continue
        if c in "\"'`":
            q, i = c, i + 1
            while i < n and line[i] != q:
                i += 2 if line[i] == "\\" else 1
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out), in_block


def brace_spans(lines: list[str], s: int, e: int) -> list[tuple[int, int, str, str, int]]:
    """중괄호 블록 → (시작, 끝, 이름, kind, 깊이). 시작은 여는 중괄호가 있는 줄 또는 바로 위 시그니처 줄."""
    out: list[tuple[int, int, str, str, int]] = []
    depth, in_block = 0, False
    stack: list[tuple[int, int]] = []    # (시작 줄, 깊이)
    for ln in range(s, e + 1):
        code, in_block = _strip_strings_comments(lines[ln - 1], in_block)
        for ch in code:
            if ch == "{":
                start = ln
                head = code.split("{")[0].strip()
                if not head and ln > s:   # K&R이 아닌 스타일: 시그니처가 윗줄
                    start = ln - 1
                stack.append((start, depth))
                depth += 1
            elif ch == "}" and stack:
                st, d = stack.pop()
                depth = d
                head = " ".join(x.strip() for x in lines[st - 1:ln][:2])
                mc = _CLS.search(head)
                ms = _SIG.search(head.split("{")[0])
                if mc:
                    out.append((st, ln, mc.group(2), "class", d))
                elif ms and (ms.group(1) or ms.group(2)) and (ms.group(1) or "").split("::")[-1] not in _CTRL_KW:
                    nm = ms.group(1) or ms.group(2)
                    out.append((st, ln, nm, "function", d))
    return sorted(out)


# ------------------------------------------------------------------ 문법 검사 (구현 점검)

# 본문 조각을 다시 볼 틀: (앞, 뒤, 설명). 앞 줄 수만큼 줄 번호를 빼서 알려 준다.
_WRAPS = {
    "java": [("class _W {\n", "\n}", "메서드로"), ("class _W { void _f() {\n", "\n} }", "메서드 본문으로")],
    "c": [("void _f(void) {\n", "\n}", "함수 본문으로")],
    "cpp": [("void _f() {\n", "\n}", "함수 본문으로"), ("class _W {\n", "\n};", "클래스 멤버로")],
    "javascript": [("class _W {\n", "\n}", "메서드로"), ("function _f() {\n", "\n}", "함수 본문으로")],
    "typescript": [("class _W {\n", "\n}", "메서드로"), ("function _f() {\n", "\n}", "함수 본문으로")],
    "go": [("package main\n", "", "파일로"), ("package main\nfunc _f() {\n", "\n}", "함수 본문으로")],
    "rust": [("impl _W {\n", "\n}", "메서드로"), ("fn _f() {\n", "\n}", "함수 본문으로")],
}
_WRAPS["tsx"] = _WRAPS["typescript"]


def _first_error(tree) -> tuple[int, str] | None:
    stack = [tree.root_node]
    best = None
    while stack:
        n = stack.pop()
        if n.type == "ERROR" or n.is_missing:
            cand = (n.start_point[0], f"'{n.type}' 빠짐" if n.is_missing else "")
            if best is None or cand[0] < best[0]:
                best = cand
            continue
        if n.has_error:
            stack.extend(n.children)
    return best


def syntax_check(lang: str, code: str) -> tuple[bool | None, str]:
    """(통과 여부, 안내). 파서가 없는 언어는 (None, '문법 검사 안 함')."""
    if not has_parser(lang):
        return None, f"{label(lang)}는 문법 검사를 하지 않아요 (AI 점검만 해요)"
    tree = parse(lang, code)
    if tree is None:
        return None, "코드를 해석하지 못했어요"
    if not tree.root_node.has_error:
        return True, "문법 오류 없음"
    first = _first_error(tree)
    for pre, post, what in _WRAPS.get(lang, []):
        t2 = parse(lang, pre + code + post)
        if t2 is not None and not t2.root_node.has_error:
            return True, f"문법 오류 없음 ({what} 해석)"
    ln, extra = first or (0, "")
    return False, f"{ln + 1}번째 줄 근처 문법 오류" + (f": {extra}" if extra else "")


# ------------------------------------------------------------------ import 줄

_IMPORT_RE = {
    "java": re.compile(r"^\s*import\s+[\w.*]+\s*;"),
    "c": re.compile(r"^\s*#\s*include\b"),
    "cpp": re.compile(r"^\s*#\s*include\b|^\s*using\s+namespace\b|^\s*using\s+std::"),
    "javascript": re.compile(r"^\s*import\b|\brequire\s*\(\s*['\"]"),
    "typescript": re.compile(r"^\s*import\b|\brequire\s*\(\s*['\"]"),
    "go": re.compile(r"^\s*import\b"),
    "rust": re.compile(r"^\s*(pub\s+)?use\s+|^\s*extern\s+crate\b"),
}
_IMPORT_RE["tsx"] = _IMPORT_RE["typescript"]


def file_imports(lang: str, lines: list[str], s: int, e: int) -> list[str]:
    """원문 [s, e] 줄의 import/include/use 문. Go의 `import (...)` 묶음은 한 문장으로."""
    rx = _IMPORT_RE.get(lang)
    out: list[str] = []
    if rx is None:
        return out
    ln = s
    while ln <= e:
        t = lines[ln - 1]
        if rx.search(t):
            if lang == "go" and t.rstrip().endswith("("):
                block = [t.strip()]
                while ln < e and not lines[ln].strip().startswith(")"):
                    ln += 1
                    block.append(lines[ln - 1].strip())
                ln += 1
                block.append(")")
                out.append(" ".join(x for x in block if x))
            else:
                out.append(t.strip())
        ln += 1
    return list(dict.fromkeys(out))
