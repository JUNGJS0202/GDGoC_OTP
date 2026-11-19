"""공급자(로컬 · GPT · Claude) 요청 변환과 응답 처리. 실제 API는 부르지 않는다 (가짜 전송 계층)."""
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from otp_ai import config  # noqa: E402
from otp_ai import llm as L  # noqa: E402

MSGS = [{"role": "system", "content": "너는 튜터다."}, {"role": "user", "content": "JSON으로 답해"}]


# ------------------------------------------------------------------ 요청 변환

def test_claude_request_shape():
    body = L.claude_request(MSGS, model="claude-opus-5-5", max_tokens=6000, reasoning="none", fallbacks=True)
    assert body["system"][0]["text"] == "너는 튜터다." and body["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert body["messages"] == [{"role": "user", "content": "JSON으로 답해"}]
    assert "temperature" not in body                          # Opus 5.5는 sampling 인자를 받지 않음
    assert body["thinking"]["type"] == "adaptive"             # 생각을 끌 수 없음 → effort로 조절
    assert body["output_config"] == {"effort": "low"}
    assert body["max_tokens"] >= 16000
    assert body["fallbacks"] == "default" and body["betas"] == ["server-side-fallback-2026-07-01"]
    haiku = L.claude_request(MSGS, model="claude-haiku-5-5", max_tokens=100, reasoning="high", fallbacks=True)
    assert "fallbacks" not in haiku and haiku["output_config"]["effort"] == "high"


def test_openai_body_per_provider():
    local = L.openai_body("local", MSGS, model="strata", max_tokens=100, temperature=0.6, reasoning="none", dropped=set())
    assert local["max_tokens"] == 100 and local["temperature"] == 0.6
    assert local["chat_template_kwargs"] == {"enable_thinking": False}
    gpt = L.openai_body("gpt", MSGS, model="gpt-x", max_tokens=100, temperature=0.6, reasoning="low", dropped=set())
    assert "temperature" not in gpt and "max_tokens" not in gpt and gpt["max_completion_tokens"] >= 16000
    assert "reasoning_effort" not in L.openai_body("gpt", MSGS, model="g", max_tokens=1, temperature=0, reasoning="low",
                                                   dropped={"reasoning_effort"})


def test_claude_result_mapping():
    msg = SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking="요약된 생각"), SimpleNamespace(type="text", text='{"a": 1}')],
        usage=SimpleNamespace(input_tokens=10, cache_read_input_tokens=90, cache_creation_input_tokens=0, output_tokens=5),
        stop_reason="max_tokens")
    r = L.claude_result(msg)
    assert (r.content, r.reasoning, r.prompt_tokens, r.completion_tokens, r.finish_reason) == \
        ('{"a": 1}', "요약된 생각", 100, 5, "length")
    msg.stop_reason = "refusal"
    assert L.claude_result(msg).content == "" and L.claude_result(msg).finish_reason == "refusal"


# ------------------------------------------------------------------ 가짜 전송 계층으로 왕복

@pytest.fixture()
def keys(monkeypatch):
    monkeypatch.setattr(config.settings, "gpt_api_key", "sk-test")
    monkeypatch.setattr(config.settings, "claude_api_key", "sk-ant-test")
    monkeypatch.setattr(config.settings, "llm_retries", 1)


def test_gpt_drops_rejected_param(keys):
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append(body)
        if "reasoning_effort" in body:
            return httpx.Response(400, json={"error": {"message": "Unsupported parameter: 'reasoning_effort'"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 3, "completion_tokens": 1}})

    llm = L.LLM()
    llm._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with L.use_provider("gpt"):
        r = asyncio.run(llm.chat(MSGS, purpose="t", max_tokens=100, temperature=0.6))
        r2 = asyncio.run(llm.chat(MSGS, purpose="t", max_tokens=100, temperature=0.6))
    assert r.content == "ok" and r2.content == "ok"
    assert len(seen) == 3 and "reasoning_effort" not in seen[2]   # 두 번째 호출은 처음부터 빼고 보냄
    assert seen[0]["model"] == config.settings.gpt_model


def _sse(events: list[tuple[str, dict]]) -> bytes:
    return "".join(f"event: {e}\ndata: {json.dumps(d)}\n\n" for e, d in events).encode()


