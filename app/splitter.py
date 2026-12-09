"""Manuscript import and chapter detection."""
from __future__ import annotations

import io
import re

WORD_NUMS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    "fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
    "eighty|ninety|hundred"
)

HEADING_PATTERNS = [
    # Chapter 1 / CHAPTER ONE / Ch. 12 / Chapter Twenty-Three: Title
    re.compile(
        rf"^\s*(chapter|ch\.)\s+((\d+)|([ivxlcdm]+)|((?:{WORD_NUMS})(?:[\s-](?:{WORD_NUMS}))*))\b.*$",
        re.I,
    ),
    re.compile(r"^\s*(prologue|epilogue|interlude|afterword|foreword)\b.{0,80}$", re.I),
    re.compile(r"^\s*part\s+(\d+|[ivxlcdm]+|" + WORD_NUMS + r")\b.{0,80}$", re.I),
    # Markdown headings
    re.compile(r"^\s*#{1,3}\s+\S.*$"),
    # A bare number on its own line: "1" or "12."
    re.compile(r"^\s*\d{1,3}\.?\s*$"),
]

SCENE_BREAK = re.compile(r"^\s*([*#~•]\s*){1,5}$|^\s*-{3,}\s*$")


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'’-]+\b", text))


def normalize_paragraphs(text: str) -> str:
    """Return text with exactly one blank line between paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", "\n")
    lines = text.split("\n")
    non_empty = [l for l in lines if l.strip()]
    blank_count = sum(1 for l in lines if not l.strip())
    # If the text has almost no blank lines, each line is a paragraph.
    if non_empty and blank_count < len(non_empty) * 0.2:
        paras = [l.strip() for l in non_empty]
    else:
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        paras = [re.sub(r"\s*\n\s*", " ", p) if not _looks_like_verse(p) else p for p in paras]
    return "\n\n".join(paras)


def _looks_like_verse(p: str) -> bool:
    lines = p.split("\n")
    return len(lines) > 1 and all(len(l) < 60 for l in lines)


def paragraphs(text: str) -> list[str]:
    return [p for p in text.split("\n\n") if p.strip()]


def read_upload(filename: str, data: bytes) -> tuple[list[str], list[bool]]:
    """Return (paragraphs, is_heading_flags) from an uploaded file."""
    name = filename.lower()
    if name.endswith(".docx"):
        import docx  # python-docx

        doc = docx.Document(io.BytesIO(data))
        paras, flags = [], []
        for p in doc.paragraphs:
            t = p.text.strip()
            if not t:
                continue
            style = (p.style.name if p.style is not None else "") or ""
            is_heading = style.lower().startswith(("heading", "title"))
            paras.append(t)
            flags.append(is_heading)
        return paras, flags
    text = data.decode("utf-8", errors="replace")
    if text.startswith("﻿"):
        text = text[1:]
    paras = []
    for para in paragraphs(normalize_paragraphs(text)):
        lines = para.split("\n")
        if len(lines) > 1 and _is_heading(lines[0].strip(), False):
            paras.append(lines[0].strip())
            rest = "\n".join(lines[1:]).strip()
            if rest:
                paras.append(rest)
        else:
            paras.append(para)
    flags = [bool(re.match(r"^\s*#{1,3}\s+\S", p)) for p in paras]
    return paras, flags


def _is_heading(p: str, styled: bool) -> bool:
    if len(p) > 120:
        return False
    if styled:
        return True
    return any(pat.match(p) for pat in HEADING_PATTERNS)


def _looks_like_subtitle(p: str) -> bool:
    """A short line right after a heading, e.g. a POV name or chapter title."""
    if len(p) > 60 or len(p.split()) > 8:
        return False
    if re.search(r"[.!?…\"”]$", p) and not re.match(r"^[A-Z\s.'-]+$", p):
        return False
    return not _is_heading(p, False)


def _clean_heading(p: str) -> str:
    return re.sub(r"^\s*#{1,3}\s+", "", p).strip()


def split_chapters(paras: list[str], flags: list[bool], mode: str = "auto", target_words: int = 3000):
    """Split paragraphs into chapters. Returns list of {title, pov, text}."""
    if mode == "length":
        return _split_by_length(paras, target_words)

    heading_idx = [i for i, p in enumerate(paras) if _is_heading(p, flags[i])]
    # Bare-number headings only count if there are several of them.
    bare = re.compile(r"^\s*\d{1,3}\.?\s*$")
    bare_hits = [i for i in heading_idx if bare.match(paras[i]) and not flags[i]]
    if 0 < len(bare_hits) < 3:
        heading_idx = [i for i in heading_idx if i not in bare_hits]

    # Ignore a "Part" heading directly followed by a chapter heading
    # (keep the chapter heading). Also collapse consecutive headings.
    collapsed = []
    for i in heading_idx:
        if collapsed and i == collapsed[-1] + 1:
            # Two headings in a row: treat the second as subtitle of the first
            continue
        collapsed.append(i)
    heading_idx = collapsed

    if not heading_idx:
        return _split_by_length(paras, target_words)

    chapters = []
    front = paras[: heading_idx[0]]
    if front and word_count("\n".join(front)) > 0:
        chapters.append({"title": "Front Matter", "pov": "", "text": "\n\n".join(front)})

    for n, start in enumerate(heading_idx):
        end = heading_idx[n + 1] if n + 1 < len(heading_idx) else len(paras)
        title = _clean_heading(paras[start])
        body_start = start + 1
        pov = ""
        # Consecutive heading collapsed above: use it as subtitle
        if body_start < end and (_is_heading(paras[body_start], flags[body_start]) or _looks_like_subtitle(paras[body_start])):
            sub = _clean_heading(paras[body_start])
            if len(sub.split()) <= 2 and sub[:1].isupper() and sub.split()[0].lower() not in ("the", "a", "an", "part", "book"):
                pov = sub
            title = f"{title} — {sub}"
            body_start += 1
        if not pov:
            m = re.match(r"^\s*(?:chapter|ch\.)\s+\S+\s*[:\-–—]\s*(.+)$", title, re.I)
            if m:
                cand = m.group(1).strip()
                if len(cand.split()) <= 2 and cand[:1].isupper() and cand.split()[0].lower() not in ("the", "a", "an"):
                    pov = cand
        body = paras[body_start:end]
        chapters.append({"title": title, "pov": pov, "text": "\n\n".join(body)})
    return chapters


def _split_by_length(paras: list[str], target_words: int):
    chapters, cur, wc = [], [], 0
    for p in paras:
        cur.append(p)
        wc += word_count(p)
        if wc >= target_words and not SCENE_BREAK.match(p):
            chapters.append(cur)
            cur, wc = [], 0
    if cur:
        if chapters and wc < target_words * 0.3:
            chapters[-1].extend(cur)
        else:
            chapters.append(cur)
    return [
        {"title": f"Chapter {i + 1}", "pov": "", "text": "\n\n".join(c)} for i, c in enumerate(chapters)
    ]
