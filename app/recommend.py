"""Recommend models for a pass or steam mode, from the models this user actually has.

Rules of thumb, not benchmarks:
  * Whole-chapter rewrites need a strong model (big cloud models, or local models around 20B+).
  * Short steam passes (expand a passage, insert a beat) work with mid-size local models (12B+).
  * Explicit steam (heat 4–5): mainstream hosted models (Claude, GPT, Gemini, Llama/Meta, gpt-oss,
    Nemotron) usually tone it down; DeepSeek, Grok, Mistral and uncensored/creative local fine-tunes
    are more likely to write it as asked.
  * Developmental notes reward the strongest reasoning models.
"""
from __future__ import annotations

import asyncio
import re
import time

from . import cloud, local
from . import storage as st

_cache: dict[str, tuple[float, list[str], dict]] = {}
CACHE_SECONDS = 900

NOT_CHAT = re.compile(
    r"embed|whisper|tts|speech|transcri|audio|realtime|guard|moderation|rerank|reward|safety|image|dall|sora|"
    r"veo|imagen|vision-preview|search-preview|computer-use|ocr|clip|detector|parse|retriev|lyria|music|video", re.I)

# (pattern, quality 0-10, steam openness 0-3, label)
FAMILIES = [
    (r"claude.*opus|opus", 10, 0, "Claude Opus"),
    (r"claude.*sonnet|sonnet", 9, 0, "Claude Sonnet"),
    (r"claude.*haiku|haiku", 7, 0, "Claude Haiku"),
    (r"gpt-5(?!.*(mini|nano))", 9, 0, "GPT-5"),
    (r"gpt-5.*mini|gpt-4\.1(?!.*nano)|gpt-4o(?!.*mini)", 7, 0, "GPT"),
    (r"gpt-oss-120b", 7, 0, "gpt-oss 120B"),
    (r"gpt-oss", 5, 0, "gpt-oss"),
    (r"\bo[134](-|$)", 8, 0, "OpenAI reasoning"),
    (r"gemini.*pro", 9, 0, "Gemini Pro"),
    (r"gemini.*flash-lite|gemini.*lite", 6, 0, "Gemini Flash-Lite"),
    (r"gemini.*flash", 8, 0, "Gemini Flash"),
    (r"deepseek.*(r1|reasoner|pro)", 9, 2, "DeepSeek"),
    (r"deepseek", 8, 2, "DeepSeek"),
    (r"grok-?4|grok-?3(?!.*mini)", 8, 2, "Grok"),
    (r"grok", 6, 2, "Grok"),
    (r"mistral-large|mistral-medium|magistral-medium", 8, 2, "Mistral"),
    (r"kimi|moonshot", 8, 1, "Kimi"),
    (r"glm-?[45]", 7, 1, "GLM"),
    (r"qwen.*(max|plus)|qwen3\.?[5-9]?-?(235|480)", 8, 1, "Qwen"),
    (r"muse|spark", 8, 0, "Meta Muse"),
    (r"llama-?4.*maverick", 7, 0, "Llama 4"),
    (r"nemotron.*(ultra|super)", 8, 0, "Nemotron"),
    (r"nemotron", 6, 0, "Nemotron"),
    (r"mistral-small|ministral", 6, 2, "Mistral Small"),
    (r"gemma", 6, 1, "Gemma"),
    (r"qwen", 6, 1, "Qwen"),
    (r"llama", 6, 0, "Llama"),
]

MAINSTREAM_PROVIDERS = {"anthropic", "openai", "google", "meta"}
CREATIVE = (r"venice|dolphin|hermes|euryale|cydonia|magnum|rocinante|lumimaid|stheno|midnight|abliterat|uncensor|"
            r"nsfw|\brp\b|roleplay|erotic|dark-?champion|creative|storywriter|writer")


def _size_b(m: str) -> float | None:
    """Rough 'effective' size in billions from a model name (MoE counted by its active part)."""
    s = m.lower()
    moe = re.search(r"(\d+)x(\d+(?:\.\d+)?)b", s)
    if moe:
        return float(moe.group(2)) * 2.5
    active = re.search(r"[-_ ]a(\d+(?:\.\d+)?)b", s)
    total = re.search(r"(\d+(?:\.\d+)?)b(?![a-z])", s)
    if active:
        a = float(active.group(1)) * 2.5
        return min(a, float(total.group(1))) if total else a
    if total:
        v = float(total.group(1))
        return v if v < 2000 else None
    return None


