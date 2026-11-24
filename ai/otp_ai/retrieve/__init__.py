"""v3-3 검색(RAG). 메인 = BM25 + symbol·호출 관계 + RRF (모델 없이 CPU). vector·reranker는 끼울 수 있게, 기본 없음.

    idx = RetrievalIndex.build(src)                       # 조각 + BM25 + symbol (수백 ms)
    await idx.ensure_vectors(get_embedder())               # 선택: 임베딩 (없거나 실패하면 건너뜀)
    hits = await idx.search(query, seeds=[(s, e)], k=8, budget=8000, reranker=get_reranker(llm))

검색기는 settings.retrieve("bm25,symbol" 기본, "vector"를 넣으면 임베딩도)로 켜고 끈다. 모든 검색기는
[(조각 id, 점수)]를 돌려주고 RRF가 있는 것만 합친다. 결과 조각은 원문 전역 줄 범위라 근거 줄 체계가 그대로다.
"""
from __future__ import annotations

import json
import time
import zlib
from dataclasses import dataclass, field

from ..config import settings
from ..ingest.source import Source
from .bm25 import BM25, piece_tokens, tokenize
from .pieces import Piece, build_pieces
from .plug import Embedder, Reranker, dot_all, get_embedder, get_reranker
from .symbols import SymbolIndex

RRF_K = 60
RERANK_POOL = 30


