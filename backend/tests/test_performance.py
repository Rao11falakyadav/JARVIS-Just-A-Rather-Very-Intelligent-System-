"""Fast performance regression checks that do not require a live Ollama server."""

from __future__ import annotations

import httpx
import pytest

from app.llm.ollama_client import OllamaClient


@pytest.mark.asyncio
async def test_ollama_reuses_http_pool_and_tracks_stream_metrics():
    client = OllamaClient()
    payload = (
        '{"message":{"content":"hello "},"done":false}\n'
        '{"message":{"content":"world"},"done":false}\n'
        '{"done":true,"model":"test-model","eval_count":2,"prompt_eval_count":3}\n'
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(200, text=payload)

    client._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        first_pool = await client._client(10)
        result = await client.chat([{"role": "user", "content": "hello"}], num_predict=8)
        assert await client._client(10) is first_pool
        assert result["content"] == "hello world"
        assert client.metrics()["calls"] == 1
        assert client.metrics()["prompt_tokens"] == 3
        assert client.metrics()["output_tokens"] == 2
        assert client.metrics()["last_ttft_ms"] is not None
    finally:
        await client.close()
