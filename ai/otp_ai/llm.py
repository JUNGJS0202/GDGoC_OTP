"""LLM 클라이언트: 로컬(OpenAI 호환) · GPT(OpenAI) · Claude(Anthropic) · 가짜 LLM, 우선순위 잠금, 전체 호출 로그.

- 공급자는 호출마다 고른다: `use_provider()`로 지정한 값(과제별) → 없으면 settings.llm_provider.
- 공급자마다 동시 호출 수가 다르다. 로컬은 GPU 하나라 1(직렬), API는 기본 4.
  자리가 없으면 기다리고, 사용자가 기다리는 호출(priority=0)이 생성(priority=1)보다 먼저 자리를 받는다.
- 모든 호출 기록(요청 원문, 출력 원문, 생각 원문, 토큰, 종료 사유, 지연)을 log_hook에 넘긴다.
  저장(DB 테이블, 파일 등)은 호출하는 쪽이 정한다. log_hook이 없으면 기록하지 않는다.
- 종료 사유는 공급자와 상관없이 stop | length | refusal 로 맞춘다 (generate·grade는 "length"만 본다).
"""
from __future__ import annotations

import asyncio
import contextvars
import heapq
import itertools
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Iterator, Union

import httpx

from .config import PROVIDER_LABEL, normalize_provider, settings

PRIORITY_INTERACTIVE = 0
PRIORITY_GENERATE = 1

_provider_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("otp_llm_provider", default=None)


def set_provider(provider: str | None) -> None:
    """지금 태스크의 공급자를 바꾼다 (바깥 use_provider 블록이 끝나면 원래대로). 긴 입력을 로컬로 돌릴 때 runner가 씀."""
    _provider_var.set(normalize_provider(provider) if provider else None)


@contextmanager
def use_provider(provider: str | None) -> Iterator[None]:
    """이 블록 안의 LLM 호출(같은 asyncio 태스크와 그 자식)은 provider를 쓴다. None이면 기본값."""
    token = _provider_var.set(normalize_provider(provider) if provider else None)
    try:
        yield
    finally:
        _provider_var.reset(token)


def active_provider() -> str:
    return _provider_var.get() or normalize_provider(settings.llm_provider)


def provider_model(provider: str) -> str:
    return {"local": settings.llm_model, "gpt": settings.gpt_model, "claude": settings.claude_model,
            "fake": "fake"}.get(provider, "?")


def provider_configured(provider: str) -> bool:
    """키·주소가 있는지만 본다 (연결 여부는 health)."""
    if provider == "gpt":
        return bool(settings.gpt_api_key)
    if provider == "claude":
        return bool(settings.claude_api_key)
    return provider in ("local", "fake")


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
    """동시에 `capacity`개까지 통과시키는 우선순위 세마포어. capacity=1이면 예전의 직렬 잠금과 같다."""

    def __init__(self, capacity: int = 1) -> None:
        self.capacity = max(1, capacity)
        self._active = 0
        self._waiters: list[tuple[int, int, asyncio.Future]] = []
        self._seq = itertools.count()

    async def acquire(self, priority: int) -> None:
        if self._active < self.capacity and not self._waiters:
            self._active += 1
            return
        fut = asyncio.get_running_loop().create_future()
        heapq.heappush(self._waiters, (priority, next(self._seq), fut))
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()  # 자리를 넘겨받았지만 취소됨 → 다음에게 넘김
            else:
                self._waiters = [w for w in self._waiters if w[2] is not fut]
                heapq.heapify(self._waiters)
            raise

    def release(self) -> None:
        while self._waiters:
            _, _, fut = heapq.heappop(self._waiters)
            if not fut.done():
                fut.set_result(True)  # 자리를 그대로 넘긴다 (_active 유지)
                return
        self._active = max(0, self._active - 1)

    @property
    def queue_len(self) -> int:
        return len(self._waiters)


FakeHandler = Callable[[str, list[dict], dict], str]

