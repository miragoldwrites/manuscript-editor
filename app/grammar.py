"""Misplaced modifiers and question tags: find a few real grammar slips in a chapter and fix only those sentences.

Question tags ("Where?” she said.) are fixed by pattern, with no model. Misplaced or dangling modifiers and
subjects buried far from their verbs need reading, so a model lists them; each fix is checked against the
chapter text and applied as an exact sentence swap, so nothing else in the chapter can change.
"""
from __future__ import annotations

import json
import re

_SAYERS = r"(I|he|she|they|we|you|[A-Z][a-z]+(?: [A-Z][a-z]+)?)"
_TAG_AFTER = re.compile(r"(\?[”\"]\s+)" + _SAYERS + r" said\b")
_TAG_INVERTED = re.compile(r"(\?[”\"]\s+)said " + _SAYERS + r"\b")
_TAG_CAP = re.compile(r"(\?[”\"]\s+)(He|She|They|We) (said|asked)\b")


def fix_question_tags(text: str) -> tuple[str, int]:
    """A question takes "asked", not "said". Also lower-cases a tag pronoun after a question mark."""
    n = 0

    def cap(m):
        nonlocal n
        n += 1
        return f"{m.group(1)}{m.group(2).lower()} asked"

    text = _TAG_CAP.sub(cap, text)

    def after(m):
        nonlocal n
        n += 1
        return f"{m.group(1)}{m.group(2)} asked"

    text = _TAG_AFTER.sub(after, text)

    def inv(m):
        nonlocal n
        n += 1
        return f"{m.group(1)}asked {m.group(2)}"

    text = _TAG_INVERTED.sub(inv, text)
    return text, n


DETECT_TASK = (
    "Find real grammar slips of two kinds in the NARRATION of the chapter below (not inside dialogue quotes):\n"
    "1. Misplaced or dangling modifier: a modifier, appositive, or a where/which/who clause sits next to the wrong noun, "
    "so it grammatically describes something it shouldn't. Example: \"The refrigerator in the back, where I keep the "
    "vaccines and a lasagna my landlady made me, went silent.\" (the where-clause belongs to \"the back\", yet it reads as "
    "if it describes the refrigerator, and it buries the verb). Also participial phrases whose implied subject isn't the "
    "sentence's subject: \"The name came to me at four in the morning, standing over the manifests\" (the name wasn't "
    "standing). \"Dmitri's boots hammered down the corridor, flanked by two guards\" (the boots weren't flanked).\n"
    "2. Subject and verb split so far apart by an interrupting clause that the reader loses who is doing what.\n\n"
    "Do NOT flag: sentence fragments, run-ons or repetition used for voice and rhythm; casual or profane phrasing; "
    "anything a careful reader would understand correctly on first read. This author's voice uses fragments on purpose. "
    "Most chapters have 0 to 4 real slips. When in doubt, leave it out.\n\n"
    "Fix each with the smallest change that makes the grammar point at the right noun: move the clause, add the missing "
    "subject, or split the sentence. Keep the voice, the words and the meaning.\n\n"
    "Output: a JSON array and nothing else. One object per slip: {\"original\": \"<the full sentence copied EXACTLY, "
    "character for character, including curly quotes and dashes>\", \"fixed\": \"<the corrected sentence>\"}. "
    "If there are none, output []."
)


def build_detect(part: str, chapter_title: str, pov: str, extra: str = "") -> str:
    more = f"\n\nThe author also wants: {extra.strip()}" if extra and extra.strip() else ""
    return (f"{DETECT_TASK}{more}\n\nCHAPTER: {chapter_title}" + (f"\nPOV character: {pov}" if pov else "")
            + f"\n\nCHAPTER TEXT:\n<<<\n{part}\n>>>")


def parse(reply: str, text: str) -> list[tuple[str, str]]:
    """Model reply -> [(original, fixed)], keeping only sentences that are really in the text once and fixes that
    stay close to the original (no rewrites that wander)."""
    m = re.search(r"\[.*\]", reply or "", re.S)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except Exception:
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        o = str(it.get("original", "")).strip().strip('"')
        f = str(it.get("fixed", "")).strip().strip('"')
        if len(o) < 12 or not f or o == f or text.count(o) != 1:
            continue
        lo, lf = len(o.split()), len(f.split())
        if lf > lo * 1.4 + 4 or lf < lo * 0.6 - 2:
            continue
        out.append((o, f))
    return out


def apply(text: str, pairs: list[tuple[str, str]]) -> str:
    for o, f in pairs:
        if text.count(o) == 1:
            text = text.replace(o, f)
    return text
