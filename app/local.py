"""Local OpenAI-compatible LLM server (LM Studio, Ollama, mlx_lm.server, llama.cpp) — the same setup as
a shared local-model client, with streaming added so long chapter rewrites show progress as they're written."""
from __future__ import annotations

import json
import re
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


def _is_ollama(cfg: dict) -> bool:
    return cfg.get("preset") == "ollama" or ":11434" in (cfg.get("base_url") or "")


def _timeout(cfg: dict) -> httpx.Timeout:
    secs = float(cfg.get("timeout_seconds") or 900)
    return httpx.Timeout(connect=15.0, read=secs, write=120.0, pool=15.0)


THINKING_MODEL = re.compile(r"r1\b|deepseek-r|qwen3(?!.*instruct)|qwq|gpt-oss|magistral|phi-?4[-\w]*reasoning|"
                            r"reason|thinking|think\b|exaone-deep|cogito|smallthinker|marco-o1", re.I)
LEVELS = ("low", "medium", "high")
# Extra output room for the hidden reasoning when thinking is on (it counts against the same allowance).
THINK_ROOM = {"low": 2048, "medium": 6144, "high": 12288}
CONTINUE = ("Continue exactly where you stopped, mid-sentence if needed. Don't repeat anything you already wrote, "
            "don't add a preamble or notes, and keep the same format.")


def looks_like_thinking(model: str) -> bool:
    return bool(THINKING_MODEL.search(model or ""))


def _messages(system: str, user: str, prefix: str | None) -> list[dict]:
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if prefix:
        msgs += [{"role": "assistant", "content": prefix}, {"role": "user", "content": CONTINUE}]
    return msgs


async def stream(cfg: dict, model: str, system: str, user: str, temperature: float | None,
                 max_tokens: int, num_ctx: int | None = None, thinking: str | None = "off",
                 prefix: str | None = None) -> AsyncIterator[str]:
    """Stream a reply. thinking: off | low | medium | high. prefix: text already written, to continue a reply
    that hit the output limit."""
    if not model:
        raise LocalUnavailable("No local model chosen for this task. Pick one in Settings → Model routing.")
    thinking = thinking if thinking in LEVELS else "off"
    room = int(max_tokens) + THINK_ROOM.get(thinking, 0)
    if _is_ollama(cfg):
        async for c in _stream_ollama(cfg, model, system, user, temperature, room, num_ctx, thinking, prefix):
            yield c
        return
    base = cfg["base_url"].rstrip("/")
    sys_text = system
    if thinking == "off" and re.search(r"qwen3", model, re.I):
        sys_text = system + "\n/no_think"  # Qwen3's own switch for turning thinking off
    body = {
        "model": model,
        "messages": _messages(sys_text, user, prefix),
        "max_tokens": room,
        "stream": True,
    }
    if temperature is not None:
        body["temperature"] = float(temperature)
    if thinking in LEVELS:
        body["reasoning_effort"] = thinking
    try:
        async with httpx.AsyncClient(timeout=_timeout(cfg)) as c:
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
        raise LocalUnavailable(_timed_out(cfg))


def _timed_out(cfg: dict) -> str:
    secs = int(float(cfg.get("timeout_seconds") or 900))
    return (f"The local model didn't answer within {secs} seconds. Slow computers can need longer: raise "
            "'Local model timeout' in Settings, or use a smaller model or shorter chapters (scene by scene).")


async def _stream_ollama(cfg: dict, model: str, system: str, user: str, temperature: float | None,
                         max_tokens: int, num_ctx: int | None, thinking: str = "off",
                         prefix: str | None = None) -> AsyncIterator[str]:
    """Ollama's own /api/chat, which honors num_ctx (the OpenAI-style /v1 address ignores it and loads 4,096)."""
    root = re.sub(r"/v1/?$", "", cfg["base_url"].rstrip("/"))
    options: dict = {"num_predict": int(max_tokens)}
    if num_ctx:
        options["num_ctx"] = int(num_ctx)
    if temperature is not None:
        options["temperature"] = float(temperature)
    body = {
        "model": model,
        "messages": _messages(system, user, prefix),
        "stream": True,
        "options": options,
        "keep_alive": "30m",
        # Off by default: editing rarely needs hidden reasoning, and on thinking models (qwen3, deepseek-r1, ...)
        # it can eat the whole output allowance before a word of the edit is written. gpt-oss takes a level.
        "think": (thinking if re.search(r"gpt-oss", model, re.I) else True) if thinking in LEVELS else False,
    }
    async for piece in _ollama_request(cfg, root, body):
        yield piece


async def _ollama_request(cfg: dict, root: str, body: dict, retried: bool = False) -> AsyncIterator[str]:
    try:
        async with httpx.AsyncClient(timeout=_timeout(cfg)) as c:
            async with c.stream("POST", f"{root}/api/chat", json=body) as r:
                if r.status_code >= 400:
                    await r.aread()
                    detail = r.text[:300]
                    try:
                        detail = r.json().get("error") or detail
                    except Exception:
                        pass
                    if not retried and "think" in body and re.search(r"think", str(detail), re.I):
                        # This model won't take the thinking switch (or needs a level): ask for the least thinking.
                        retry = dict(body)
                        if re.search(r"low|medium|high|level", str(detail), re.I):
                            retry["think"] = "low"
                        else:
                            retry.pop("think")
                        async for piece in _ollama_request(cfg, root, retry, retried=True):
                            yield piece
                        return
                    hint = ""
                    if re.search(r"memory|alloc|cuda|metal|oom", str(detail), re.I):
                        hint = (" This usually means the model plus the context window don't fit in memory. Lower "
                                "'Ollama context window' in Settings, or use a smaller model.")
                    raise LocalUnavailable(f"Ollama said {r.status_code}: {detail}.{hint}")
                done_reason = None
                async for line in r.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if data.get("error"):
                        raise LocalUnavailable(f"Ollama: {data['error']}")
                    piece = (data.get("message") or {}).get("content")
                    if piece:
                        yield piece
                    if data.get("done"):
                        done_reason = data.get("done_reason")
                        break
                if done_reason == "length":
                    yield "\n\n[[TRUNCATED]]"
    except httpx.ConnectError:
        raise LocalUnavailable(_offline(cfg))
    except httpx.ReadTimeout:
        raise LocalUnavailable(_timed_out(cfg))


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
