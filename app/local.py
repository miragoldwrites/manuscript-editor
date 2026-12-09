"""Local OpenAI-compatible LLM server (LM Studio, Ollama, mlx_lm.server, llama.cpp) — the same setup as
a shared local-model client, with streaming added so long chapter rewrites show progress as they're written."""
from __future__ import annotations

import json
from typing import AsyncIterator

import httpx

# Presets for common local servers
PRESETS = {
    "lmstudio": "http://127.0.0.1:1234/v1",
    "ollama": "http://127.0.0.1:11434/v1",
    "mlx_lm": "http://127.0.0.1:8080/v1",
    "llamacpp": "http://127.0.0.1:8081/v1",
}
PRESET_NAMES = {"lmstudio": "LM Studio", "ollama": "Ollama", "mlx_lm": "MLX (mlx_lm.server)", "llamacpp": "llama.cpp server"}


class LocalUnavailable(RuntimeError):
    pass


def _headers(cfg: dict) -> dict:
    return {"Authorization": f"Bearer {cfg.get('api_key') or 'local'}"}


def _offline(cfg: dict) -> str:
    url = cfg.get("base_url", "")
    if ":1234" in url:
        return f"Can't reach LM Studio at {url}. In LM Studio, open the Developer tab and start the server."
    if ":11434" in url:
        return f"Can't reach Ollama at {url}. Open the Ollama app (or run `ollama serve`)."
    return f"No LLM server reachable at {url}."


async def list_models(cfg: dict) -> list[str]:
    base = cfg["base_url"].rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.get(f"{base}/models", headers=_headers(cfg))
            r.raise_for_status()
            return sorted(m["id"] for m in r.json().get("data", []))
    except httpx.ConnectError:
        raise LocalUnavailable(_offline(cfg))
    except Exception as e:
        raise LocalUnavailable(f"{_offline(cfg)} ({e.__class__.__name__}: {e})")


async def stream(cfg: dict, model: str, system: str, user: str, temperature: float | None,
                 max_tokens: int, num_ctx: int | None = None) -> AsyncIterator[str]:
    if not model:
        raise LocalUnavailable("No local model chosen for this task. Pick one in Settings → Model routing.")
    base = cfg["base_url"].rstrip("/")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": int(max_tokens),
        "stream": True,
    }
    if temperature is not None:
        body["temperature"] = float(temperature)
    if num_ctx and ":11434" in base:
        body["options"] = {"num_ctx": int(num_ctx)}  # Ollama: make room for a whole chapter in and out
    timeout = httpx.Timeout(connect=15.0, read=float(cfg.get("timeout_seconds") or 900), write=60.0, pool=15.0)
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            async with c.stream("POST", f"{base}/chat/completions", json=body, headers=_headers(cfg)) as r:
                if r.status_code >= 400:
                    await r.aread()
                    raise LocalUnavailable(f"The local server said {r.status_code}: {r.text[:300]}")
                finish = None
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    if data.get("error"):
                        e = data["error"]
                        raise LocalUnavailable(e.get("message", str(e)) if isinstance(e, dict) else str(e))
                    for ch in data.get("choices") or []:
                        d = ch.get("delta") or {}
                        if d.get("content"):
                            yield d["content"]
                        finish = ch.get("finish_reason") or finish
                if finish == "length":
                    yield "\n\n[[TRUNCATED]]"
    except httpx.ConnectError:
        raise LocalUnavailable(_offline(cfg))
    except httpx.ReadTimeout:
        raise LocalUnavailable("The local model stopped responding (timed out). A smaller model or shorter chapter may help.")


async def context_length(cfg: dict, model: str, num_ctx: int | None) -> int | None:
    """How many tokens the loaded model can see at once: what LM Studio reports for the loaded model, or the
    num_ctx this app sends to Ollama. None when the server doesn't say."""
    base = cfg["base_url"].rstrip("/")
    if ":11434" in base:
        return int(num_ctx) if num_ctx else None
    root = base[:-3] if base.endswith("/v1") else base
    async with httpx.AsyncClient(timeout=5) as c:
        # Newer LM Studio: /api/v1/models → loaded_instances[].config.context_length
        try:
            r = await c.get(f"{root}/api/v1/models", headers=_headers(cfg))
            if r.status_code == 200:
                for m in r.json().get("models", r.json().get("data", [])) or []:
                    if model in (m.get("key"), m.get("id"), m.get("model_key")):
                        for inst in m.get("loaded_instances") or []:
                            v = (inst.get("config") or {}).get("context_length")
                            if v:
                                return int(v)
        except Exception:
            pass
        # LM Studio 0.3.6+: /api/v0/models → loaded_context_length
        try:
            r = await c.get(f"{root}/api/v0/models", headers=_headers(cfg))
            if r.status_code == 200:
                for m in r.json().get("data", []):
                    if m.get("id") == model and m.get("loaded_context_length"):
                        return int(m["loaded_context_length"])
        except Exception:
            pass
    return None
