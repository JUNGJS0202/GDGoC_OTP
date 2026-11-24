"""v3-3 BM25 (메인 1). 의존성 없이 직접 구현.

토큰화: 코드 이름 쪼개기(camelCase·snake_case → 부분 + 전체), 영어 소문자·간단한 어간, 한국어는 글자 2-gram(형태소 분석기 없이).
파일 경로 낱말은 조각의 토큰에 PATH_WEIGHT번 더해 가중치를 준다.
"""
from __future__ import annotations

import math
import re
from collections import Counter

K1, B, PATH_WEIGHT = 1.2, 0.75, 2
_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+(?:\.[0-9]+)?|[가-힣]+")
_CAMEL = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+")
STOP = {"the", "a", "an", "of", "to", "in", "and", "or", "is", "are", "be", "for", "on", "with", "this", "that", "it", "as", "by", "at",
        "if", "else", "return", "int", "void", "char", "def", "self", "const", "static", "unsigned", "uint", "true", "false", "null",
        "none", "import", "from", "include", "define", "while", "break", "continue", "elif", "pass", "new", "public", "private"}


def _stem(w: str) -> str:
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 4 and w.endswith("es"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for m in _WORD.finditer(text or ""):
        w = m.group(0)
        if "가" <= w[0] <= "힣":
            out += [w] if len(w) == 1 else [w[i:i + 2] for i in range(len(w) - 1)]
            continue
        if w[0].isdigit():
            continue
        low = w.lower()
        parts = [p.lower() for x in w.split("_") for p in _CAMEL.findall(x)] if ("_" in w or not w.islower()) else []
        if low not in STOP and len(low) > 1:
            out.append(_stem(low))
        out += [_stem(p) for p in parts if p != low and len(p) > 1 and p not in STOP]
    return out


class BM25:
    def __init__(self, docs: list[list[str]]):
        self.n = len(docs)
        self.len = [len(d) for d in docs]
        self.avg = (sum(self.len) / self.n) if self.n else 1.0
        self.post: dict[str, list[tuple[int, int]]] = {}
        for i, d in enumerate(docs):
            for t, c in Counter(d).items():
                self.post.setdefault(t, []).append((i, c))
        self.idf = {t: math.log(1 + (self.n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in self.post.items()}

    def search(self, query: list[str], k: int = 50) -> list[tuple[int, float]]:
        sc: dict[int, float] = {}
        for t in set(query):
            for i, c in self.post.get(t, ()):
                sc[i] = sc.get(i, 0.0) + self.idf[t] * c * (K1 + 1) / (c + K1 * (1 - B + B * self.len[i] / self.avg))
        return sorted(sc.items(), key=lambda x: -x[1])[:k]

    def to_dict(self) -> dict:
        return {"len": self.len, "post": self.post}

    @classmethod
    def from_dict(cls, d: dict) -> "BM25":
        o = cls.__new__(cls)
        o.len, o.post = d["len"], {t: [tuple(x) for x in p] for t, p in d["post"].items()}
        o.n = len(o.len)
        o.avg = (sum(o.len) / o.n) if o.n else 1.0
        o.idf = {t: math.log(1 + (o.n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in o.post.items()}
        return o


def piece_tokens(text: str, path: str) -> list[str]:
    return tokenize(text) + tokenize(path.replace("/", " ").replace(".", " ")) * PATH_WEIGHT