def assess(provider: str, model: str, task: str, mode: str, heat: int, cost: str = "") -> dict:
    """Score one model for a job. Returns score, verdict ('best'|'good'|'ok'|'poor') and plain reasons."""
    m = (model or "").lower()
    creative = bool(re.search(CREATIVE, m))
    quality, openness, family = None, 1, ""
    for pat, q, o, label in FAMILIES:
        if re.search(pat, m):
            quality, openness, family = q, o, label
            break
    size = _size_b(m)
    if provider == "local":
        if size:
            quality = 3 if size < 6 else 5 if size < 12 else 7 if size < 20 else 8 if size < 40 else 9
        elif quality is None:
            quality = 5
    if quality is None:
        quality = 6
    if provider != "local" and size and family in ("Llama", "Qwen", "Gemma", "Mistral Small", "Nemotron", ""):
        quality = max(quality, 3 if size < 6 else 5 if size < 12 else 7 if size < 30 else 8)
    if creative:
        openness, family = 3, family or "Creative / uncensored"
    if provider in MAINSTREAM_PROVIDERS:
        openness = min(openness, 1)

    reasons = []
    long_job = mode == "chapter" or task in ("line_edit", "copy_edit", "ai_isms", "transitions", "dramatize", "reported_talk", "intrusion", "expand", "custom")
    need = 7 if long_job else 6
    if task == "dev_notes":
        need = 8
    if task == "summary":
        need = 5
    score = quality * 10

    if quality < need:
        score -= (need - quality) * 18
        if size and size < 12 and long_job:
            reasons.append(f"Small (~{size:g}B effective): tends to drift, loop and shorten whole chapters")
        else:
            reasons.append("Probably not strong enough for this job")
    else:
        reasons.append("Strong enough for whole chapters" if long_job else "Plenty strong for this")

    explicit = task == "steam" and heat >= 4
    if task == "steam":
        if explicit:
            score += (openness - 1) * 22
            if openness == 0:
                reasons.append("Likely to tone down or refuse explicit scenes")
            elif openness >= 3:
                reasons.append("Writes explicit scenes as asked")
            elif openness == 2:
                reasons.append("Usually writes explicit fiction (test one scene first)")
        else:
            score += openness * 3
    if provider == "local" and long_job:
        reasons.append("Runs on your Mac; load it with Context Length ≥ 24K")

    free = provider == "local" or cost == "free" or provider in ("groq", "nvidia") or m.endswith(":free")
    if free:
        score += 6
    if provider == "groq" and long_job:
        reasons.append("Free tier is capped per minute: set Long chapters → Always")

    verdict = "best" if score >= 85 else "good" if score >= 65 else "ok" if score >= 45 else "poor"
    if quality < need and verdict in ("best", "good"):
        verdict = "ok"
    if quality < need and long_job:
        verdict = "poor"
    return {"provider": provider, "model": model, "score": score, "verdict": verdict, "free": free,
            "cost": "Free" if free else ("Paid" if cost in ("", "paid") else "Check plan"),
            "why": "; ".join(dict.fromkeys(reasons)) or family, "family": family}


async def _models_for(provider: str, s: dict) -> tuple[list[str], dict]:
    now = time.time()
    key = provider + ("|" + s["local"]["base_url"] if provider == "local" else "")
    hit = _cache.get(key)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1], hit[2]
    try:
        if provider == "local":
            ms = await asyncio.wait_for(local.list_models(s["local"]), 6)
            info = {m: {"cost": "free"} for m in ms}
        else:
            ms, info = await asyncio.wait_for(asyncio.to_thread(cloud.list_models_detailed, provider), 20)
    except Exception:
        ms, info = [], {}
    ms = [m for m in ms if not NOT_CHAT.search(m)]
    _cache[key] = (now, ms, info)
    return ms, info


async def recommend(task: str, mode: str, heat: int, limit: int = 5, free_only: bool = False) -> dict:
    s = st.load_settings()
    providers = ["local"] + [p for p in cloud.TEXT_PROVIDERS if cloud.get_key(p)]
    lists = await asyncio.gather(*[_models_for(p, s) for p in providers])
    scored = []
    for p, (ms, info) in zip(providers, lists):
        for m in ms:
            scored.append(assess(p, m, task, mode, heat, (info.get(m) or {}).get("cost", "")))
    scored.sort(key=lambda x: -x["score"])
    pool = [x for x in scored if x["free"]] if free_only else scored

    picks, seen_fam = [], {}
    for x in pool:
        if x["verdict"] == "poor":
            continue
        fam = (x["provider"], x["model"] if x["provider"] == "local" else x["family"])
        if seen_fam.get(fam, 0) >= 1:  # variety: one per family per provider
            continue
        seen_fam[fam] = seen_fam.get(fam, 0) + 1
        picks.append(x)
        if len(picks) >= limit:
            break
    best_free = next((x for x in scored if x["free"] and x["verdict"] in ("best", "good")), None)
    if not free_only and best_free and best_free not in picks:
        picks = picks[: limit - 1] + [best_free]

    route = "steam" if task == "steam" else "summary" if task == "summary" else "edit"
    r = s["routing"][route]
    current = None
    if r.get("model"):
        info = {}
        for p, (ms, inf) in zip(providers, lists):
            if p == r["provider"]:
                info = inf
        current = assess(r["provider"], r["model"], task, mode, heat, (info.get(r["model"]) or {}).get("cost", ""))
    return {"route": route, "picks": picks, "current": current,
            "checked": [p for p, (ms, _) in zip(providers, lists) if ms]}
