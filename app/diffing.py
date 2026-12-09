"""Paragraph-level diff with word-level detail, and selective apply."""
from __future__ import annotations

import difflib
import re

TOKEN = re.compile(r"\s+|[\w'’]+|[^\w\s]")


def _paras(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def word_ops(a: str, b: str):
    ta, tb = TOKEN.findall(a), TOKEN.findall(b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    if sm.ratio() < 0.5:
        # mostly rewritten: show the old passage, then the new one, rather than a confetti of edits
        return [["-", a], ["=", "\n\n"], ["+", b]]
    raw = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        raw.append((tag, "".join(ta[i1:i2]), "".join(tb[j1:j2])))
    # Merge runs of changes separated only by spaces or a tiny word, so a swapped phrase reads as
    # one strike-through followed by one insertion instead of alternating word confetti.
    merged = []
    for tag, old, new in raw:
        if merged and merged[-1][0] == "chg" and (tag != "equal" or (len(old) <= 4 and old.strip().isalpha() or not old.strip())):
            if tag == "equal":
                merged[-1][1] += old
                merged[-1][2] += new
            else:
                merged[-1][1] += old
                merged[-1][2] += new
        elif tag == "equal":
            merged.append(["eq", old, new])
        else:
            merged.append(["chg", old, new])
    # a tiny "equal" absorbed at the very end of a change belongs outside it again
    ops = []
    for kind, old, new in merged:
        if kind == "eq":
            ops.append(["=", old])
            continue
        k = 0  # shared ending (e.g. an absorbed " a ") goes back to unchanged text
        while k < min(len(old), len(new)) and old[-1 - k] == new[-1 - k]:
            k += 1
        while k and not old[len(old) - k].isspace():  # only split at a space, never inside a word
            k -= 1
        tail = old[len(old) - k:] if k else ""
        old, new = old[: len(old) - k], new[: len(new) - k]
        if old:
            ops.append(["-", old])
        if new:
            ops.append(["+", new])
        if tail:
            ops.append(["=", tail])
    return ops
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            ops.append(["=", "".join(ta[i1:i2])])
        else:
            if i2 > i1:
                ops.append(["-", "".join(ta[i1:i2])])
            if j2 > j1:
                ops.append(["+", "".join(tb[j1:j2])])
    return ops


def compute_hunks(base: str, proposed: str):
    a, b = _paras(base), _paras(proposed)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    hunks = []
    def add(tag, old, new):
        h = {"id": len(hunks), "type": tag, "old": old, "new": new}
        if tag == "replace":
            h["words"] = word_ops("\n\n".join(old), "\n\n".join(new))
        hunks.append(h)

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        old, new = a[i1:i2], b[j1:j2]
        if tag == "replace" and len(old) == len(new):
            # one reviewable change per paragraph
            for o, n in zip(old, new):
                add("replace", [o], [n])
        elif tag == "replace" and min(len(old), len(new)) > 1:
            k = min(len(old), len(new))
            for o, n in zip(old[: k - 1], new[: k - 1]):
                add("replace", [o], [n])
            add("replace", old[k - 1:], new[k - 1:])
        else:
            add(tag, old, new)
    stats = {
        "changed": sum(1 for h in hunks if h["type"] != "equal"),
        "old_words": len(re.findall(r"[\w'’]+", base)),
        "new_words": len(re.findall(r"[\w'’]+", proposed)),
    }
    return hunks, stats


def apply_hunks(base: str, proposed: str, accepted: set[int]) -> str:
    hunks, _ = compute_hunks(base, proposed)
    out = []
    for h in hunks:
        if h["type"] == "equal" or h["id"] not in accepted:
            out.extend(h["old"])
        else:
            out.extend(h["new"])
    return "\n\n".join(out)
