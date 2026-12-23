"""Manuscript Editor — local manuscript editor server."""
from __future__ import annotations

import re
import asyncio
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import storage as st
from .diffing import apply_hunks, compute_hunks
from .exporter import to_docx, to_markdown, to_text
from . import intrusion as intr
from . import grammar as gram
from .prompts import DEFAULT_AI_ISMS, FLAG_PHRASES, HEAT_LEVELS, PASSES, build_part, build_pass, build_steam, build_summary, system_prompt
from . import cloud, local
from .recommend import NOT_CHAT, assess as rec_assess, recommend as rec_recommend
from . import quotes as quotes_mod
from .splitter import heading_candidates, normalize_paragraphs, read_upload, split_by_example, split_chapters, word_count

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="Manuscript Editor")


@app.exception_handler(KeyError)
async def _not_found(_, exc):
    return JSONResponse({"detail": f"Not found: {exc}"}, status_code=404)


# ---------------- meta & settings ----------------

@app.get("/api/meta")
def meta():
    st_ = cloud.key_status()
    return {
        "local_presets": {k: {"name": local.PRESET_NAMES[k], "url": v} for k, v in local.PRESETS.items()},
        "cloud": [{"id": k, "name": v["name"], "key_url": v["key_url"], **st_[k]} for k, v in cloud.TEXT_PROVIDERS.items()],
        "passes": {k: {"label": v["label"], "kind": v["kind"]} for k, v in PASSES.items()},
        "heat_levels": {k: {"name": v[0], "desc": v[1]} for k, v in HEAT_LEVELS.items()},
        "default_ai_isms": DEFAULT_AI_ISMS,
    }


@app.get("/api/settings")
def get_settings():
    s = st.load_settings()
    s["keys"] = cloud.key_status()
    return s


@app.put("/api/settings")
def put_settings(body: dict = Body(...)):
    s = st.load_settings()
    if "local" in body:
        loc = body["local"]
        if loc.get("preset") in local.PRESETS and not loc.get("base_url"):
            loc["base_url"] = local.PRESETS[loc["preset"]]
        s["local"].update({k: loc[k] for k in ("preset", "base_url", "api_key", "timeout_seconds") if k in loc})
    for task, r in (body.get("routing") or {}).items():
        if task in s["routing"]:
            for k in ("provider", "model", "temperature", "max_tokens", "thinking"):
                if k in r:
                    v = r[k]
                    if k == "thinking":
                        v = v if v in ("off", "low", "medium", "high") else "off"
                    elif k in ("temperature", "max_tokens"):
                        v = None if v in ("", None) else (float(v) if k == "temperature" else int(v))
                    s["routing"][task][k] = v
    if "cloud" in body:
        s["cloud"].update(body["cloud"])
    if "num_ctx" in body:
        s["num_ctx"] = int(body["num_ctx"])
    if body.get("chunk_mode") in ("auto", "always", "never"):
        s["chunk_mode"] = body["chunk_mode"]
    if body.get("quotes") in quotes_mod.STYLES:
        s["quotes"] = body["quotes"]
    if "ai_isms" in body:
        s["ai_isms"] = [w.strip() for w in body["ai_isms"] if w.strip()]
    st.save_settings(s)
    return get_settings()


@app.put("/api/keys/{provider}")
def save_key(provider: str, body: dict = Body(...)):
    if provider not in cloud.TEXT_PROVIDERS:
        raise HTTPException(404, "Unknown provider")
    key = str(body.get("key") or "").strip()
    if not key:
        raise HTTPException(400, "Paste the key first.")
    cloud.set_key(provider, key)
    return cloud.key_status()[provider]


@app.delete("/api/keys/{provider}")
def remove_key(provider: str):
    cloud.set_key(provider, None)
    return cloud.key_status().get(provider, {})


@app.get("/api/providers/{provider}/models")
async def provider_models(provider: str):
    if provider == "local":
        try:
            ms = [m for m in await local.list_models(st.load_settings()["local"]) if not NOT_CHAT.search(m)]
            return {"models": ms, "info": {m: {"cost": "free", "note": "Free: runs on this computer"} for m in ms}}
        except local.LocalUnavailable as e:
            raise HTTPException(400, str(e))
    if provider not in cloud.TEXT_PROVIDERS:
        raise HTTPException(404, "Unknown provider")
    try:
        ms, info = await asyncio.to_thread(cloud.list_models_detailed, provider)
        ms = [m for m in ms if not NOT_CHAT.search(m)]  # no music, image, speech or embedding models
        return {"models": ms, "info": info}
    except cloud.ProviderError as e:
        raise HTTPException(400, str(e))


@app.post("/api/providers/{provider}/test")
async def test_provider(provider: str, body: dict = Body(default={})):
    """Check a provider end to end: the key, the model list, and (if a model is given) one tiny chat call."""
    s = st.load_settings()
    model = (body.get("model") or "").strip()
    steps = []
    t0 = time.time()
    try:
        if provider == "local":
            ms = await local.list_models(s["local"])
        else:
            if provider not in cloud.TEXT_PROVIDERS:
                raise HTTPException(404, "Unknown provider")
            if not cloud.get_key(provider):
                return {"ok": False, "message": "No key saved yet. Paste it and click Save first."}
            ms, _ = await asyncio.to_thread(cloud.list_models_detailed, provider)
        ms = [m for m in ms if not NOT_CHAT.search(m)]
        steps.append((f"Server works: {len(ms)} models" if provider == "local" else f"Key works: {len(ms)} writing models listed"))
    except (cloud.ProviderError, local.LocalUnavailable) as e:
        return {"ok": False, "message": f"Listing models failed: {e}"}
    except HTTPException:
        raise
    except Exception as e:
        return {"ok": False, "message": f"Listing models failed: {type(e).__name__}: {e}"}
    if not model:
        return {"ok": True, "message": steps[0] + ". Choose a model for a task, then Test again to check it can write."}
    try:
        if provider == "local":
            out = ""
            async for c in local.stream(s["local"], model, "Reply with the single word OK.", "Test", None, 400, s.get("num_ctx")):
                out += c
        else:
            policy = {**s["cloud"], "max_retries": 1, "continue_cutoffs": 0, "timeout_seconds": 90}
            out = await asyncio.to_thread(cloud.complete, provider, model, "Reply with the single word OK.",
                                          [{"role": "user", "content": "Test"}], max_tokens=400, purpose="general", policy=policy)
        reply = clean_model_text(out)[:60]
        return {"ok": True, "message": f"{steps[0]}. {model} answered in {time.time() - t0:.1f}s: “{reply}”"}
    except (cloud.ProviderError, local.LocalUnavailable) as e:
        return {"ok": False, "message": f"{steps[0]}, but {model} failed: {e}"}
    except Exception as e:
        return {"ok": False, "message": f"{steps[0]}, but {model} failed: {type(e).__name__}: {e}"}