# effort: 우리 설정의 reasoning 값 → Claude output_config.effort. Opus 5.5는 생각을 끌 수 없어 none도 low로.
_CLAUDE_EFFORT = {"none": "low", "minimal": "low", "low": "low", "medium": "medium", "high": "high"}
# 서버 쪽 거절 대체(fallbacks)를 받는 모델. Haiku 5.5는 받지 않는다 (목록을 주면 400).
_CLAUDE_FALLBACK_MODELS = ("claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5")
_CLAUDE_STOP = {"end_turn": "stop", "stop_sequence": "stop", "max_tokens": "length",
                "model_context_window_exceeded": "length", "refusal": "refusal", "pause_turn": "length"}


# 4단계: 이미지가 든 메시지. 우리 형식(공급자 중립)은 content = [{"type": "text", "text": ...},
# {"type": "image", "media_type": "image/png", "data": <base64>}]. 공급자마다 아래에서 바꾼다.
def text_of(content: Any) -> str:
    """content(문자열 또는 조각 목록)의 글자 부분만."""
    if isinstance(content, str):
        return content
    return "".join(p.get("text", "") for p in content or [] if isinstance(p, dict) and p.get("type") == "text")


def _openai_content(content: Any) -> Any:
    if isinstance(content, str):
        return content
    out = []
    for p in content or []:
        if p.get("type") == "image":
            out.append({"type": "image_url", "image_url": {"url": f"data:{p.get('media_type', 'image/png')};base64,{p['data']}"}})
        else:
            out.append({"type": "text", "text": p.get("text", "")})
    return out


def _claude_content(content: Any) -> Any:
    if isinstance(content, str):
        return content
    out = []
    for p in content or []:
        if p.get("type") == "image":
            out.append({"type": "image", "source": {"type": "base64", "media_type": p.get("media_type", "image/png"),
                                                    "data": p["data"]}})
        else:
            out.append({"type": "text", "text": p.get("text", "")})
    return out


