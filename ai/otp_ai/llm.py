"""LLM 클라이언트: OpenAI 호환 서버 + 가짜 LLM, 직렬 우선순위 잠금, 전체 호출 로그.

- 한 번에 한 호출만 (AI 계획 §0 단일 처리). 사용자가 기다리는 호출(priority=0)이 생성(priority=1)보다 먼저.
- 모든 호출 기록(요청 원문, 출력 원문, 생각 원문, 토큰, 종료 사유, 지연)을 log_hook에 넘긴다.
  저장(DB 테이블, 파일 등)은 호출하는 쪽이 정한다. log_hook이 없으면 기록하지 않는다.
"""
from __future__ import annotations

import asyncio
import heapq
import itertools
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Union

import httpx

from .config import settings

PRIORITY_INTERACTIVE = 0
PRIORITY_GENERATE = 1


class LLMError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class LLMResult:
    content: str
    reasoning: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str
    latency_ms: int
    call_id: int = 0


class PriorityLock:
    def __init__(self) -> None:
        self._locked = False
        self._waiters: list[tuple[int, int, asyncio.Future]] = []
        self._seq = itertools.count()

    async def acquire(self, priority: int) -> None:
        if not self._locked and not self._waiters:
            self._locked = True
            return
        fut = asyncio.get_running_loop().create_future()
        heapq.heappush(self._waiters, (priority, next(self._seq), fut))
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()  # 잠금을 넘겨받았지만 취소됨 → 다음에게 넘김
            else:
                self._waiters = [w for w in self._waiters if w[2] is not fut]
                heapq.heapify(self._waiters)
            raise

    def release(self) -> None:
        while self._waiters:
            _, _, fut = heapq.heappop(self._waiters)
            if not fut.done():
                fut.set_result(True)
                return
        self._locked = False

    @property
    def queue_len(self) -> int:
        return len(self._waiters)


FakeHandler = Callable[[str, list[dict], dict], str]

# 호출 기록 하나를 받아 저장하고, 저장한 id(없으면 None)를 돌려주는 함수. 동기·비동기 둘 다 된다.
# 기록 키: purpose, job_id, concept_id, attempt, model, request(dict), output, reasoning,
#          prompt_tokens, completion_tokens, finish_reason, latency_ms, error, created_at(유닉스 초)
LogHook = Callable[[dict], Union[int, None, Awaitable[Union[int, None]]]]


class LLM:
    def __init__(self, log_hook: LogHook | None = None):
        self.log_hook = log_hook
        self.lock = PriorityLock()
        self.fake_handler: FakeHandler | None = None
        self._client: httpx.AsyncClient | None = None

    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(settings.llm_timeout_s, connect=10))
        return self._client

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()

    async def health(self) -> dict:
        if settings.llm_provider == "fake":
            return {"ok": True, "provider": "fake"}
        try:
            r = await self.client().get(
                settings.llm_base_url.rstrip("/") + "/models",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"}, timeout=5,
            )
            return {"ok": r.status_code == 200, "provider": settings.llm_provider, "status": r.status_code}
        except Exception as e:
            return {"ok": False, "provider": settings.llm_provider, "error": str(e)[:200]}

    async def chat(
        self,
        messages: list[dict],
        *,
        purpose: str,
        max_tokens: int,
        temperature: float,
        reasoning: str = "low",
        priority: int = PRIORITY_GENERATE,
        job_id: str | None = None,
        concept_id: str | None = None,
        attempt: int | None = None,
        fake_meta: dict | None = None,
    ) -> LLMResult:
        await self.lock.acquire(priority)
        try:
            return await self._chat_locked(messages, purpose, max_tokens, temperature, reasoning,
                                           job_id, concept_id, attempt, fake_meta or {})
        finally:
            self.lock.release()

    async def _chat_locked(self, messages, purpose, max_tokens, temperature, reasoning,
                           job_id, concept_id, attempt, fake_meta) -> LLMResult:
        body: dict[str, Any] = {
            "model": settings.llm_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "reasoning_effort": reasoning,
        }
        if reasoning == "none":
            body["chat_template_kwargs"] = {"enable_thinking": False}
        t0 = time.monotonic()
        last_err: Exception | None = None
        result: LLMResult | None = None
        for i in range(max(1, settings.llm_retries)):
            try:
                if settings.llm_provider == "fake":
                    result = self._fake(purpose, messages, fake_meta)
                else:
                    result = await self._openai(body)
                break
            except LLMError as e:
                last_err = e
                if e.code != "E_LLM_UNAVAILABLE":
                    break
                await asyncio.sleep(min(30, 2 ** i * 2))
        latency = int((time.monotonic() - t0) * 1000)
        if result:
            result.latency_ms = latency
        call_id = await self._log(purpose, job_id, concept_id, attempt, body, result, latency,
                                  None if result else f"{getattr(last_err, 'code', 'E')}: {last_err}")
        if not result:
            assert last_err is not None
            raise last_err
        result.call_id = call_id
        return result

    async def _openai(self, body: dict) -> LLMResult:
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        try:
            r = await self.client().post(url, json=body, headers={"Authorization": f"Bearer {settings.llm_api_key}"})
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError, httpx.WriteError,
                httpx.PoolTimeout, httpx.ConnectTimeout) as e:
            raise LLMError("E_LLM_UNAVAILABLE", f"LLM 서버 연결 실패: {type(e).__name__}: {e}")
        if r.status_code >= 500 or r.status_code == 429:
            raise LLMError("E_LLM_UNAVAILABLE", f"LLM 서버 오류 {r.status_code}: {r.text[:300]}")
        if r.status_code >= 400:
            raise LLMError("E_LLM_BAD_REQUEST", f"LLM 요청 거부 {r.status_code}: {r.text[:300]}")
        try:
            data = r.json()
            ch = data["choices"][0]
            msg = ch.get("message") or {}
            usage = data.get("usage") or {}
            return LLMResult(
                content=msg.get("content") or "",
                reasoning=msg.get("reasoning_content") or msg.get("reasoning") or "",
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                finish_reason=str(ch.get("finish_reason") or ""),
                latency_ms=0,
            )
        except Exception as e:
            raise LLMError("E_LLM_BAD_RESPONSE", f"LLM 응답 형식 오류: {e}; {r.text[:300]}")

    def _fake(self, purpose: str, messages: list[dict], meta: dict) -> LLMResult:
        if not self.fake_handler:
            from .fake import fake_handler
            self.fake_handler = fake_handler
        out = self.fake_handler(purpose, messages, meta)
        ptoks = sum(len(m.get("content", "")) for m in messages) // 3
        return LLMResult(out, "", ptoks, len(out) // 3, "stop", 0)

    async def _log(self, purpose, job_id, concept_id, attempt, body, res: LLMResult | None, latency, error) -> int:
        if not self.log_hook:
            return 0
        rec = {
            "purpose": purpose, "job_id": job_id, "concept_id": concept_id, "attempt": attempt,
            "model": settings.llm_model, "request": body,
            "output": res.content if res else None, "reasoning": res.reasoning if res else None,
            "prompt_tokens": res.prompt_tokens if res else None,
            "completion_tokens": res.completion_tokens if res else None,
            "finish_reason": res.finish_reason if res else None,
            "latency_ms": latency, "error": error, "created_at": time.time(),
        }
        try:
            out = self.log_hook(rec)
            if asyncio.iscoroutine(out) or isinstance(out, asyncio.Future):
                out = await out
            return int(out or 0)
        except Exception:
            return 0
