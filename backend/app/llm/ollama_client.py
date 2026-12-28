"""Async Ollama client with single-model concurrency lock (8 GB RAM safe), structured JSON mode, and honest telemetry."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.errors import ExternalServiceError

logger = logging.getLogger("jarvis.llm.ollama")

T = TypeVar("T", bound=BaseModel)


class OllamaClient:
    def __init__(self) -> None:
        settings = get_settings()
        self._semaphore = asyncio.Semaphore(max(1, settings.jarvis_ollama_max_concurrent))
        self.last_latency_ms: float | None = None
        self.last_ttft_ms: float | None = None
        self.total_ttft_ms = 0.0
        self.ttft_count = 0
        self.last_error: str | None = None
        self.active_model_override: str | None = None
        # Reuse keep-alive connections to reduce socket churn and request latency.
        self._http: httpx.AsyncClient | None = None
        self._http_lock = asyncio.Lock()
        self.call_count = 0
        self.request_count = 0
        self.error_count = 0
        self.total_latency_ms = 0.0
        self.total_prompt_tokens = 0
        self.total_output_tokens = 0

    async def _client(self, timeout: float) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            async with self._http_lock:
                if self._http is None or self._http.is_closed:
                    self._http = httpx.AsyncClient(
                        timeout=timeout,
                        limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
                    )
        return self._http

    async def close(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
        self._http = None

    def metrics(self) -> dict[str, float | int | None]:
        return {
            "calls": self.call_count,
            "requests": self.request_count,
            "errors": self.error_count,
            "avg_latency_ms": round(self.total_latency_ms / self.call_count, 1) if self.call_count else None,
            "last_latency_ms": self.last_latency_ms,
            "avg_ttft_ms": round(self.total_ttft_ms / self.ttft_count, 1) if self.ttft_count else None,
            "last_ttft_ms": self.last_ttft_ms,
            "prompt_tokens": self.total_prompt_tokens,
            "output_tokens": self.total_output_tokens,
        }

    @property
    def base_url(self) -> str:
        return get_settings().jarvis_ollama_base_url.rstrip("/")

    @property
    def model(self) -> str:
        return self.active_model_override or get_settings().jarvis_ollama_model

    async def get_status(self, timeout: float = 3.0) -> dict[str, Any]:
        """Probe Ollama tags and currently loaded models (`ps`) without loading any model."""
        t0 = time.perf_counter()
        try:
            client = await self._client(timeout)
            tags_resp = await client.get(f"{self.base_url}/api/tags", timeout=timeout)
            tags_resp.raise_for_status()
            models = tags_resp.json().get("models", [])
            loaded: list[dict[str, Any]] = []
            try:
                ps_resp = await client.get(f"{self.base_url}/api/ps", timeout=timeout)
                if ps_resp.status_code == 200:
                    loaded = ps_resp.json().get("models", [])
            except Exception:
                loaded = []
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            model_names = [m.get("name", "") for m in models]
            configured_present = any(
                n == self.model or n.startswith(f"{self.model}:") for n in model_names
            )
            self.last_error = None
            return {
                "online": True,
                "base_url": self.base_url,
                "configured_model": self.model,
                "configured_model_installed": configured_present,
                "installed_models": [
                    {
                        "name": m.get("name"),
                        "size_bytes": m.get("size", 0),
                        "parameter_size": (m.get("details") or {}).get("parameter_size", ""),
                        "quantization": (m.get("details") or {}).get("quantization_level", ""),
                        "family": (m.get("details") or {}).get("family", ""),
                    }
                    for m in models
                ],
                "loaded_models": [
                    {
                        "name": lm.get("name"),
                        "size_vram": lm.get("size_vram", 0),
                        "size": lm.get("size", 0),
                        "expires_at": lm.get("expires_at"),
                    }
                    for lm in loaded
                ],
                "probe_latency_ms": latency_ms,
                "last_inference_latency_ms": self.last_latency_ms,
                "inference_metrics": self.metrics(),
                "max_concurrent_models": get_settings().jarvis_ollama_max_concurrent,
            }
        except Exception as exc:
            self.last_error = str(exc)
            return {
                "online": False,
                "base_url": self.base_url,
                "configured_model": self.model,
                "configured_model_installed": False,
                "installed_models": [],
                "loaded_models": [],
                "probe_latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "last_inference_latency_ms": self.last_latency_ms,
                "inference_metrics": self.metrics(),
                "error": str(exc),
                "max_concurrent_models": get_settings().jarvis_ollama_max_concurrent,
            }

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_schema: dict[str, Any] | None = None,
        temperature: float = 0.2,
        num_predict: int = 768,
    ) -> dict[str, Any]:
        """Execute a single serialized chat request against Ollama."""
        settings = get_settings()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "keep_alive": settings.jarvis_ollama_keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": settings.jarvis_ollama_num_ctx,
                "num_predict": num_predict,
            },
        }
        if json_schema is not None:
            payload["format"] = json_schema

        t0 = time.perf_counter()
        self.last_ttft_ms = None
        self.request_count += 1
        async with self._semaphore:
            try:
                client = await self._client(settings.jarvis_ollama_timeout_seconds)
                content_parts: list[str] = []
                data: dict[str, Any] = {}
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload,
                    timeout=settings.jarvis_ollama_timeout_seconds,
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        event = json.loads(line)
                        piece = ((event.get("message") or {}).get("content") or "")
                        if piece and self.last_ttft_ms is None:
                            self.last_ttft_ms = round((time.perf_counter() - t0) * 1000, 1)
                        content_parts.append(piece)
                        if event.get("done"):
                            data = event
                data["message"] = {"content": "".join(content_parts)}
            except httpx.ConnectError as exc:
                self.error_count += 1
                self.last_error = f"Cannot connect to Ollama at {self.base_url}"
                raise ExternalServiceError(self.last_error, code="ollama_offline") from exc
            except httpx.TimeoutException as exc:
                self.error_count += 1
                self.last_error = f"Ollama inference timed out after {settings.jarvis_ollama_timeout_seconds}s"
                raise ExternalServiceError(self.last_error, code="ollama_timeout") from exc
            except httpx.HTTPStatusError as exc:
                self.error_count += 1
                self.last_error = f"Ollama HTTP {exc.response.status_code}: {exc.response.text[:300]}"
                raise ExternalServiceError(self.last_error, code="ollama_http_error") from exc
            except Exception:
                self.error_count += 1
                raise

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.last_latency_ms = latency_ms
        self.call_count += 1
        self.total_latency_ms += latency_ms
        if self.last_ttft_ms is not None:
            self.total_ttft_ms += self.last_ttft_ms
            self.ttft_count += 1
        self.total_prompt_tokens += int(data.get("prompt_eval_count", 0) or 0)
        self.total_output_tokens += int(data.get("eval_count", 0) or 0)
        self.last_error = None
        content = ((data.get("message") or {}).get("content") or "").strip()
        logger.info(
            "Ollama chat completed",
            extra={"event": "ollama_chat", "latency_ms": latency_ms, "status": "ok"},
        )
        return {
            "content": content,
            "model": data.get("model", self.model),
            "latency_ms": latency_ms,
            "eval_count": data.get("eval_count", 0),
            "prompt_eval_count": data.get("prompt_eval_count", 0),
        }

    async def chat_structured(
        self,
        messages: list[dict[str, str]],
        response_model: type[T],
        *,
        temperature: float = 0.1,
        num_predict: int = 800,
    ) -> tuple[T, dict[str, Any]]:
        """Call Ollama with JSON schema constraint and validate strictly into a Pydantic model."""
        schema = response_model.model_json_schema()
        raw = await self.chat(
            messages,
            json_schema=schema,
            temperature=temperature,
            num_predict=num_predict,
        )
        parsed_json = _extract_json_object(raw["content"])
        validated = response_model.model_validate(parsed_json)
        return validated, raw

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Optional Ollama embedding endpoint (only used if JARVIS_EMBEDDING_PROVIDER=ollama)."""
        settings = get_settings()
        vectors: list[list[float]] = []
        async with self._semaphore:
            client = await self._client(settings.jarvis_ollama_timeout_seconds)
            for text in texts:
                resp = await client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": settings.jarvis_ollama_embed_model, "prompt": text},
                )
                resp.raise_for_status()
                vectors.append(resp.json()["embedding"])
        return vectors


def _extract_json_object(text: str) -> dict[str, Any]:
    """Safely extract a JSON object from LLM output."""
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match:
        obj = json.loads(match.group(0))
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"Model did not return a valid JSON object: {text[:240]}")


ollama_client = OllamaClient()