def rrf(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    sc: dict[int, float] = {}
    for r in rankings:
        for rank, pid in enumerate(r, 1):
            sc[pid] = sc.get(pid, 0.0) + 1.0 / (k + rank)
    return sorted(sc.items(), key=lambda x: -x[1])


def enabled() -> set[str]:
    return {x.strip() for x in (settings.retrieve or "").split(",") if x.strip()}


@dataclass
class SearchResult:
    pieces: list[Piece]
    forced: list[int]                      # 근거 줄 안 이름의 정의 (순위와 상관없이 맨 앞)
    used: list[str]                        # 실제로 쓴 검색기
    ms: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def ranges(self) -> list[tuple[int, int]]:
        return [(p.start, p.end) for p in self.pieces]

    def as_context(self) -> list[dict]:
        return [{"path": p.path, "lines": [p.start, p.end]} for p in self.pieces]


class RetrievalIndex:
    def __init__(self, src: Source, pieces: list[Piece], bm25: BM25, sym: SymbolIndex):
        self.src, self.pieces, self.bm25, self.sym = src, pieces, bm25, sym
        self.vectors = None            # list[array] (정규화)
        self.vector_model: str | None = None
        self.build_ms = 0.0

    @classmethod
    def build(cls, src: Source) -> "RetrievalIndex":
        t0 = time.perf_counter()
        pieces = build_pieces(src)
        bm = BM25([piece_tokens(src.text(p.start, p.end), p.path) for p in pieces])
        sym = SymbolIndex.build(src, pieces)
        o = cls(src, pieces, bm, sym)
        o.build_ms = (time.perf_counter() - t0) * 1000
        return o

    def text(self, p: Piece) -> str:
        return self.src.text(p.start, p.end)

    async def ensure_vectors(self, emb: Embedder | None) -> bool:
        if emb is None:
            return False
        if self.vectors is not None and self.vector_model == emb.name:
            return True
        vs = await emb.embed([f"{p.path}\n{self.text(p)}" for p in self.pieces])
        if vs is None:
            return False
        self.vectors, self.vector_model = vs, emb.name
        return True

    def pieces_of(self, ranges: list[tuple[int, int]]) -> set[int]:
        return {p.id for p in self.pieces for s, e in ranges if p.start <= e and s <= p.end}

    async def search(self, query: str, seeds: list[tuple[int, int]] | None = None, *, k: int = 8, budget: int = 8000,
                     use: set[str] | None = None, embedder: Embedder | None = None, reranker: Reranker | None = None,
                     exclude_seed: bool = True) -> SearchResult:
        """query: 개념 이름·요약·질문 글. seeds: 근거 줄(개념 범위) — 그 안의 이름으로 symbol 탐색, 결과에서는 뺌.
        budget: 결과 조각 토큰 합 상한 (forced 정의 포함)."""
        use = enabled() if use is None else use
        seeds = seeds or []
        seed_ids = self.pieces_of(seeds) if exclude_seed else set()
        seed_text = "\n".join(self.src.text(s, e) for s, e in seeds)
        rankings, used, ms, warn = [], [], {}, []
        t = time.perf_counter()
        if "bm25" in use:
            qt = tokenize(query) + tokenize(seed_text)[:200]
            rankings.append([pid for pid, _ in self.bm25.search(qt, 60) if pid not in seed_ids])
            used.append("bm25")
        ms["bm25"] = (time.perf_counter() - t) * 1000
        forced: list[int] = []
        t = time.perf_counter()
        if "symbol" in use:
            names = self.sym.names_in(seed_text) + [n for n in self.sym.names_in(query)]
            names = list(dict.fromkeys(names))
            if names:
                rankings.append([pid for pid, _ in self.sym.search(names, seed_ids, 60)])
                # 근거 줄 안 이름의 정의는 맨 앞에. 질의가 코드(학생 제출 코드)면 그 안의 이름도 (부르는 함수의 정의)
                code_q = query.count("(") >= 2 or ";" in query
                forced = [pid for pid in self.sym.definition_pieces(self.sym.names_in(seed_text) + (self.sym.names_in(query) if code_q else []))
                          if pid not in seed_ids]
                used.append("symbol")
        ms["symbol"] = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        if "vector" in use:
            emb = embedder or get_embedder()
            if emb is not None and await self.ensure_vectors(emb):
                qv = await emb.embed([query + "\n" + seed_text[:1500]])
                if qv:
                    sims = dot_all(qv[0], self.vectors)
                    rankings.append([pid for pid in sorted(range(len(sims)), key=lambda i: -sims[i]) if pid not in seed_ids][:60])
                    used.append("vector")
                else:
                    warn.append("vector: 질의 임베딩 실패 → 건너뜀")
            else:
                warn.append("vector: 임베딩 서버 없음·실패 → 건너뜀")
        ms["vector"] = (time.perf_counter() - t) * 1000
        fused = [pid for pid, _ in (rrf(rankings) if len(rankings) > 1 else [(p, 0) for p in (rankings[0] if rankings else [])])]
        t = time.perf_counter()
        rr = reranker if reranker is not None else (get_reranker() if "rerank" in use else None)
        if rr is not None and fused:
            pool = fused[:RERANK_POOL]
            sc = await rr.rerank(query + ("\n" + seed_text[:800] if seed_text else ""), [f"{self.pieces[i].path}\n{self.text(self.pieces[i])}" for i in pool])
            if sc is not None:
                fused = [pool[i] for i in sorted(range(len(pool)), key=lambda i: -sc[i])] + fused[RERANK_POOL:]
                used.append("rerank")
            else:
                warn.append("rerank: 서버 없음·실패 → RRF 순위 그대로")
        ms["rerank"] = (time.perf_counter() - t) * 1000
        out, acc = [], 0
        for pid in list(dict.fromkeys(forced + fused)):
            p = self.pieces[pid]
            if len(out) >= k + len(forced) or acc + p.tokens > budget:
                continue
            out.append(p)
            acc += p.tokens
        return SearchResult(out, forced, used, ms, warn)

    # 백엔드 저장용 (retrieval_index(job_id, kind, data)): bm25·symbol은 원문에서 언제든 다시 만들 수 있어 조각만 저장해도 됨
    def to_bytes(self) -> bytes:
        return zlib.compress(json.dumps({"pieces": [p.as_dict() for p in self.pieces], "bm25": self.bm25.to_dict()}).encode())


def index_for(src: Source) -> RetrievalIndex:
    """원문마다 한 번 만든 색인을 붙여 둠 (Source 객체에 캐시)."""
    idx = getattr(src, "_rindex", None)
    if idx is None:
        idx = RetrievalIndex.build(src)
        src._rindex = idx
    return idx


def should_retrieve(src: Source) -> bool:
    """검색을 쓰는 입력: 폴더 과제(문서 6개 이상)이거나 원문이 settings.retrieve_min_tokens(24k)를 넘을 때.
    작은 낱개 파일은 지금처럼 근거 줄 주변만 (요청이 그대로)."""
    if not enabled():
        return False
    from ..generate import estimate_tokens
    return len(src.documents) >= settings.file_list_min_docs or estimate_tokens("\n".join(src.lines)) > settings.retrieve_min_tokens


__all__ = ["RetrievalIndex", "SearchResult", "index_for", "should_retrieve", "rrf", "enabled", "get_embedder", "get_reranker", "tokenize"]