# ---------------- import ----------------

@app.post("/api/split")
async def split(file: UploadFile = File(...), mode: str = Form("auto"), target_words: int = Form(3000)):
    data = await file.read()
    if not re.search(r"\.(docx|txt|md|markdown|text)$", file.filename or "", re.I):
        raise HTTPException(400, "Upload a .docx, .txt or .md file.")
    try:
        paras, flags = read_upload(file.filename, data)
    except Exception as e:
        raise HTTPException(400, f"Couldn't read that file: {e}")
    if not paras:
        raise HTTPException(400, "That file has no text in it.")
    chapters = split_chapters(paras, flags, mode, target_words)
    by_length = any(c.pop("by_length", False) for c in chapters)
    for c in chapters:
        c["words"] = word_count(c["text"])
    name = re.sub(r"\.[^.]+$", "", file.filename or "Manuscript")
    warning = ""
    if by_length and mode != "length":
        warning = (f"No chapter headings were found, so the book was cut into sections of about {target_words:,} words. "
                   "These are NOT your chapters. Use Split… and Merge to match your real chapters, or put each "
                   "chapter heading on its own line (e.g. \"Chapter One\") and import again.")
    return {"name": name, "chapters": chapters, "warning": warning}


@app.post("/api/split/find-inside")
def split_find_inside(body: dict):
    """Lines inside one chapter that look like the start of another chapter."""
    return {"candidates": heading_candidates(body.get("text") or "")}


@app.post("/api/split/by-example")
def split_example(body: dict):
    """Re-split the whole draft at every line written like the example heading."""
    example = (body.get("example") or "").strip()
    paras: list[str] = []
    for c in body.get("chapters") or []:
        title = (c.get("title") or "").strip()
        # Put real heading titles back in front of their text; skip names the app made up.
        if title and not re.fullmatch(r"Front Matter|Section \d+|.* \(part \d+\)", title):
            paras.append(title)
        paras += [p for p in re.split(r"\n\s*\n", c.get("text") or "") if p.strip()]
    chapters, found = split_by_example(paras, example)
    if found < 2:
        raise HTTPException(400, f"Only {found} line{'s' if found != 1 else ''} in the book look{'s' if found == 1 else ''} like "
                                 f"“{example[:60]}”, so nothing was changed. Pick a heading that starts a chapter, "
                                 "like your Chapter Two line.")
    for c in chapters:
        c["words"] = word_count(c["text"])
    return {"chapters": chapters, "found": found}


# ---------------- projects ----------------

@app.get("/api/projects")
def projects():
    return st.list_projects()


@app.get("/api/prompts")
def get_prompts():
    return st.load_prompts()


@app.post("/api/prompts")
def save_prompt(body: dict = Body(...)):
    kind, name, text = body.get("kind"), (body.get("name") or "").strip(), (body.get("text") or "").strip()
    if kind not in ("edit", "steam"):
        raise HTTPException(400, "Unknown prompt type.")
    if not name or not text:
        raise HTTPException(400, "A saved prompt needs a name and some text.")
    return st.save_prompt(kind, name, text)


@app.delete("/api/prompts/{kind}/{pid}")
def delete_prompt(kind: str, pid: str):
    if kind not in ("edit", "steam"):
        raise HTTPException(400, "Unknown prompt type.")
    return st.delete_prompt(kind, pid)


@app.get("/api/recommend")
async def recommend_models(task: str = "line_edit", mode: str = "", heat: int = 4, free_only: int = 0):
    if task != "steam" and task != "summary" and task not in PASSES:
        raise HTTPException(400, "Unknown task")
    return await rec_recommend(task, mode, heat, free_only=bool(free_only))


def _app_version() -> str:
    """Date of the newest update this copy has (from git), shown on the home screen."""
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%cd", "--date=format:%b %-d, %-I:%M %p"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


APP_VERSION = _app_version()


@app.get("/api/data-location")
def data_location():
    return {"path": str(st.DATA), "recovered": len(st.RECOVERED), "version": APP_VERSION}


@app.post("/api/projects")
def create_project(body: dict = Body(...)):
    chapters = body.get("chapters") or []
    if body.get("empty"):
        chapters = [{"title": "Chapter 1", "pov": "", "text": ""}]
    if not chapters:
        raise HTTPException(400, "No chapters.")
    return st.create_project(body.get("name", "Untitled"), chapters, body.get("bible"))


