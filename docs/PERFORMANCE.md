# JARVIS Performance Engineering

## Findings and priority

1. **Ollama connection churn (addressed).** Every request created and discarded an `httpx.AsyncClient`, preventing keep-alive reuse. A bounded shared pool now reuses connections; the existing single-model semaphore remains in place.
2. **Model residency on 8 GB machines (addressed).** The default Ollama keep-alive is now 30 seconds, while remaining configurable. The existing Qwen 2.5 3B model, 2048 token context, and single concurrent model remain the low-memory defaults.
3. **Monitoring work in the event loop (addressed).** The database aggregation now runs in a worker thread. Metric retention uses one cutoff lookup and one bulk delete instead of counting rows and materializing each expired ID.
4. **Initial frontend payload (addressed).** The eight page modules are lazy-loaded on first navigation; the Doomsday and Stark visual styles are retained.
5. **Task-level LLM attribution and durable trend history (follow-up).** LLM counters currently describe this backend process lifetime, while task and tool statistics come from persisted rows. Per-task inference attribution needs a schema and migration decision before it can be presented as a precise metric.
6. **Context summarization, response caching, and safe parallel tool groups (follow-up).** These change agent behavior and need task replay/evaluation coverage before enabling. Deterministic operations should continue to use the existing direct tool paths.

## Measurements

The monitor shows actual CPU, system RAM, backend RSS, LLM request latency, time to first content chunk, token counts from Ollama response metadata, task latency, task completion rate, retries, and tool success. A dash means there is no observation yet. LLM totals reset when the backend process restarts; task/tool stats use the existing persisted history window.

`backend/tests/test_performance.py` uses an in-process HTTP transport to guard streaming, pooling, and metadata accounting. It is a regression test, not an inference speed claim. For before/after benchmarking, keep hardware, model, task prompts, and warm/cold state fixed; collect at least 20 representative runs per variant and compare median and p95 latency, RSS, measured token counts, tool success, completion rate, and concurrency outcomes. Run the same test set against the baseline revision before comparing it with this revision. Do not publish comparative numbers when that baseline was not measured.

## Verification status for this workspace

- Python source compilation: passed.
- TypeScript project check (`npx tsc -b`): passed.
- Backend pytest suite: blocked during collection because the backend virtual environment has no `pytest`; system Python has pytest but is missing `PyJWT`.
- Vite production build: blocked because the sandbox denies Vite/esbuild child process creation (`spawn EPERM`).
- Live Ollama benchmark: not run; it requires the configured Ollama service and model to be available.
