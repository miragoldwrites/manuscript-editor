"""Quote style: turn straight quotes into curly (smart) ones, or the reverse."""
from __future__ import annotations

import re

STYLES = ("keep", "curly", "straight")

# Words that start with an apostrophe standing in for missing letters ('em, 'til, '90s): these get ’, not ‘.
_ELISIONS = re.compile(r"^(?:em|til|tis|twas|cause|bout|round|n|nother|kay|scuse|cept|fore|less|ere|im|er|ow|ello|ave|ad|e)\b"
                       r"|^\d{2}s?\b", re.I)
_OPENERS = set(" \t\n\r([{<—–-/") | {" "}


def curly(text: str) -> str:
    """Straight quotes → curly. Leaves quotes that are already curly alone."""
    if not text or ('"' not in text and "'" not in text):
        return text
    out = []
    n = len(text)
    for i, ch in enumerate(text):
        prev = text[i - 1] if i else ""
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == '"':
            starts_word = bool(nxt) and not nxt.isspace() and nxt not in ".,;:!?)]}…"
            opening = ((not prev) or prev in _OPENERS or prev in "“‘") and starts_word
            out.append("“" if opening else "”")
        elif ch == "'":
            if prev and (prev.isalnum()) and nxt and (nxt.isalnum()):
                out.append("’")                       # don't, it's, o'clock
            elif (not prev or prev in _OPENERS or prev in "“‘") and _ELISIONS.match(text[i + 1:i + 8]):
                out.append("’")                       # 'em, 'til, '90s
            elif ((not prev) or prev in _OPENERS or prev in "“") and nxt and not nxt.isspace() and nxt not in ".,;:!?)]}…":
                out.append("‘")
            else:
                out.append("’")                       # closing quote or plural possessive (the Joneses')
        else:
            out.append(ch)
    return "".join(out)


def straight(text: str) -> str:
    """Curly quotes → straight."""
    return (text or "").translate(str.maketrans({"“": '"', "”": '"', "„": '"', "‟": '"', "‘": "'", "’": "'", "‚": "'", "‛": "'"}))


def apply(text: str, style: str | None) -> str:
    if style == "curly":
        return curly(text)
    if style == "straight":
        return straight(text)
    return text


def mixed(text: str) -> bool:
    """True when a text uses both straight and curly quotes."""
    has_straight = bool(re.search(r"[\"']", text or ""))
    has_curly = bool(re.search(r"[“”‘’]", text or ""))
    return has_straight and has_curly