def loggable(messages: list[dict]) -> list[dict]:
    """호출 기록용: 이미지 데이터는 크기만 남긴다 (페이지 하나에 수백 KB)."""
    out = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            c = [{"type": "image", "media_type": p.get("media_type"), "bytes": len(p.get("data", "")) * 3 // 4}
                 if p.get("type") == "image" else p for p in c]
        out.append({**m, "content": c})
    return out


def split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    """OpenAI 형식 messages → (system 문자열, user/assistant 목록). Claude는 system을 따로 받는다."""
    system, rest = [], []
    for m in messages:
        if m.get("role") == "system":
            system.append(text_of(m.get("content")) or "")
        else:
            rest.append({"role": m["role"], "content": _claude_content(m.get("content")) or ""})
    if not rest:
        rest = [{"role": "user", "content": ""}]
    return "\n\n".join(s for s in system if s), rest


def claude_request(messages: list[dict], *, model: str, max_tokens: int, reasoning: str,
                   fallbacks: bool) -> dict:
    """Messages API 요청 본문 (temperature는 보내지 않는다: Opus 5.5는 400)."""
    system, msgs = split_system(messages)
    body: dict[str, Any] = {
        "model": model,
        # 생각 토큰도 max_tokens 안에서 쓰므로 로컬 기준 한도보다 넉넉히. 스트리밍이라 큰 값도 안전.
        "max_tokens": min(64000, max(16000, max_tokens * 2)),
        "messages": msgs,
        "thinking": {"type": "adaptive", "display": "summarized"},
        "output_config": {"effort": _CLAUDE_EFFORT.get(reasoning, "low")},
    }
    if system:
        # 같은 목적의 시스템 프롬프트는 매번 같다 → 앞부분 캐시 (짧으면 캐시되지 않을 뿐 해는 없음)
        body["system"] = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    if fallbacks and model.startswith(_CLAUDE_FALLBACK_MODELS):
        body["betas"] = ["server-side-fallback-2026-07-01"]
        body["fallbacks"] = "default"
    return body


def claude_result(msg: Any) -> LLMResult:
    """SDK Message → LLMResult. text 블록만 내용으로, thinking 요약은 reasoning으로."""
    text, thinking = [], []
    for b in msg.content or []:
        t = getattr(b, "type", "")
        if t == "text":
            text.append(b.text)
        elif t == "thinking":
            thinking.append(getattr(b, "thinking", "") or "")
    u = msg.usage
    ptoks = (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0) \
        + (getattr(u, "cache_creation_input_tokens", 0) or 0)
    finish = _CLAUDE_STOP.get(msg.stop_reason or "", msg.stop_reason or "")
    return LLMResult(content="".join(text) if finish != "refusal" else "", reasoning="\n".join(thinking),
                     prompt_tokens=ptoks, completion_tokens=u.output_tokens or 0, finish_reason=finish, latency_ms=0)


def openai_body(provider: str, messages: list[dict], *, model: str, max_tokens: int, temperature: float,
                reasoning: str, dropped: set[str]) -> dict:
    """Chat Completions 요청 본문. 로컬과 OpenAI가 받는 인자가 달라 공급자별로 만든다."""
    body: dict[str, Any] = {"model": model, "messages": [{**m, "content": _openai_content(m.get("content"))} for m in messages]}
    if provider == "gpt":
        # OpenAI 추론 모델: max_tokens 대신 max_completion_tokens(생각 포함), temperature는 기본값만 허용.
        body["max_completion_tokens"] = max(16000, max_tokens * 2)
        body["reasoning_effort"] = reasoning
    else:
        body.update(max_tokens=max_tokens, temperature=temperature, reasoning_effort=reasoning)
        if reasoning == "none":
            body["chat_template_kwargs"] = {"enable_thinking": False}
    for k in dropped:
        body.pop(k, None)
    return body


_DROPPABLE = ("reasoning_effort", "temperature", "max_completion_tokens", "chat_template_kwargs")


# 호출 기록 하나를 받아 저장하고, 저장한 id(없으면 None)를 돌려주는 함수. 동기·비동기 둘 다 된다.
# 기록 키: purpose, job_id, concept_id, attempt, model("공급자:모델"), request(dict), output, reasoning,
#          prompt_tokens, completion_tokens, finish_reason, latency_ms, error, created_at(유닉스 초)
LogHook = Callable[[dict], Union[int, None, Awaitable[Union[int, None]]]]


class LLM:
    def __init__(self, log_hook: LogHook | None = None):
        self.log_hook = log_hook
        self.fake_handler: FakeHandler | None = None
        self._client: httpx.AsyncClient | None = None
        self._claude: Any = None
        self._locks: dict[str, PriorityLock] = {}
        self._dropped: dict[str, set[str]] = {}       # 모델이 거부한 인자 (한 번 거부되면 다음부터 빼고 보냄)
        self._health_cache: dict[str, tuple[float, dict]] = {}

    # ------------------------------------------------------------ 공통
    @property
    def provider(self) -> str:
        return active_provider()

    def lock_for(self, provider: str) -> PriorityLock:
        if provider not in self._locks:
            cap = {"gpt": settings.gpt_concurrency, "claude": settings.claude_concurrency}.get(provider,
                                                                                               settings.llm_concurrency)
            self._locks[provider] = PriorityLock(cap)
        return self._locks[provider]

    @property
    def lock(self) -> PriorityLock:
        """기본 공급자의 잠금 (health의 대기 수 표시용)."""
        return self.lock_for(normalize_provider(settings.llm_provider))

    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(settings.llm_timeout_s, connect=10))
        return self._client

    def claude_client(self) -> Any:
        if self._claude is None:
            try:
                from anthropic import AsyncAnthropic
            except ImportError as e:
                raise LLMError("E_LLM_BAD_REQUEST", "anthropic 패키지가 없습니다: pip install anthropic") from e
            self._claude = AsyncAnthropic(api_key=settings.claude_api_key, timeout=settings.llm_timeout_s, max_retries=2)
        return self._claude

    async def aclose(self) -> None:
        if self._client:
            await self._client.aclose()
        if self._claude is not None:
            await self._claude.close()

    def providers(self) -> list[dict]:
        """화면의 공급자 선택용 목록 (키가 없는 공급자는 configured=false)."""
        out = []
        for p in ("local", "gpt", "claude"):
            out.append({"id": p, "label": PROVIDER_LABEL[p], "model": provider_model(p), "configured": provider_configured(p)})
        if normalize_provider(settings.llm_provider) == "fake":
            out.append({"id": "fake", "label": PROVIDER_LABEL["fake"], "model": "fake", "configured": True})
        return out

    # ------------------------------------------------------------ 상태
    async def health(self, provider: str | None = None) -> dict:
        p = normalize_provider(provider) if provider else self.provider
        base = {"provider": p, "label": PROVIDER_LABEL.get(p, p), "model": provider_model(p)}
        if p == "fake":
            return {"ok": True, **base}
        if not provider_configured(p):
            return {"ok": False, **base, "error": "API 키가 설정되지 않았습니다 (.env)"}
        hit = self._health_cache.get(p)
        if p != "local" and hit and time.monotonic() - hit[0] < 60:   # API는 1분 캐시 (화면이 15초마다 물어봄)
            return hit[1]
        try:
            if p == "claude":
                await self.claude_client().models.retrieve(settings.claude_model)
                res = {"ok": True, **base}
            else:
                url, key = (settings.gpt_base_url, settings.gpt_api_key) if p == "gpt" else (settings.llm_base_url,
                                                                                             settings.llm_api_key)
                r = await self.client().get(url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {key}"},
                                            timeout=5)
                res = {"ok": r.status_code == 200, **base, "status": r.status_code}
        except Exception as e:
            res = {"ok": False, **base, "error": f"{type(e).__name__}: {e}"[:200]}
        self._health_cache[p] = (time.monotonic(), res)
        return res

    # ------------------------------------------------------------ 호출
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
        provider = self.provider
        lock = self.lock_for(provider)
        await lock.acquire(priority)
        try:
            return await self._chat_locked(provider, messages, purpose, max_tokens, temperature, reasoning,
                                           job_id, concept_id, attempt, fake_meta or {})
        finally:
            lock.release()

    async def _chat_locked(self, provider, messages, purpose, max_tokens, temperature, reasoning,
                           job_id, concept_id, attempt, fake_meta) -> LLMResult:
        model = provider_model(provider)
        log_body: dict[str, Any] = {"provider": provider, "model": model, "messages": loggable(messages), "max_tokens": max_tokens,
                                    "temperature": temperature, "reasoning_effort": reasoning}
        t0 = time.monotonic()
        last_err: Exception | None = None
        result: LLMResult | None = None
        for i in range(max(1, settings.llm_retries)):
            try:
                if provider == "fake":
                    result = self._fake(purpose, messages, fake_meta)
                elif provider == "claude":
                    result = await self._call_claude(messages, model, max_tokens, reasoning)
                elif provider in ("local", "gpt"):
                    result = await self._call_openai(provider, messages, model, max_tokens, temperature, reasoning)
                else:
                    raise LLMError("E_LLM_BAD_REQUEST", f"알 수 없는 공급자: {provider}")
                break
            except LLMError as e:
                last_err = e
                if e.code != "E_LLM_UNAVAILABLE":
                    break
                await asyncio.sleep(min(30, 2 ** i * 2))
        latency = int((time.monotonic() - t0) * 1000)
        if result:
            result.latency_ms = latency
        call_id = await self._log(purpose, job_id, concept_id, attempt, f"{provider}:{model}", log_body, result, latency,
                                  None if result else f"{getattr(last_err, 'code', 'E')}: {last_err}")
        if not result:
            assert last_err is not None
            raise last_err
        result.call_id = call_id
        return result

    async def _call_openai(self, provider: str, messages: list[dict], model: str, max_tokens: int,
                           temperature: float, reasoning: str) -> LLMResult:
        url, key = (settings.gpt_base_url, settings.gpt_api_key) if provider == "gpt" else (settings.llm_base_url,
                                                                                            settings.llm_api_key)
        dropped = self._dropped.setdefault(f"{provider}:{model}", set())
        for _ in range(len(_DROPPABLE) + 1):
            body = openai_body(provider, messages, model=model, max_tokens=max_tokens, temperature=temperature,
                               reasoning=reasoning, dropped=dropped)
            try:
                r = await self.client().post(url.rstrip("/") + "/chat/completions", json=body,
                                             headers={"Authorization": f"Bearer {key}"})
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError, httpx.WriteError,
                    httpx.PoolTimeout, httpx.ConnectTimeout) as e:
                raise LLMError("E_LLM_UNAVAILABLE", f"LLM 서버 연결 실패: {type(e).__name__}: {e}")
            if r.status_code >= 500 or r.status_code == 429:
                raise LLMError("E_LLM_UNAVAILABLE", f"LLM 서버 오류 {r.status_code}: {r.text[:300]}")
            if r.status_code == 400:
                # 모델이 받지 않는 인자(예: 추론 모델의 temperature)는 빼고 다시 보낸다
                bad = next((k for k in _DROPPABLE if k in body and k in r.text), None)
                if bad:
                    dropped.add(bad)
                    continue
            if r.status_code >= 400:
                raise LLMError("E_LLM_BAD_REQUEST", f"LLM 요청 거부 {r.status_code}: {r.text[:300]}")
            try:
                data = r.json()
                ch = data["choices"][0]
                msg = ch.get("message") or {}
                usage = data.get("usage") or {}
                finish = str(ch.get("finish_reason") or "")
                return LLMResult(
                    content=msg.get("content") or "",
                    reasoning=msg.get("reasoning_content") or msg.get("reasoning") or "",
                    prompt_tokens=int(usage.get("prompt_tokens") or 0),
                    completion_tokens=int(usage.get("completion_tokens") or 0),
                    finish_reason="refusal" if msg.get("refusal") else finish,
                    latency_ms=0,
                )
            except Exception as e:
                raise LLMError("E_LLM_BAD_RESPONSE", f"LLM 응답 형식 오류: {e}; {r.text[:300]}")
        raise LLMError("E_LLM_BAD_REQUEST", f"LLM 요청 거부: 인자 조정 후에도 실패 ({sorted(dropped)})")

    async def _call_claude(self, messages: list[dict], model: str, max_tokens: int, reasoning: str) -> LLMResult:
        import anthropic

        body = claude_request(messages, model=model, max_tokens=max_tokens, reasoning=reasoning,
                              fallbacks=settings.claude_fallbacks)
        client = self.claude_client()
        try:
            stream = client.beta.messages.stream(**body) if "betas" in body else client.messages.stream(**body)
            async with stream as s:
                msg = await s.get_final_message()
        except (anthropic.RateLimitError, anthropic.InternalServerError, anthropic.APIConnectionError) as e:
            raise LLMError("E_LLM_UNAVAILABLE", f"Claude 일시 오류: {type(e).__name__}: {e}"[:400])
        except anthropic.APIStatusError as e:
            code = "E_LLM_UNAVAILABLE" if e.status_code >= 500 else "E_LLM_BAD_REQUEST"
            raise LLMError(code, f"Claude 요청 거부 {e.status_code}: {e.message}"[:400])
        return claude_result(msg)

    def _fake(self, purpose: str, messages: list[dict], meta: dict) -> LLMResult:
        if not self.fake_handler:
            from .fake import fake_handler
            self.fake_handler = fake_handler
        out = self.fake_handler(purpose, messages, meta)
        ptoks = sum(len(text_of(m.get("content", ""))) for m in messages) // 3
        return LLMResult(out, "", ptoks, len(out) // 3, "stop", 0)

    async def _log(self, purpose, job_id, concept_id, attempt, model, body, res: LLMResult | None, latency, error) -> int:
        if not self.log_hook:
            return 0
        rec = {
            "purpose": purpose, "job_id": job_id, "concept_id": concept_id, "attempt": attempt,
            "model": model, "request": body,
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