@app.post("/api/projects/{pid}/insert")
def insert_chapters(pid: str, body: dict = Body(...)):
    """Insert one or more chapters before or after a chapter (or at the start / end of the book)."""
    p = st.load_project(pid)
    chapters = body.get("chapters") or []
    if not chapters:
        raise HTTPException(400, "Nothing to add.")
    pos = body.get("position", "end")  # "start" | "end" | "after" | "before"
    ref = body.get("ref")
    if pos == "start":
        at = -1
    elif pos in ("after", "before") and ref:
        i, _ = st.find_chapter(p, ref)
        at = i if pos == "after" else i - 1
    else:
        at = len(p["chapters"]) - 1
    new_ids = []
    for ch in chapters:
        text = normalize_paragraphs(ch.get("text") or "") if (ch.get("text") or "").strip() else ""
        c = st.add_chapter_after(p, at, (ch.get("title") or "New chapter").strip(), (ch.get("pov") or "").strip(), text)
        new_ids.append(c["id"])
        at += 1
    st.save_project(p)
    return {"project": p, "new_ids": new_ids}


def _title_key(t: str) -> str:
    """Match chapters across manuscripts by title, or by chapter number when the titles changed."""
    t = (t or "").lower()
    m = re.match(r"\s*(?:chapter|ch\.)\s+(\d+(?![.\d])|[ivxlcdm]+\b|[a-z]+(?:[\s-][a-z]+)?\b)", t)
    if m:
        return "ch:" + m.group(1).replace(" ", "-")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


@app.post("/api/projects/{pid}/reimport")
def reimport(pid: str, body: dict = Body(...)):
    """Bring a revised manuscript into an existing project. Matched chapters get the new text (as suggestions to
    review, or applied with the old text saved to History); chapters only in the file are added in place;
    chapters only in the project are left alone."""
    p = st.load_project(pid)
    incoming = body.get("chapters") or []
    mode = body.get("mode", "review")
    if not incoming:
        raise HTTPException(400, "That file has no chapters.")
    by_key = {}
    for c in p["chapters"]:
        by_key.setdefault(_title_key(c["title"]), c)
    report = {"updated": [], "unchanged": [], "added": [], "untouched": []}
    used = set()
    last_idx = -1
    for inc in incoming:
        key = _title_key(inc.get("title", ""))
        match = by_key.get(key)
        if match and match["id"] not in used:
            used.add(match["id"])
            last_idx, _ = st.find_chapter(p, match["id"])
            new_text = normalize_paragraphs(inc.get("text") or "")
            old_text = st.read_text(pid, match["id"])
            if new_text.strip() == old_text.strip():
                report["unchanged"].append(match["title"])
                continue
            if mode == "apply":
                st.write_text(p, match["id"], new_text, "Before re-import")
                st.set_proposal(p, match["id"], None)
            else:
                st.set_proposal(p, match["id"], {"label": "Re-imported manuscript", "model": "", "created": st.now(),
                                                 "base": old_text, "proposed": new_text})
            report["updated"].append(match["title"])
        else:
            c = st.add_chapter_after(p, last_idx, inc.get("title") or "New chapter", inc.get("pov", ""),
                                     normalize_paragraphs(inc.get("text") or ""))
            last_idx += 1
            used.add(c["id"])
            report["added"].append(c["title"])
    report["untouched"] = [c["title"] for c in p["chapters"] if c["id"] not in used]
    st.save_project(p)
    return {"project": p, "report": report}


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    return st.load_project(pid)


