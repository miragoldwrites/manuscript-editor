"""File-based storage. Everything lives under the data folder as plain JSON and .txt files."""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
# Projects, keys and settings live in ONE place outside the app folder, so re-downloading, re-cloning or
# moving the app never hides your work.
DATA = Path(os.environ.get("MANUSCRIPT_EDITOR_DATA") or Path.home() / "Documents" / "Manuscript Editor Data")
PROJECTS = DATA / "projects"
SETTINGS = DATA / "settings.json"




PROJECTS.mkdir(parents=True, exist_ok=True)
RECOVERED: list[str] = []  # kept for the /api/meta response

DEFAULT_BIBLE = {
    "title": "", "series": "", "genre": "", "pov_style": "", "tense": "",
    "heat_ceiling": 4, "hard_limits": "", "allowed": "", "characters": "", "style": "", "notes": "",
}


def now() -> float:
    return round(time.time(), 3)


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def _safe(id_: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", id_ or ""):
        raise KeyError(id_)
    return id_


def _write_json(path: Path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _write_text(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def wc(text: str) -> int:
    return len(re.findall(r"\b[\w'’-]+\b", text))


# ---------- settings ----------

def load_settings() -> dict:
    from .prompts import DEFAULT_AI_ISMS
    base = {
        # Local OpenAI-compatible server (LM Studio, Ollama, ...)
        "local": {"preset": "lmstudio", "base_url": "http://127.0.0.1:1234/v1", "api_key": "local", "timeout_seconds": 900},
        # Which model does which job. provider = "local" or a cloud provider id (anthropic, openai, google…).
        # temperature/max_tokens left empty = per-model-family defaults.
        "routing": {
            "edit": {"provider": "local", "model": "", "temperature": None, "max_tokens": None, "thinking": "off"},
            "steam": {"provider": "local", "model": "", "temperature": 0.85, "max_tokens": None, "thinking": "off"},
            "summary": {"provider": "local", "model": "", "temperature": 0.3, "max_tokens": None, "thinking": "off"},
        },
        # Cloud call handling
        "cloud": {"pause_seconds": None, "max_retries": 5, "cloud_timeout_seconds": 600, "continue_cutoffs": 3},
        "model_profiles": {},
        "num_ctx": 24576,
        "chunk_mode": "auto",
        "quotes": "keep",       # keep | curly | straight: applied to every AI result before you review it   # scene-by-scene editing when a chapter won't fit the local model
        "ai_isms": DEFAULT_AI_ISMS,
    }
    if SETTINGS.exists():
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        for k in ("local", "cloud"):
            base[k].update(saved.get(k, {}))
        for k, v in saved.get("routing", {}).items():
            base["routing"].setdefault(k, {}).update(v)
        for k in ("num_ctx", "ai_isms", "model_profiles", "chunk_mode", "quotes"):
            if k in saved:
                base[k] = saved[k]
    return base


def save_settings(s: dict):
    _write_json(SETTINGS, s)
    try:
        os.chmod(SETTINGS, 0o600)
    except OSError:
        pass


# ---------- projects ----------

def pdir(pid: str) -> Path:
    return PROJECTS / _safe(pid)


def cdir(pid: str, cid: str) -> Path:
    return pdir(pid) / "chapters" / _safe(cid)


def list_projects() -> list[dict]:
    out = []
    for d in PROJECTS.iterdir():
        f = d / "project.json"
        if f.exists():
            p = json.loads(f.read_text(encoding="utf-8"))
            out.append({
                "id": p["id"], "name": p["name"], "updated": p.get("updated", 0),
                "chapters": len(p["chapters"]), "words": sum(c.get("words", 0) for c in p["chapters"]),
            })
    return sorted(out, key=lambda x: -x["updated"])


def load_project(pid: str) -> dict:
    f = pdir(pid) / "project.json"
    if not f.exists():
        raise KeyError(pid)
    p = json.loads(f.read_text(encoding="utf-8"))
    p["bible"] = {**DEFAULT_BIBLE, **p.get("bible", {})}
    return p


def save_project(p: dict):
    p["updated"] = now()
    _write_json(pdir(p["id"]) / "project.json", p)


def create_project(name: str, chapters: list[dict], bible: dict | None = None) -> dict:
    pid = new_id()
    pdir(pid).mkdir(parents=True)
    p = {"id": pid, "name": name or "Untitled", "created": now(), "updated": now(),
         "bible": {**DEFAULT_BIBLE, **(bible or {}), "title": (bible or {}).get("title") or name},
         "chapters": []}
    for ch in chapters:
        p["chapters"].append(_new_chapter(pid, ch.get("title", ""), ch.get("pov", ""), ch.get("text", "")))
    save_project(p)
    return p


def _new_chapter(pid: str, title: str, pov: str, text: str) -> dict:
    cid = new_id()
    d = cdir(pid, cid)
    (d / "versions").mkdir(parents=True)
    _write_text(d / "original.txt", text)
    _write_text(d / "current.txt", text)
    return {"id": cid, "title": title, "pov": pov, "summary": "", "words": wc(text), "has_proposal": False, "has_notes": False}


def find_chapter(p: dict, cid: str) -> tuple[int, dict]:
    for i, c in enumerate(p["chapters"]):
        if c["id"] == cid:
            return i, c
    raise KeyError(cid)


def read_text(pid: str, cid: str) -> str:
    return (cdir(pid, cid) / "current.txt").read_text(encoding="utf-8")


def write_text(p: dict, cid: str, text: str, version_label: str | None):
    """Replace current text, snapshotting the old text as a version first."""
    d = cdir(p["id"], cid)
    old = read_text(p["id"], cid)
    if version_label and old != text:
        vid = f"{int(time.time() * 1000)}"
        _write_json(d / "versions" / f"{vid}.json", {"id": vid, "label": version_label, "created": now(), "words": wc(old), "text": old})
    _write_text(d / "current.txt", text)
    _, ch = find_chapter(p, cid)
    ch["words"] = wc(text)


def list_versions(pid: str, cid: str) -> list[dict]:
    d = cdir(pid, cid) / "versions"
    out = []
    for f in sorted(d.glob("*.json"), reverse=True):
        v = json.loads(f.read_text(encoding="utf-8"))
        out.append({k: v[k] for k in ("id", "label", "created", "words")})
    return out


def read_version(pid: str, cid: str, vid: str) -> str:
    if vid == "original":
        return (cdir(pid, cid) / "original.txt").read_text(encoding="utf-8")
    f = cdir(pid, cid) / "versions" / f"{_safe(vid)}.json"
    return json.loads(f.read_text(encoding="utf-8"))["text"]


def get_proposal(pid: str, cid: str) -> dict | None:
    f = cdir(pid, cid) / "proposal.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def set_proposal(p: dict, cid: str, proposal: dict | None):
    f = cdir(p["id"], cid) / "proposal.json"
    if proposal is None:
        if f.exists():
            f.unlink()
    else:
        _write_json(f, proposal)
    _, ch = find_chapter(p, cid)
    ch["has_proposal"] = proposal is not None


def get_notes(pid: str, cid: str) -> list[dict]:
    f = cdir(pid, cid) / "notes.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def set_notes(p: dict, cid: str, notes: list[dict]):
    _write_json(cdir(p["id"], cid) / "notes.json", notes)
    _, ch = find_chapter(p, cid)
    ch["has_notes"] = bool(notes)


def add_chapter_after(p: dict, after_index: int, title: str, pov: str, text: str) -> dict:
    ch = _new_chapter(p["id"], title, pov, text)
    p["chapters"].insert(after_index + 1, ch)
    return ch


def remove_chapter(p: dict, cid: str):
    i, _ = find_chapter(p, cid)
    p["chapters"].pop(i)
    trash = DATA / "trash" / p["id"]
    trash.mkdir(parents=True, exist_ok=True)
    shutil.move(str(cdir(p["id"], cid)), str(trash / f"{cid}-{int(time.time())}"))


def delete_project(pid: str):
    trash = DATA / "trash"
    trash.mkdir(exist_ok=True)
    shutil.move(str(pdir(pid)), str(trash / f"project-{pid}-{int(time.time())}"))


# ---------- saved prompts (shared by every project) ----------

PROMPTS = DATA / "prompts.json"
STARTER_PROMPTS = {
    "edit": [
        {"name": "Keep my voice, strip AI-isms",
         "text": "Keep my voice and sentence rhythm. Remove AI-isms and stock phrases, and replace each with something concrete and specific to this scene. Don't change plot, dialogue meaning or heat level."},
        {"name": "Fix POV mirroring",
         "text": "Find any place where events already shown in the other POV are re-described here, and cut or compress them so this chapter only adds what this POV character uniquely sees, thinks or wants."},
        {"name": "Tighten dialogue and banter",
         "text": "Tighten the dialogue and banter: cut filler tags and adverbs, keep each character's distinct voice, sharpen the comebacks. Leave narration mostly as is."},
    ],
    "steam": [
        {"name": "Monster romance, graphic, show don't tell",
         "text": "Use language befitting the spicy/erotic genre for monster romance. Show the graphic act(s), don't tell."},
        {"name": "Slow burn with a clear emotional engine",
         "text": "Slow the scene down. Build tension through small physical details and what each of them is holding back. Make clear what this moment changes between them, and keep consent clear and enthusiastic."},
    ],
}


def load_prompts() -> dict:
    if PROMPTS.exists():
        try:
            d = json.loads(PROMPTS.read_text(encoding="utf-8"))
            return {"edit": d.get("edit", []), "steam": d.get("steam", [])}
        except Exception:
            pass
    d = {k: [{"id": new_id(), **x} for x in v] for k, v in STARTER_PROMPTS.items()}
    _write_json(PROMPTS, d)
    return d


def save_prompt(kind: str, name: str, text: str) -> dict:
    d = load_prompts()
    items = d[kind]
    for it in items:
        if it["name"].strip().lower() == name.strip().lower():
            it["text"] = text
            break
    else:
        items.append({"id": new_id(), "name": name.strip(), "text": text})
    items.sort(key=lambda x: x["name"].lower())
    _write_json(PROMPTS, d)
    return d


def delete_prompt(kind: str, pid: str) -> dict:
    d = load_prompts()
    d[kind] = [x for x in d[kind] if x["id"] != pid]
    _write_json(PROMPTS, d)
    return d