def test_claude_stream_roundtrip(keys):
    """실제 anthropic SDK로 스트리밍 요청을 만들고, 가짜 SSE 응답을 LLMResult로 바꾸는지."""
    pytest.importorskip("anthropic", minversion="2.10")   # 선택 의존성 (pip install -e ".[api]")
    import httpx2
    from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient

    seen = {}

    def handler(req):
        seen["url"] = str(req.url)
        seen["body"] = json.loads(req.content)
        seen["beta"] = req.headers.get("anthropic-beta")
        msg = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": [],
               "stop_reason": None, "stop_sequence": None,
               "usage": {"input_tokens": 12, "output_tokens": 0, "cache_read_input_tokens": 0,
                         "cache_creation_input_tokens": 0}}
        events = [
            ("message_start", {"type": "message_start", "message": msg}),
            ("content_block_start", {"type": "content_block_start", "index": 0,
                                     "content_block": {"type": "thinking", "thinking": "", "signature": ""}}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0,
                                     "delta": {"type": "thinking_delta", "thinking": "생각 요약"}}),
            ("content_block_delta", {"type": "content_block_delta", "index": 0,
                                     "delta": {"type": "signature_delta", "signature": "sig"}}),
            ("content_block_stop", {"type": "content_block_stop", "index": 0}),
            ("content_block_start", {"type": "content_block_start", "index": 1,
                                     "content_block": {"type": "text", "text": ""}}),
            ("content_block_delta", {"type": "content_block_delta", "index": 1,
                                     "delta": {"type": "text_delta", "text": '{"ok": true}'}}),
            ("content_block_stop", {"type": "content_block_stop", "index": 1}),
            ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                               "usage": {"output_tokens": 7}}),
            ("message_stop", {"type": "message_stop"}),
        ]
        return httpx2.Response(200, content=_sse(events), headers={"content-type": "text/event-stream"})

    llm = L.LLM()
    llm._claude = AsyncAnthropic(api_key="sk-ant-test", max_retries=0,
                                 http_client=DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)))
    with L.use_provider("claude"):
        r = asyncio.run(llm.chat(MSGS, purpose="t", max_tokens=6000, temperature=0.6, reasoning="low"))
    assert r.content == '{"ok": true}' and r.reasoning == "생각 요약" and r.finish_reason == "stop"
    assert r.prompt_tokens == 12 and r.completion_tokens == 7
    assert seen["url"].endswith("/v1/messages") and seen["body"]["stream"] is True
    assert "temperature" not in seen["body"] and seen["body"]["output_config"] == {"effort": "low"}
    assert "server-side-fallback-2026-07-01" in (seen["beta"] or "") and seen["body"]["fallbacks"] == "default"


def test_claude_overload_is_retryable(keys):
    pytest.importorskip("anthropic", minversion="2.10")   # 선택 의존성 (pip install -e ".[api]")
    import httpx2
    from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient

    def handler(req):
        return httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}})

    llm = L.LLM()
    llm._claude = AsyncAnthropic(api_key="x", max_retries=0,
                                 http_client=DefaultAsyncHttpxClient(transport=httpx2.MockTransport(handler)))
    with L.use_provider("claude"), pytest.raises(L.LLMError) as ei:
        asyncio.run(llm.chat(MSGS, purpose="t", max_tokens=10, temperature=0))
    assert ei.value.code == "E_LLM_UNAVAILABLE"


# ------------------------------------------------------------------ 동시 호출 · 공급자 고정

def test_priority_lock_capacity():
    async def run():
        lock, order, running, peak = L.PriorityLock(2), [], [0], [0]

        async def work(name, prio):
            await lock.acquire(prio)
            running[0] += 1
            peak[0] = max(peak[0], running[0])
            await asyncio.sleep(0.01)
            order.append(name)
            running[0] -= 1
            lock.release()

        await asyncio.gather(work("g1", 1), work("g2", 1), work("g3", 1), work("ask", 0))
        return order, peak[0]

    order, peak = asyncio.run(run())
    assert peak == 2 and order.index("ask") < order.index("g3")   # 질문이 대기 중인 생성보다 먼저


def test_provider_context_and_listing(keys, monkeypatch):
    monkeypatch.setattr(config.settings, "llm_provider", "local")
    assert L.active_provider() == "local"
    with L.use_provider("claude"):
        assert L.active_provider() == "claude"
    with L.use_provider(None):
        assert L.active_provider() == "local"
    assert config.normalize_provider("openai") == "local"      # 예전 설정값 호환
    ids = {p["id"]: p["configured"] for p in L.LLM().providers()}
    assert ids == {"local": True, "gpt": True, "claude": True}


def test_run_job_provider_and_log_hook(monkeypatch):
    """run_job(provider=...)가 그 job의 모든 호출에 공급자를 고정하고, 결과와 호출 기록에 남긴다."""
    from otp_ai import run_job
    monkeypatch.setattr(config.settings, "llm_provider", "local")   # 기본값과 다른 공급자를 job에 지정
    recs = []
    llm = L.LLM(log_hook=lambda r: recs.append(r) or len(recs))
    code = (ROOT / "samples" / "valset" / "08_tiny.py").read_bytes()
    job = asyncio.run(run_job(llm, code, "08_tiny.py", scope="full", provider="fake"))
    assert job.status == "ready" and (job.provider, job.model) == ("fake", "fake")
    assert recs and all(r["model"] == "fake:fake" for r in recs)
    assert L.active_provider() == "local"                           # 블록 밖에서는 기본값으로 돌아옴