@app.put("/api/projects/{pid}")
def update_project(pid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    if "name" in body:
        p["name"] = body["name"] or p["name"]
    if "bible" in body:
        p["bible"].update(body["bible"])
        p["bible"]["heat_ceiling"] = max(1, min(5, int(p["bible"].get("heat_ceiling") or 4)))
    st.save_project(p)
    return p


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    st.load_project(pid)
    st.delete_project(pid)
    return {"ok": True}


@app.put("/api/projects/{pid}/order")
def reorder(pid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    by_id = {c["id"]: c for c in p["chapters"]}
    ids = body.get("ids", [])
    if sorted(ids) != sorted(by_id):
        raise HTTPException(400, "Order must include every chapter once.")
    p["chapters"] = [by_id[i] for i in ids]
    st.save_project(p)
    return p


# ---------------- chapters ----------------

@app.get("/api/projects/{pid}/chapters/{cid}")
def get_chapter(pid: str, cid: str):
    p = st.load_project(pid)
    i, ch = st.find_chapter(p, cid)
    text = st.read_text(pid, cid)
    prop = st.get_proposal(pid, cid)
    if prop:
        hunks, stats = compute_hunks(prop["base"], prop["proposed"])
        prop = {**prop, "hunks": hunks, "stats": stats, "stale": prop["base"] != text,
                "flags": _added_flags(prop["base"], prop["proposed"]),
                "new_names": _new_names(prop["base"], prop["proposed"], p.get("bible", {}))}
    return {"chapter": ch, "index": i, "text": text, "proposal": prop,
            "notes": st.get_notes(pid, cid), "versions": st.list_versions(pid, cid)}


def _flag_list() -> list[str]:
    own = [w for w in st.load_settings().get("ai_isms", []) if w.strip() and "(" not in w and " X" not in w]
    seen, out = set(), []
    for w in own + FLAG_PHRASES:
        k = w.lower().strip()
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out


_NAME_STOP = {"I", "The", "A", "An", "And", "But", "Or", "So", "Then", "When", "If", "He", "She", "It", "We", "They",
              "You", "My", "His", "Her", "Our", "Their", "This", "That", "There", "What", "God", "Lord", "Mom", "Dad",
              "Mama", "Papa", "Captain", "Sergeant", "Elder", "Sheriff", "Doc", "Ma'am", "Sir", "Mister", "Missus"}


def _new_names(base: str, proposed: str, bible: dict) -> list[str]:
    """Capitalized words used mid-sentence in the new text that appear nowhere in the old text or the bible:
    the usual sign a model wandered out of the scene (a new character, place or brand)."""
    known = base + " " + " ".join(str(v) for v in (bible or {}).values())
    found = {}
    for m in re.finditer(r"(?<=[a-z,;] )([A-Z][a-zA-Z'’-]{2,})", proposed):
        w = m.group(1).rstrip("'’")
        if w in _NAME_STOP or re.search(r"\b" + re.escape(w) + r"\b", known):
            continue
        found[w] = found.get(w, 0) + 1
    return sorted(found, key=lambda w: -found[w])[:20]


def _added_flags(base: str, proposed: str) -> list[dict]:
    """Stock phrases the model added (more of them in the new text than in the old)."""
    b, n = base.lower(), proposed.lower()
    out = []
    for ph in _flag_list():
        pat = r"\b" + re.escape(ph) + r"\b" if ph[:1].isalnum() else re.escape(ph)
        added = len(re.findall(pat, n)) - len(re.findall(pat, b))
        if added > 0:
            out.append({"phrase": ph, "count": added})
    # drop a phrase already covered by a longer flagged one ("shivers down" inside "shivers down her spine")
    out.sort(key=lambda f: -len(f["phrase"]))
    kept = []
    for f in out:
        if not any(f["phrase"] in k["phrase"] for k in kept):
            kept.append(f)
    return sorted(kept, key=lambda f: -f["count"])


@app.put("/api/projects/{pid}/chapters/{cid}")
def update_chapter(pid: str, cid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    _, ch = st.find_chapter(p, cid)
    for k in ("title", "pov", "summary"):
        if k in body:
            ch[k] = body[k]
    if "text" in body:
        st.write_text(p, cid, body["text"], body.get("version_label", "Before manual edit"))
    st.save_project(p)
    return get_chapter(pid, cid)


def _snap_to_paragraph(text: str, offset: int) -> int:
    offset = max(0, min(len(text), offset))
    before = text.rfind("\n\n", 0, offset)
    after = text.find("\n\n", offset)
    candidates = [c for c in (before, after) if c != -1]
    if not candidates:
        return -1
    return min(candidates, key=lambda c: abs(c - offset))


@app.post("/api/projects/{pid}/chapters/{cid}/split")
def split_chapter(pid: str, cid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    i, ch = st.find_chapter(p, cid)
    text = st.read_text(pid, cid)
    at = _snap_to_paragraph(text, int(body.get("offset", 0)))
    if at <= 0 or at >= len(text.rstrip()):
        raise HTTPException(400, "Put the cursor between two paragraphs to split there.")
    first, second = text[:at].strip(), text[at:].strip()
    st.write_text(p, cid, first, "Before split")
    st.set_proposal(p, cid, None)
    new = st.add_chapter_after(p, i, body.get("title") or f"{ch['title']} (part 2)", ch.get("pov", ""), second)
    st.save_project(p)
    return {"project": p, "new_id": new["id"]}


@app.post("/api/projects/{pid}/chapters/{cid}/merge-next")
def merge_next(pid: str, cid: str):
    p = st.load_project(pid)
    i, ch = st.find_chapter(p, cid)
    if i + 1 >= len(p["chapters"]):
        raise HTTPException(400, "This is the last chapter.")
    nxt = p["chapters"][i + 1]
    merged = st.read_text(pid, cid).rstrip() + "\n\n" + st.read_text(pid, nxt["id"]).strip()
    st.write_text(p, cid, merged, f"Before merging with {nxt['title']}")
    st.set_proposal(p, cid, None)
    st.remove_chapter(p, nxt["id"])
    st.save_project(p)
    return p


@app.post("/api/projects/{pid}/chapters/{cid}/add-after")
def add_after(pid: str, cid: str, body: dict = Body(default={})):
    p = st.load_project(pid)
    i, _ = st.find_chapter(p, cid)
    new = st.add_chapter_after(p, i, body.get("title") or "New chapter", "", "")
    st.save_project(p)
    return {"project": p, "new_id": new["id"]}


@app.delete("/api/projects/{pid}/chapters/{cid}")
def delete_chapter(pid: str, cid: str):
    p = st.load_project(pid)
    if len(p["chapters"]) <= 1:
        raise HTTPException(400, "A project needs at least one chapter.")
    st.remove_chapter(p, cid)
    st.save_project(p)
    return p


# ---------------- proposals, notes, versions ----------------

@app.post("/api/projects/{pid}/chapters/{cid}/proposal")
def make_proposal(pid: str, cid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    st.find_chapter(p, cid)
    base = st.read_text(pid, cid)
    proposed = (body.get("proposed") or "").strip()
    if not proposed:
        raise HTTPException(400, "The model returned nothing to review.")
    if not body.get("raw"):
        proposed = quotes_mod.apply(proposed, st.load_settings().get("quotes"))
    st.set_proposal(p, cid, {"label": body.get("label", "AI pass"), "model": body.get("model", ""),
                             "created": st.now(), "base": base, "proposed": proposed})
    st.save_project(p)
    return get_chapter(pid, cid)


@app.post("/api/projects/{pid}/chapters/{cid}/quotes")
def convert_quotes(pid: str, cid: str, body: dict = Body(...)):
    """Suggest this chapter with every quote made curly (or straight), for review like any other edit."""
    style = body.get("style")
    if style not in ("curly", "straight"):
        raise HTTPException(400, "Choose curly or straight.")
    p = st.load_project(pid)
    st.find_chapter(p, cid)
    base = st.read_text(pid, cid)
    new = quotes_mod.apply(base, style)
    if new == base:
        raise HTTPException(400, f"All quotes in this chapter are already {style}.")
    return make_proposal(pid, cid, {"proposed": new, "label": f"{style.title()} quotes", "model": "", "raw": True})


@app.post("/api/projects/{pid}/quotes")
def convert_quotes_book(pid: str, body: dict = Body(...)):
    """Convert quotes in every chapter that has no suggestions waiting. Each becomes a suggestion to review."""
    style = body.get("style")
    if style not in ("curly", "straight"):
        raise HTTPException(400, "Choose curly or straight.")
    p = st.load_project(pid)
    made, skipped = 0, 0
    for c in p["chapters"]:
        if st.get_proposal(pid, c["id"]):
            skipped += 1
            continue
        base = st.read_text(pid, c["id"])
        new = quotes_mod.apply(base, style)
        if new != base:
            make_proposal(pid, c["id"], {"proposed": new, "label": f"{style.title()} quotes", "model": "", "raw": True})
            made += 1
    return {"changed": made, "skipped": skipped}


@app.post("/api/projects/{pid}/chapters/{cid}/proposal/apply")
def apply_proposal(pid: str, cid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    prop = st.get_proposal(pid, cid)
    if not prop:
        raise HTTPException(400, "No pending changes.")
    current = st.read_text(pid, cid)
    if prop["base"] != current:
        raise HTTPException(409, "The chapter changed after these suggestions were made. Discard them and run the pass again.")
    accepted = body.get("accepted")
    if accepted == "all":
        new_text = prop["proposed"]
    else:
        new_text = apply_hunks(prop["base"], prop["proposed"], set(int(x) for x in accepted or []))
    st.write_text(p, cid, new_text, f"Before {prop['label']}")
    st.set_proposal(p, cid, None)
    st.save_project(p)
    return get_chapter(pid, cid)


@app.delete("/api/projects/{pid}/chapters/{cid}/proposal")
def discard_proposal(pid: str, cid: str):
    p = st.load_project(pid)
    st.set_proposal(p, cid, None)
    st.save_project(p)
    return get_chapter(pid, cid)


@app.post("/api/projects/{pid}/chapters/{cid}/notes")
def add_note(pid: str, cid: str, body: dict = Body(...)):
    p = st.load_project(pid)
    notes = st.get_notes(pid, cid)
    notes.insert(0, {"id": st.new_id(), "label": body.get("label", "Notes"), "model": body.get("model", ""),
                     "created": st.now(), "text": body.get("text", "")})
    st.set_notes(p, cid, notes)
    st.save_project(p)
    return get_chapter(pid, cid)


@app.delete("/api/projects/{pid}/chapters/{cid}/notes/{nid}")
def delete_note(pid: str, cid: str, nid: str):
    p = st.load_project(pid)
    st.set_notes(p, cid, [n for n in st.get_notes(pid, cid) if n["id"] != nid])
    st.save_project(p)
    return get_chapter(pid, cid)


@app.get("/api/projects/{pid}/chapters/{cid}/versions/{vid}")
def get_version(pid: str, cid: str, vid: str):
    return {"text": st.read_version(pid, cid, vid)}


@app.post("/api/projects/{pid}/chapters/{cid}/versions/{vid}/restore")
def restore_version(pid: str, cid: str, vid: str):
    p = st.load_project(pid)
    st.write_text(p, cid, st.read_version(pid, cid, vid), "Before restoring an earlier version")
    st.set_proposal(p, cid, None)
    st.save_project(p)
    return get_chapter(pid, cid)


# ---------------- generation ----------------

@app.post("/api/generate")
async def generate(body: dict = Body(...)):
    pid, cid = body["project_id"], body["chapter_id"]
    task = body.get("task")
    p = st.load_project(pid)
    i, ch = st.find_chapter(p, cid)
    text = st.read_text(pid, cid)
    prev_summary = p["chapters"][i - 1].get("summary", "") if i > 0 else ""
    s = st.load_settings()
    ai_isms = s.get("ai_isms", [])

    if task == "summary":
        route = "summary"
        system, user = build_summary(p["bible"], ai_isms, ch, text)
    elif task == "steam":
        route = "steam"
        o = body.get("steam") or {}
        mode = o.get("mode", "expand")
        a, b = int(o.get("sel_start", 0)), int(o.get("sel_end", 0))
        a, b = max(0, min(a, len(text))), max(0, min(b, len(text)))
        if mode == "expand" and b <= a:
            raise HTTPException(400, "Select the passage you want expanded first.")
        system, user = build_steam(
            mode, p["bible"], ai_isms, ch, text, prev_summary,
            o.get("heat", 4), o.get("direction", ""),
            selection=text[a:b], before=text[:a], after=text[b:], target_words=int(o.get("target_words") or 0),
        )
    elif task in PASSES:
        route = "edit"
        next_head = ""
        if task == "expand" and i + 1 < len(p["chapters"]):
            try:
                next_head = " ".join(st.read_text(pid, p["chapters"][i + 1]["id"]).split()[:250])
            except Exception:
                next_head = ""
        system, user = build_pass(task, p["bible"], ai_isms, ch, text, prev_summary, body.get("instruction", ""), next_head)
    else:
        raise HTTPException(400, f"Unknown task {task}")

    r = {**s["routing"][route], **(body.get("route_override") or {})}
    prov, model = r.get("provider") or "local", r.get("model") or ""
    steam_opts = body.get("steam") or {}
    instruction = body.get("instruction", "")
    long_job = (task in PASSES and PASSES[task]["kind"] == "rewrite") or (task == "steam" and steam_opts.get("mode") == "chapter")
    grows = task == "steam" or bool(task in PASSES and PASSES[task].get("grow"))  # passes that lengthen the chapter
    purpose = "long" if (long_job or task == "steam") else "general"
    temperature = r.get("temperature")
    thinking = (r.get("thinking") or "off") if prov == "local" else "off"
    temperature = None if temperature in ("", None) else float(temperature)
    max_tokens = r.get("max_tokens")
    if long_job:  # a rewrite must have room for the whole chapter
        max_tokens = max(int(max_tokens or 0), int(word_count(text) * (2.8 if grows else 2.2)) + 1500)
    max_tokens = int(max_tokens or (16000 if purpose == "long" else 4096))

    if prov != "local":
        if prov not in cloud.TEXT_PROVIDERS:
            raise HTTPException(400, "Pick a provider for this task in Settings → Model routing.")
        if not cloud.get_key(prov):
            raise HTTPException(400, f"No API key saved for {cloud.TEXT_PROVIDERS[prov]['name']}. Add it in Settings.")
        if not model:
            raise HTTPException(400, f"Choose a {cloud.TEXT_PROVIDERS[prov]['name']} model in Settings → Model routing.")
    label = f"Local · {model}" if prov == "local" else f"{cloud.TEXT_PROVIDERS[prov]['name']} · {model}"
    chunk_mode = s.get("chunk_mode", "auto")

    def ev(kind, value=""):
        return json.dumps({"t": kind, "v": value}) + "\n"

    async def call(sys_: str, usr_: str, mtok: int):
        """One model call. Yields ("chunk", text) and ("log", message)."""
        if prov == "local":
            # Run the stream in the background and send a "ping" every 10s of silence. A slow local model can
            # think for minutes before its first word; some browsers and the desktop app's web view drop a
            # connection that stays silent for 60s.
            lq: asyncio.Queue = asyncio.Queue()

            async def pump():
                # When a reply hits the output limit, ask the model to continue where it stopped and stitch
                # the pieces together, so edits aren't cut off. Up to 8 continuations.
                try:
                    written, think_now = "", thinking
                    for rnd in range(9):
                        piece = ""
                        async for c in local.stream(s["local"], model, sys_, usr_, temperature, mtok, s.get("num_ctx"),
                                                    think_now, written or None):
                            if "[[TRUNCATED]]" in c:
                                piece += c
                                continue
                            piece += c
                            await lq.put(("chunk", c))
                        cut = "[[TRUNCATED]]" in piece
                        piece = piece.replace("\n\n[[TRUNCATED]]", "").replace("[[TRUNCATED]]", "")
                        written += piece
                        if not cut:
                            break
                        if not written.strip() and think_now != "off":
                            # all of the room went to hidden reasoning: try once more without it
                            think_now = "off"
                            await lq.put(("log", "The model spent its whole allowance thinking; trying again with thinking off…"))
                            continue
                        if not piece.strip() or rnd == 8:
                            await lq.put(("chunk", "\n\n[[TRUNCATED]]"))
                            break
                        await lq.put(("log", f"Reached the output limit; continuing where it stopped ({rnd + 1})…"))
                    await lq.put(("end", None))
                except Exception as e:  # noqa: BLE001 — handed to the consumer
                    await lq.put(("exc", e))

            task = asyncio.create_task(pump())
            try:
                while True:
                    try:
                        kind, val = await asyncio.wait_for(lq.get(), timeout=10)
                    except asyncio.TimeoutError:
                        yield "ping", ""
                        continue
                    if kind == "end":
                        return
                    if kind == "exc":
                        raise val
                    yield kind, val
            finally:
                if not task.done():
                    task.cancel()
        # Cloud: cloud.complete() (pacing, retries, continuing cut-off replies) in a thread.
        q: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_running_loop()
        stop = threading.Event()
        profiles = dict(s.get("model_profiles") or {})
        if temperature is not None:
            profiles[f"{prov}:{model}"] = {**profiles.get(f"{prov}:{model}", {}), "temperature": temperature}
        policy = {**s["cloud"], "timeout_seconds": s["cloud"].get("cloud_timeout_seconds"), "model_profiles": profiles}

        def work():
            try:
                out = cloud.complete(prov, model, sys_, [{"role": "user", "content": usr_}], max_tokens=mtok,
                                     purpose=purpose, policy=policy,
                                     log=lambda m: loop.call_soon_threadsafe(q.put_nowait, ("log", m)),
                                     cancelled=stop.is_set)
                loop.call_soon_threadsafe(q.put_nowait, ("chunk", out))
                loop.call_soon_threadsafe(q.put_nowait, ("end", ""))
            except Exception as e:  # noqa: BLE001 — handed to the consumer
                loop.call_soon_threadsafe(q.put_nowait, ("exc", e))

        threading.Thread(target=work, daemon=True).start()
        try:
            while True:
                try:
                    kind, val = await asyncio.wait_for(q.get(), timeout=10)
                except asyncio.TimeoutError:
                    yield "ping", ""
                    continue
                if kind == "end":
                    return
                if kind == "exc":
                    raise val
                yield kind, val
        finally:
            stop.set()

    async def gen():
        yield ev("model", label)
        try:
            if task == "grammar":
                # Question tags by pattern (no model); misplaced modifiers by reading, applied as exact sentence swaps.
                fixed, n_tags = gram.fix_question_tags(text)
                yield ev("log", f"Question tags: {n_tags} \"said\" changed to \"asked\"." if n_tags else "Question tags: none to fix.")
                sys_ = system_prompt(p["bible"], ai_isms)
                pairs: list = []
                for part in intr.detect_parts(intr.split_paragraphs(fixed)):
                    reply = ""
                    async for kk, v in call(sys_, gram.build_detect(part, ch.get("title", ""), ch.get("pov", ""), instruction), 4000):
                        if kk == "chunk":
                            reply += v
                        else:
                            yield ev(kk, v)
                    pairs += gram.parse(clean_model_text(reply), fixed)
                for o, f in pairs:
                    yield ev("log", f"Modifier: {o[:70]}…")
                yield ev("log", f"Misplaced modifiers: {len(pairs)} fixed." if pairs else "Misplaced modifiers: none found.")
                yield ev("final", gram.apply(fixed, pairs))
                yield ev("done")
                return

            if task == "intrusion":
                # Find the lines with patterns (no model), then rewrite only the paragraphs that hold them.
                paras = intr.split_paragraphs(text)
                found = intr.find(text)
                yield ev("log", f"Pattern scan: {sum(len(v) for v in found.values())} line(s). Now reading for reworded ones…")
                sys_ = system_prompt(p["bible"], ai_isms)
                by_meaning: dict = {}
                for part in intr.detect_parts(paras):
                    reply = ""
                    async for kk, v in call(sys_, intr.build_detect(part, ch.get("title", ""), ch.get("pov", ""), instruction), 3000):
                        if kk == "chunk":
                            reply += v
                        else:
                            yield ev(kk, v)
                    by_meaning = intr.merge(by_meaning, intr.parse_detect(clean_model_text(reply), paras))
                extra = sum(len(v) for v in intr.merge(found, by_meaning).values()) - sum(len(v) for v in found.values())
                flags = intr.merge(found, by_meaning)
                if extra:
                    yield ev("log", f"Reading found {extra} more that the patterns missed.")
                n_lines = sum(len(v) for v in flags.values())
                if not flags:
                    yield ev("log", "No narrator intrusion found in this chapter.")
                    yield ev("final", "\n\n".join(paras))
                    yield ev("done")
                    return
                yield ev("log", f"Found {n_lines} line{'s' if n_lines != 1 else ''} in {len(flags)} paragraph{'s' if len(flags) != 1 else ''}.")
                out = list(paras)
                for k, (i, flagged) in enumerate(flags.items(), 1):
                    yield ev("log", f"Paragraph {k} of {len(flags)}: " + "; ".join(x[0][:60] for x in flagged))
                    usr_ = intr.build_fix(paras, i, flagged, ch.get("title", ""), ch.get("pov", ""))
                    res = ""
                    async for kk, v in call(sys_, usr_, int(len(paras[i].split()) * 2.5) + 600):
                        if kk == "chunk":
                            res += v
                        elif kk != "chunk":
                            yield ev(kk, v)
                    res = clean_model_text(res)
                    if res.strip() == "[[DELETE]]":
                        flagged_words = sum(len(x[0].split()) for x in flagged)
                        if len(paras[i].split()) <= flagged_words + 6:
                            out[i] = ""
                        else:
                            yield ev("log", f"Paragraph {k}: asked to delete a paragraph that holds more than the flagged lines, so it was kept.")
                    elif (not res or len(res.split()) > len(paras[i].split()) * 2 + 60 or "\n\n" in res.strip()
                          or len(paras[i].split()) - len(res.split()) > sum(len(x[0].split()) for x in flagged) + 12):
                        # empty, runaway, or it cut more than the flagged lines themselves: keep the author's text
                        yield ev("log", f"Paragraph {k}: the reply didn't look right, so the original was kept.")
                    else:
                        out[i] = res.strip()
                yield ev("final", "\n\n".join(x for x in out if x))
                yield ev("done")
                return

            chunked, eff = False, None
            if long_job and chunk_mode != "never":
                need = _tok(system) + _tok(user) + int(word_count(text) * 1.35 * (1.5 if grows else 1.1)) + 300
                if prov == "local":
                    ctx = await local.context_length(s["local"], model, s.get("num_ctx"))
                    eff = ctx or 8192
                    if chunk_mode == "always" or need > eff:
                        chunked = True
                        yield ev("log", (f"{model} is loaded with a {ctx:,}-token context and this chapter needs about {need:,}, "
                                         "so it's being edited scene by scene." if ctx and need > ctx else
                                         "Editing scene by scene."))
                elif chunk_mode == "always":
                    chunked, eff = True, 32000
                    yield ev("log", "Editing scene by scene.")

            if not chunked:
                if prov != "local":
                    async for k, v in call(system, user, max_tokens):
                        yield ev(k, v)
                    yield ev("done")
                    return
                out = ""
                async for k, v in call(system, user, max_tokens):
                    if k == "chunk":
                        out += v
                    yield ev(k, v)
                if "[[TRUNCATED]]" in out or not clean_model_text(out):
                    room = int(max_tokens or 4000) * 2
                    if eff:
                        room = min(room, max(1000, eff - _tok(system) - _tok(user) - 200))
                    yield ev("log", f"The reply {'came back empty' if not clean_model_text(out) else 'ran out of room'}; "
                                    f"trying again with more room ({room:,} tokens).")
                    out = ""
                    async for k, v in call(system, user, room):
                        if k == "chunk":
                            out += v
                        elif k != "chunk":
                            yield ev(k, v)
                    if not clean_model_text(out):
                        raise RuntimeError(EMPTY_LOCAL)
                    if "[[TRUNCATED]]" in out:
                        yield ev("log", "The reply still hit the output limit; its end may be cut. "
                                        "Scene-by-scene mode (Settings → Long chapters) avoids this.")
                    yield ev("final", clean_model_text(out))
                yield ev("done")
                return

            sys_tok = _tok(system)
            budget = max(1200, eff - sys_tok - 1700)
            per_word = 1.35 * (2.7 if grows else 2.2)
            target = int(max(250, min(900, budget / per_word)))
            parts = _split_parts(text, target)
            final = ""
            for n, part in enumerate(parts, 1):
                yield ev("log", f"Part {n} of {len(parts)} · {word_count(part):,} words")
                after = "\n\n".join(parts[n:])
                sys_, usr_ = build_part(task, p["bible"], ai_isms, ch, prev_summary, part, final, after, n, len(parts),
                                        instruction, steam_opts)
                mtok = int(word_count(part) * 1.35 * (2.4 if grows else 1.7)) + 700
                out = ""
                if n > 1:
                    yield ev("chunk", "\n\n")
                async for k, v in call(sys_, usr_, mtok):
                    if k == "chunk":
                        out += v
                    yield ev(k, v)
                cleaned = clean_model_text(out)
                if prov == "local" and ("[[TRUNCATED]]" in out or not cleaned):
                    room = min(mtok * 3, max(mtok * 2, (eff or 8192) - _tok(sys_) - _tok(usr_) - 200))
                    yield ev("log", f"Part {n} {'came back empty' if not cleaned else 'ran out of room'}; "
                                    f"trying again with more room ({room:,} tokens).")
                    out = ""
                    async for k, v in call(sys_, usr_, room):
                        if k == "chunk":
                            out += v
                        else:
                            yield ev(k, v)
                    cleaned = clean_model_text(out)
                    # show the retried part in place of the cut-off one
                    yield ev("final", (final + "\n\n" + cleaned).strip())
                if "[[TRUNCATED]]" in out:
                    yield ev("log", f"Part {n} hit the output limit; its end may be cut.")
                if not cleaned:
                    raise RuntimeError(f"Part {n} came back empty. " + (EMPTY_LOCAL if prov == "local" else
                                       "The model may be too small for this pass."))
                final = (final + "\n\n" + cleaned).strip()
            yield ev("final", final)
            yield ev("done")
        except local.LocalUnavailable as e:
            yield ev("error", str(e))
        except cloud.ProviderCancelled:
            yield ev("error", "Stopped.")
        except cloud.ProviderError as e:
            yield ev("error", str(e))
        except Exception as e:
            yield ev("error", f"{type(e).__name__}: {e}" if not isinstance(e, RuntimeError) else str(e))

    return StreamingResponse(gen(), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})


def _tok(t: str) -> int:
    return int(len(t) / 3.6)


def _split_parts(text: str, target_words: int) -> list[str]:
    paras = [x for x in re.split(r"\n\s*\n", text) if x.strip()]
    parts, cur, wc_ = [], [], 0
    for para in paras:
        cur.append(para)
        wc_ += word_count(para)
        if wc_ >= target_words:
            parts.append(cur)
            cur, wc_ = [], 0
    if cur:
        if parts and wc_ < target_words * 0.4:
            parts[-1].extend(cur)
        else:
            parts.append(cur)
    return ["\n\n".join(x) for x in parts] or [text]


SCAFFOLD = re.compile(
    r"^\s*(?:CHAPTER TEXT|PART TEXT|SELECTED PASSAGE|STORY BIBLE|PREVIOUS CHAPTER SUMMARY|POV character|CHAPTER|"
    r"TEXT (?:BEFORE|AFTER)[^:\n]*)\s*:.*$|^\s*(?:<<<|>>>)\s*$", re.M)


EMPTY_LOCAL = ("The model used its whole output allowance without writing the edit. Thinking models (names with "
               "r1, qwen3, reasoning or thinking) often do this; try a regular instruct model, or a smaller "
               "context so parts are shorter.")


def clean_model_text(t: str) -> str:
    t = re.sub(r"<think>.*?(</think>|$)", "", t or "", flags=re.S)
    t = t.replace("[[TRUNCATED]]", "")
    t = SCAFFOLD.sub("", t)
    t = re.sub(r"^\s*```[a-z]*\s*$", "", t, flags=re.M)
    t = re.sub(r"^(?:here is|here's)[^\n]{0,120}:\s*\n", "", t.strip(), flags=re.I)
    return re.sub(r"\n{3,}", "\n\n", t.replace("\r\n", "\n")).strip()


# ---------------- export ----------------

@app.get("/api/projects/{pid}/export")
def export(pid: str, format: str = "docx"):
    p = st.load_project(pid)
    chapters = [(c, st.read_text(pid, c["id"])) for c in p["chapters"]]
    safe = re.sub(r"[^\w\- ]+", "", p["bible"].get("title") or p["name"]).strip() or "manuscript"
    if format == "docx":
        return Response(to_docx(p, chapters),
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="{safe}.docx"'})
    if format == "md":
        return Response(to_markdown(p, chapters), media_type="text/markdown",
                        headers={"Content-Disposition": f'attachment; filename="{safe}.md"'})
    return Response(to_text(p, chapters), media_type="text/plain",
                    headers={"Content-Disposition": f'attachment; filename="{safe}.txt"'})


# ---------------- static ----------------

@app.middleware("http")
async def _no_stale_ui(request, call_next):
    resp = await call_next(request)
    if request.url.path.startswith("/static/"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/api/update-check")
def update_check():
    """Is a newer version on GitHub? (Cached for 6 hours; offline just means no banner.)"""
    from . import updates
    return updates.check()


@app.post("/api/update-install")
def update_install():
    """Desktop app only: download the new release, swap it in and reopen."""
    from . import updates
    return updates.install()


@app.get("/api/update-status")
def update_status():
    from . import updates
    return updates.status()


@app.post("/api/repetition-csv")
def repetition_csv(csv: str = Form(...)):
    """Hands the report's spreadsheet back as a download (works in the browser and in the desktop window)."""
    return Response(csv.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="Repetition report.csv"'})


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


def _page(page: str, files: tuple[str, ...]):
    # stamp the interface files with this version, so a browser never mixes a new page with old code
    import hashlib
    html = (ROOT / "static" / page).read_text(encoding="utf-8")
    for name in files:
        digest = hashlib.md5((ROOT / "static" / name).read_bytes()).hexdigest()[:10]
        html = html.replace(f"/static/{name}", f"/static/{name}?v={digest}")
    return Response(html, media_type="text/html", headers={"Cache-Control": "no-store"})


@app.get("/")
def index():
    return _page("index.html", ("app.js", "style.css"))


@app.get("/repetition")
def repetition():
    return _page("repetition.html", ("repetition-engine.js", "repetition.js", "style.css"))
