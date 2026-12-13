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

# Looser heading styles. These only count when a manuscript has at least 3 of them, so an ordinary line
# like "One." or a numbered list doesn't start a chapter by accident.
_NUMWORDS = rf"(?:{WORD_NUMS})(?:[\s-](?:{WORD_NUMS}))*"
LOOSE_PATTERNS = [
    # ONE / One: The Unasked Step / Twenty-Three — Title
    re.compile(rf"^\s*{_NUMWORDS}\s*(?:[:.\-–—]\s*\S.{{0,80}})?$", re.I),
    # 1. The Unasked Step / 12 – Title / 3: Title
    re.compile(r"^\s*\d{1,3}\s*[.:\-–—]\s+\S.{0,80}$"),
    # IV / XII. (capital roman numerals on their own)
    re.compile(r"^\s*[IVXLC]{1,7}\.?\s*$"),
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
            t = p.text.replace("\x0b", "\n").replace("\x0c", "\n").strip()
            if not t:
                continue
            style = (p.style.name if p.style is not None else "") or ""
            is_heading = style.lower().startswith(("heading", "title"))
            # A heading and the first lines of the chapter in one paragraph, separated by line breaks
            # (Shift+Enter, common in Google Docs exports): pull the heading out on its own.
            lines = [l.strip() for l in t.split("\n") if l.strip()]
            if not is_heading and len(lines) > 1 and _heading_kind(lines[0], False):
                paras.append(lines[0])
                flags.append(False)
                rest = " ".join(lines[1:])
                paras.append(rest)
                flags.append(False)
                continue
            paras.append(re.sub(r"\s*\n\s*", " ", t) if not is_heading else t)
            flags.append(is_heading)
        return paras, flags
    text = data.decode("utf-8", errors="replace")
    if text.startswith("﻿"):
        text = text[1:]
    paras = []
    for para in paragraphs(normalize_paragraphs(text)):
        lines = para.split("\n")
        if len(lines) > 1 and _heading_kind(lines[0].strip(), False):
            paras.append(lines[0].strip())
            rest = "\n".join(lines[1:]).strip()
            if rest:
                paras.append(rest)
        else:
            paras.append(para)
    flags = [bool(re.match(r"^\s*#{1,3}\s+\S", p)) for p in paras]
    return paras, flags


def _plain(p: str) -> str:
    """Drop Markdown emphasis around a line: **Chapter Two** / _One_ → Chapter Two / One."""
    return re.sub(r"^[\s*_]+|[\s*_]+$", "", p)


def _heading_kind(p: str, styled: bool) -> str | None:
    """'strict' for clear headings, 'loose' for styles that only count when there are several, else None."""
    if len(p) > 120:
        return None
    if styled:
        return "strict"
    q = _plain(p)
    if any(pat.match(q) for pat in HEADING_PATTERNS):
        return "strict"
    if any(pat.match(q) for pat in LOOSE_PATTERNS):
        return "loose"
    return None


def _is_heading(p: str, styled: bool) -> bool:
    return _heading_kind(p, styled) is not None


def _looks_like_subtitle(p: str) -> bool:
    """A short line right after a heading, e.g. a POV name or chapter title."""
    if len(p) > 60 or len(p.split()) > 8:
        return False
    if re.search(r"[.!?…\"”]$", p) and not re.match(r"^[A-Z\s.'-]+$", p):
        return False
    return not _is_heading(p, False)


def _clean_heading(p: str) -> str:
    return _plain(re.sub(r"^\s*#{1,3}\s+", "", p)).strip()


def split_chapters(paras: list[str], flags: list[bool], mode: str = "auto", target_words: int = 3000,
                   heading_idx: list[int] | None = None):
    """Split paragraphs into chapters. Returns list of {title, pov, text}.
    heading_idx: use exactly these paragraphs as chapter headings (from split_by_example)."""
    if mode == "length":
        return _split_by_length(paras, target_words)
    if heading_idx is not None:
        return _chapters_at(paras, flags, sorted(set(heading_idx)))

    kinds = {i: _heading_kind(p, flags[i]) for i, p in enumerate(paras)}
    heading_idx = [i for i, k in kinds.items() if k]
    # Bare-number and loose headings only count if there are several of them.
    bare = re.compile(r"^\s*\d{1,3}\.?\s*$")
    bare_hits = [i for i in heading_idx if bare.match(_plain(paras[i])) and not flags[i]]
    if 0 < len(bare_hits) < 3:
        heading_idx = [i for i in heading_idx if i not in bare_hits]
    loose_hits = [i for i in heading_idx if kinds[i] == "loose"]
    if 0 < len(loose_hits) < 3:
        heading_idx = [i for i in heading_idx if i not in loose_hits]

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
    return _chapters_at(paras, flags, heading_idx)


def _chapters_at(paras: list[str], flags: list[bool], heading_idx: list[int]):
    if not heading_idx:
        return [{"title": "Chapter 1", "pov": "", "text": "\n\n".join(paras)}]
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


def _short_line(p: str) -> bool:
    q = _plain(p)
    return 0 < len(q) <= 100 and len(q.split()) <= 12 and not SCENE_BREAK.match(q)


def heading_candidates(text: str) -> list[dict]:
    """Lines inside a chapter that look like they might start another chapter.
    Returns [{index, text, reason, strong}] with index = paragraph number in the chapter (never 0)."""
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    for k, p in enumerate(paras):
        if k == 0 or not _short_line(p):
            continue
        q = _plain(p).strip()
        kind = _heading_kind(q, False)
        reason, strong = None, False
        if kind == "strict":
            reason, strong = "chapter heading", True
        elif kind == "loose":
            reason, strong = "numbered heading", True
        elif re.match(r"^\s*(?:\S+\s+){0,2}chapter\b", q, re.I):
            reason, strong = "mentions “chapter”", True
        elif re.search(r"[A-Za-z]{2}", q) and q == q.upper() and not re.search(r"[.!?,;\"”]$", q):
            reason = "short line in capitals"
        elif re.match(r"^\s*(\*\*|__).+(\*\*|__)\s*$", p):
            reason = "bold line on its own"
        if reason:
            out.append({"index": k, "text": q, "reason": reason, "strong": strong})
    return out


def style_pattern(example: str) -> re.Pattern | None:
    """Learn a heading style from one example line, e.g. 'Chapter Two – The Rope' → lines starting 'Chapter'."""
    q = _plain(re.sub(r"^\s*#{1,3}\s+", "", example or "")).strip()
    if not q:
        return None
    first = q.split()[0]
    word = re.sub(r"[^\w'’-]", "", first)
    if re.fullmatch(_NUMWORDS, word, re.I):
        return re.compile(rf"^\s*{_NUMWORDS}\b", re.I)
    if re.fullmatch(r"\d{1,3}\.?", first):
        return re.compile(r"^\s*\d{1,3}\b")
    if re.fullmatch(r"[IVXLC]{1,7}\.?", first):
        return re.compile(r"^\s*[IVXLC]{1,7}\b")
    if word and re.search(r"[A-Za-z]", word):
        return re.compile(rf"^\s*{re.escape(word)}\b", re.I)
    return re.compile(rf"^\s*{re.escape(first)}")


def split_by_example(paras: list[str], example: str) -> tuple[list[dict], int]:
    """Re-split using every line written in the same style as the example heading."""
    pat = style_pattern(example)
    if not pat:
        return [], 0
    limit = max(12, len(_plain(example).split()) + 6)
    sentence_end = re.compile(r"[.!?…][\"”’)]?\s*$")
    allow_sentence = bool(sentence_end.search(_plain(example)))
    idx = [i for i, p in enumerate(paras)
           if len(p) <= 120 and len(_plain(p).split()) <= limit and pat.match(_plain(p))
           and (allow_sentence or not sentence_end.search(_plain(p)))]
    flags = [False] * len(paras)
    return split_chapters(paras, flags, heading_idx=idx), len(idx)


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
    # Named "Section", not "Chapter", so nobody mistakes a length cut for a real chapter.
    return [
        {"title": f"Section {i + 1}", "pov": "", "text": "\n\n".join(c), "by_length": True}
        for i, c in enumerate(chapters)
    ]
