"""v3-3 끼울 수 있는 검색 부품: vector(임베딩)와 reranker. 기본은 둘 다 없음(CPU 서버에서 추가 설치 없이 동작).

- Embedder: `/v1/embeddings`를 말하는 아무 서버(llama.cpp · vLLM · TEI · Ollama · OpenAI API). 설정 OTP_EMBED_PROVIDER=openai_compat,
  OTP_EMBED_BASE_URL, OTP_EMBED_MODEL, OTP_EMBED_API_KEY. 차원은 모델이 정함.
- Reranker: `/rerank` 서버(llama.cpp `/v1/rerank` · Jina · Cohere 꼴 {query, documents} → results[{index, relevance_score}],
  TEI 꼴 {query, texts} → [{index, score}]) 또는 `llm`(싼 LLM에 후보 목록을 주고 순서를 받음). OTP_RERANK_PROVIDER=openai_compat|llm.
- 응답이 없거나 시간이 넘으면 예외 대신 None을 돌려줘서, 이번 검색은 그 부품 없이 한다 (job은 실패하지 않음, 경고만).
numpy가 있으면 쓰고, 없으면 순수 파이썬으로 내적 (조각 수천 개 × 1024차원은 1초 안팎).
"""
from __future__ import annotations

import logging
import math
import time
from array import array

import httpx

from ..config import settings

log = logging.getLogger("otp.retrieve")
EMBED_BATCH = 32
EMBED_CHARS = 2000      # 조각 하나를 임베딩할 때 앞부분만 (bge-m3 8k 토큰 안)

try:   # 선택
    import numpy as _np
except Exception:   # noqa: BLE001
    _np = None


def _norm(v: list[float]) -> array:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return array("f", (x / n for x in v))


class Embedder:
    name = "none"

    async def embed(self, texts: list[str]) -> list[array] | None:
        return None


class OpenAICompatEmbedder(Embedder):
    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = 30.0):
        self.base, self.model, self.key, self.timeout = base_url.rstrip("/"), model, api_key, timeout
        self.name = f"openai_compat:{model or 'default'}"

    async def embed(self, texts: list[str]) -> list[array] | None:
        out: list[array] = []
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as cl:
                for i in range(0, len(texts), EMBED_BATCH):
                    body = {"input": [t[:EMBED_CHARS] or " " for t in texts[i:i + EMBED_BATCH]]}
                    if self.model:
                        body["model"] = self.model
                    r = await cl.post(f"{self.base}/embeddings", json=body, headers=headers)
                    r.raise_for_status()
                    data = sorted(r.json()["data"], key=lambda x: x.get("index", 0))
                    out += [_norm(x["embedding"]) for x in data]
        except Exception as e:   # noqa: BLE001
            log.warning("embedding unavailable: %s", e)
            return None
        return out if len(out) == len(texts) else None


class Reranker:
    name = "none"

    async def rerank(self, query: str, texts: list[str]) -> list[float] | None:
        return None


class OpenAICompatReranker(Reranker):
    def __init__(self, base_url: str, model: str, api_key: str = "", timeout: float = 30.0):
        self.base, self.model, self.key, self.timeout = base_url.rstrip("/"), model, api_key, timeout
        self.name = f"openai_compat:{model or 'default'}"

    async def rerank(self, query: str, texts: list[str]) -> list[float] | None:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        docs = [t[:EMBED_CHARS] or " " for t in texts]
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as cl:
                body = {"query": query[:EMBED_CHARS], "documents": docs, "top_n": len(docs)}
                if self.model:
                    body["model"] = self.model
                r = await cl.post(f"{self.base}/rerank", json=body, headers=headers)
                if r.status_code in (404, 422):   # TEI 꼴
                    r = await cl.post(f"{self.base}/rerank", json={"query": query[:EMBED_CHARS], "texts": docs}, headers=headers)
                r.raise_for_status()
                js = r.json()
        except Exception as e:   # noqa: BLE001
            log.warning("reranker unavailable: %s", e)
            return None
        rows = js.get("results") if isinstance(js, dict) else js
        scores = [float("-inf")] * len(texts)
        for x in rows or []:
            i = x.get("index")
            if isinstance(i, int) and 0 <= i < len(texts):
                scores[i] = float(x.get("relevance_score", x.get("score", 0.0)))
        return scores


class LLMReranker(Reranker):
    """싼 LLM 한 번으로 후보 순서를 받음 (후보마다 앞 300자). 실패하면 None."""
    name = "llm"

    def __init__(self, llm=None):
        self.llm = llm

    async def rerank(self, query: str, texts: list[str]) -> list[float] | None:
        if self.llm is None:
            return None
        from ..generate import call_json
        cands = "\n".join(f"[{i}] {t[:300]}" for i, t in enumerate(texts))
        res = await call_json(self.llm, "검색 결과 재정렬기입니다. 질의에 답하는 데 필요한 조각 번호를 관련 높은 순으로 고르세요. JSON만.",
                              f"질의: {query[:1500]}\n\n후보:\n{cands}\n\n출력: {{\"order\": [번호, ...]}} (관련 있는 것만, 최대 {min(12, len(texts))}개)",
                              purpose="rerank", schema_hint='{"order": [int]}', max_tokens=400, temperature=0.0, reasoning="none")
        order = (res.obj or {}).get("order")
        if not isinstance(order, list):
            return None
        scores = [0.0] * len(texts)
        for r, i in enumerate(x for x in order if isinstance(x, int) and 0 <= x < len(texts)):
            scores[i] = 100.0 - r
        return scores


def get_embedder() -> Embedder | None:
    p = (settings.embed_provider or "none").lower()
    if p in ("", "none") or not settings.embed_base_url:
        return None
    return OpenAICompatEmbedder(settings.embed_base_url, settings.embed_model, settings.embed_api_key, settings.retrieve_timeout)


def get_reranker(llm=None) -> Reranker | None:
    p = (settings.rerank_provider or "none").lower()
    if p == "llm":
        return LLMReranker(llm)
    if p in ("", "none") or not settings.rerank_base_url:
        return None
    return OpenAICompatReranker(settings.rerank_base_url, settings.rerank_model, settings.rerank_api_key, settings.retrieve_timeout)


def dot_all(q: array, mat: list[array]) -> list[float]:
    if _np is not None and mat:
        m = _np.frombuffer(b"".join(v.tobytes() for v in mat), dtype=_np.float32).reshape(len(mat), -1)
        return (m @ _np.frombuffer(q.tobytes(), dtype=_np.float32)).tolist()
    return [sum(a * b for a, b in zip(q, v)) for v in mat]


def timed() -> float:
    return time.perf_counter()
