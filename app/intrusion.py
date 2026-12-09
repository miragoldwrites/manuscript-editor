"""Narrator intrusion: find the sentences where a first-person narrator steps outside the moment
("I found out later", "I want to be honest", "I remember...", "Of course she did") so the Remove
Narrator Intrusion pass can rewrite only those, one paragraph at a time.

Detection is plain pattern matching (no model), so it is fast, free and repeatable. Dialogue is skipped:
characters may say these things out loud; the narrator may not.
"""
from __future__ import annotations

import re

KINDS: dict[str, list[str]] = {
    "hindsight": [
        r"\b(later|afterward|afterwards),? I (learned|found out|realized|understood|knew|found)\b",
        r"\bI (would )?(learn|find out|realize|understand)(ed)? (later|afterward|years later|much later)\b",
        r"\bI found out later\b", r"\bit turned out\b", r"\bas it turned out\b",
        r"\bI didn'?t know (it )?(then|yet|at the time)\b", r"\bI know (that )?now\b",
        r"\bfor the rest of (my|his|her|our) li(fe|ves)\b", r"\buntil the day I die\b", r"\buntil I die\b",
        r"\bas long as I live\b", r"\bon my deathbed\b", r"\bto this day\b", r"(^|[.!?]\s+)Looking back\b|\blooking back (now|on it|on that)\b", r"\bin hindsight\b",
        r"\bI'?ll never forget\b", r"\bI will (always )?remember\b",
        r"\bI'?ve (thought|wondered) about (it|that|this)( a great deal| a lot| every day)? since\b",
        r"\bI still (think|dream|wonder) about\b", r"\bI didn'?t have a (name|word) for\b",
        r"\bLater,? I found the (name|word)\b", r"\bI'?ve never told\b",
    ],
    "telling": [
        r"\bI want to (be honest|be fair|be clear|say (that|this|it) plainly|establish|put that down|describe)\b",
        r"\bI want (credit|that on the record|it on the record)\b", r"\bon the record\b",
        r"\b(I'?ll|I will|let me) be honest\b", r"\bif I'?m honest\b", r"\bto be honest\b",
        r"\bI('?m| am) not (going to|gonna) (tell|describe|go through|lay it|pretend|defend)\b",
        r"\bI won'?t (tell (you|it|all)|describe|go into|lie)\b",
        r"\bI'?ll tell (you )?(that|this|the truth|you what|you how|it once|the shape)\b",
        r"\bI'?ll (admit|say) (it|that|this)( for (him|her))?\b", r"\bI('?ll| will) give (him|her|them) that\b",
        r"\bI should explain\b", r"\blet me tell you\b", r"\bhere'?s the thing\b",
        r"\bI don'?t know how else to (say|put|describe)\b", r"\bthe only way I can (say|put|describe)\b",
        r"\bI'?m not proud of\b", r"\bI('?d| would) like to (say|tell you|think)\b", r"\bI'?d be lying if\b",
        r"\bnobody (else )?knows\b", r"\bI don'?t know why I'?m telling you\b",
    ],
    "memory": [
        r"\b(that'?s|this is|it'?s|it was) (the thing|what|the part|the moment) I remember\b",
        r"\bwhat I remember (most|is|about)\b", r"^\s*I remember\b", r"[.!?]\s+I remember\b",
        r"\bI don'?t remember (much|most|any|all|the rest|the drive|walking|getting)\b",
        r"\bthe rest (of it )?I don'?t remember\b",
    ],
    "aside": [
        r"(^|[.!?]\s+)Of course (s?he|they|it|I|you|he|she) (did|was|were|would|had|could|does|is)\b",
    ],
    "control": [
        r"\byou don'?t (move|touch|come|speak|do anything)\b[^.]{0,50}\bunless I\b",
        r"\bunless I (tell|say)\b", r"\bif I say stop\b", r"\bthis time I decide\b",
    ],
    "body": [
        r"\b(my|her) (breasts?|belly|stomach|skin|arms|thighs|chin|neck)\b[^.]{0,40}\b(sagg(ing|ed|y)|droop(ing|y)|wrinkl\w*|flabby|crepey)\b",
        r"\b(crepey|flabby|droop(ing|y)|cellulite|varicose|spider veins|liver spots|turkey neck)\b",
        r"\blost the argument with gravity\b", r"\b(fifty|sixty|seventy)-\w+-year-old (woman'?s )?body\b",
        r"\bnot where (they|it) (was|were) at (thirty|twenty|forty)\b",
    ],
}
_COMPILED = [(k, re.compile(p, re.I | re.M)) for k, pats in KINDS.items() for p in pats]

LABELS = {"hindsight": "hindsight / flash-forward", "telling": "comment on the telling", "memory": "memory framing",
          "aside": "knowing aside", "control": "spoken control rule", "body": "body self-criticism"}

_SENT = re.compile(r"[^.!?…]+(?:[.!?…]+[\"”’)]*|$)")
_OPEN, _CLOSE = "\"“", "\"”"


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def _in_dialogue(par: str, pos: int) -> bool:
    """True if position pos sits inside quotation marks."""
    inside = False
    for ch in par[:pos]:
        if ch == "“":
            inside = True
        elif ch == "”":
            inside = False
        elif ch == '"':
            inside = not inside
    return inside


_INTIMATE = re.compile(
    r"\b(kiss\w*|naked|undress\w*|nipples?|breasts?|thighs?|cock|clit\w*|pussy|cunt|moan\w*|thrust\w*|"
    r"orgasm\w*|came apart|inside (me|her|him)|between (my|her) (legs|thighs)|bed|sheets|mattress|unzip\w*|"
    r"his mouth on|her mouth on|my mouth on|hips (rolled|rocked|moved|ground)|grind\w*|aroused|arousal|wet for)\b",
    re.I,
)


def _intimate(paras: list[str], i: int, reach: int = 3) -> bool:
    """True if paragraph i sits in or near an intimate or sexual moment. Control rules are only an intrusion there;
    house rules, orders, terms and threats elsewhere are plot."""
    window = " ".join(paras[max(0, i - reach):i + reach + 1])
    return len(_INTIMATE.findall(window)) >= 2


def find(text: str) -> dict[int, list[tuple[str, str]]]:
    """Map paragraph index -> [(sentence, kind)] for lines that step outside the moment.
    Narrator lines only, except spoken control rules, which are dialogue by nature."""
    out: dict[int, list[tuple[str, str]]] = {}
    paras = split_paragraphs(text)
    for i, par in enumerate(paras):
        for m in _SENT.finditer(par):
            s = m.group(0).strip()
            if not s:
                continue
            start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
            spoken = _in_dialogue(par, start + 1) or s[:1] in _OPEN
            for kind, rx in _COMPILED:
                if (kind == "control") != spoken and kind == "control":
                    continue  # control rules only count when spoken
                if spoken and kind != "control":
                    continue  # characters may say anything else out loud
                if rx.search(s):
                    if kind == "control" and not _intimate(paras, i):
                        break  # orders and rules outside an intimate scene are plot, not intrusion
                    out.setdefault(i, []).append((s, kind))
                    break
    return out


FIX_TASK = (
    "One paragraph of a first-person chapter is below, with the paragraphs around it for context. The narrator steps "
    "outside the moment in the FLAGGED lines: commenting on the telling, flashing forward to what they learned later, "
    "framing the scene as a memory, making a knowing aside, a character reciting rules about who may move or touch, "
    "or a heroine listing her body's flaws. Fix ONLY the flagged lines and return the full paragraph.\n\n"
    "How to fix each flagged line:\n"
    "- If it adds nothing, delete it, and make the sentences around it join smoothly.\n"
    "- If it carries information the reader needs, rewrite it so the character learns, sees or feels it in the moment. "
    "\"I found out later she'd been keeping copies\" becomes \"She'd been keeping copies.\"\n"
    "- \"I remember X. I remember Y.\" becomes the moment itself: \"X. Then Y.\"\n"
    "- A feeling the narrator 'had no name for' and named 'later': name it now, or show it in the body.\n"
    "- Spoken rules about who may move or touch: replace with an action that shows who is in charge.\n"
    "- A heroine describing her own body as flawed: make it specific, sensual and hers.\n"
    "- A secret the narrator keeps for a later reveal stays kept; drop only the announcement that something is withheld.\n\n"
    "Never delete or change a sentence that is not flagged, even if it seems related. Keep every plot fact, name, number "
    "and line of dialogue. If a flagged line also carries story information, keep the information and remove only the "
    "framing. If you are not sure a flagged line is really an intrusion, return the paragraph unchanged. "
    "Every sentence that is not flagged stays exactly as written, word for word. Keep the POV, tense and voice. "
    "Do not add any new line of the kinds above. If the whole paragraph should go, return only the word [[DELETE]].\n\n"
    "Output rules: return only the revised paragraph. No preamble, no notes, no quotation marks around it."
)


def build_fix(paras: list[str], i: int, flagged: list[tuple[str, str]], chapter_title: str, pov: str) -> str:
    before = "\n\n".join(paras[max(0, i - 2):i])
    after = "\n\n".join(paras[i + 1:i + 3])
    lines = "\n".join(f"- ({LABELS[k]}) {s}" for s, k in flagged)
    return (
        f"{FIX_TASK}\n\nCHAPTER: {chapter_title}" + (f"\nPOV character: {pov}" if pov else "") + "\n\n"
        + (f"TEXT BEFORE (context only, do not return):\n<<<\n{before}\n>>>\n\n" if before else "")
        + f"FLAGGED LINES:\n{lines}\n\nPARAGRAPH TO FIX:\n<<<\n{paras[i]}\n>>>\n\n"
        + (f"TEXT AFTER (context only, do not return):\n<<<\n{after}\n>>>" if after else "")
    )


# ---------------- detection by meaning (model) ----------------

DETECT_TASK = (
    "Read the first-person chapter below and list every sentence where the NARRATOR steps outside the moment the scene "
    "is happening in. Judge by meaning, not wording; these come in endless phrasings. The kinds:\n"
    "- hindsight: the narrator knows or hints at something they only learned or felt later, or speaks from after the "
    "story (\"Years afterward I'd understand...\", \"It was the last ordinary morning\", \"Looking back,\" \"I didn't know "
    "then that...\", \"I'd think about that night for years\").\n"
    "- telling: the narrator comments on the act of telling or asks the reader for credit, trust or sympathy (\"I'll say "
    "this much for him\", \"I won't pretend\", \"I need you to understand\", \"Let me be clear\", \"I'm skipping the rest\", "
    "\"Some of it is mine\", \"I won't dress it up\").\n"
    "- memory: the scene is framed as being remembered instead of happening (\"What stays with me is...\", \"It comes "
    "back in pieces\", \"I can still see...\").\n"
    "- aside: a knowing, wry aside to the reader that pulls out of the scene (\"Naturally.\", \"Typical.\", \"Of course.\").\n"
    "- control: during an intimate or sexual moment only, a character recites rules about who may move, touch or stop "
    "(\"You don't move unless I tell you\", \"If I say stop\"). Orders, house rules, terms, threats and negotiations "
    "anywhere else are plot: never list them.\n"
    "- body: a heroine catalogs her own body's flaws.\n\n"
    "Do NOT list: dialogue (anything inside quotation marks, except spoken control rules); ordinary time jumps that move "
    "the story forward (\"Three days later, the engine failed.\"); backstory the narrator knew at the time; a character's "
    "thoughts in the moment; plain past-tense reports of what happened or was felt in the scene (\"I cried a little.\", "
    "\"She told me.\", \"I hadn't laughed like that in years.\", \"I figured wrong.\"); voice and attitude in the moment "
    "(\"I'm a cat. Cats are not nice.\"); lists, notes, rules or letters a character writes on the page. When in doubt, "
    "leave it out: a missed line costs little, a false one makes the author's prose worse.\n\n"
    "Output: a JSON array and nothing else. One object per sentence: {\"quote\": \"<the sentence copied EXACTLY, "
    "character for character>\", \"kind\": \"hindsight|telling|memory|aside|control|body\"}. If there are none, output []."
)


def build_detect(part: str, chapter_title: str, pov: str, extra: str = "") -> str:
    more = f"\n\nThe author also wants these caught (and anything that means the same): {extra.strip()}" if extra and extra.strip() else ""
    return (f"{DETECT_TASK}{more}\n\nCHAPTER: {chapter_title}" + (f"\nPOV character: {pov}" if pov else "")
            + f"\n\nCHAPTER TEXT:\n<<<\n{part}\n>>>")


def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("…", "...")
    return re.sub(r"\s+", " ", s).strip().lower()


def parse_detect(reply: str, paras: list[str]) -> dict[int, list[tuple[str, str]]]:
    """Turn the model's JSON list into paragraph hits, keeping only quotes that really are in the text."""
    m = re.search(r"\[.*\]", reply or "", re.S)
    if not m:
        return {}
    import json
    try:
        items = json.loads(m.group(0))
    except Exception:
        return {}
    normp = [_norm(p) for p in paras]
    out: dict[int, list[tuple[str, str]]] = {}
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        q, kind = str(it.get("quote", "")).strip(), str(it.get("kind", "telling")).strip().lower()
        if kind not in LABELS:
            kind = "telling"
        nq = _norm(q)
        if len(nq) < 6:
            continue
        for i, np_ in enumerate(normp):
            pos = np_.find(nq)
            if pos < 0 and len(nq) > 40:  # models sometimes trim punctuation at the end
                pos = np_.find(nq[:40])
            if pos >= 0:
                if kind != "control" and _in_dialogue(_norm(paras[i]), pos + 1):
                    break  # characters may say anything out loud
                if kind == "control" and not _intimate(paras, i):
                    break  # rules outside an intimate scene are plot
                out.setdefault(i, []).append((q, kind))
                break
    return out


def merge(a: dict, b: dict) -> dict[int, list[tuple[str, str]]]:
    out = {i: list(v) for i, v in a.items()}
    for i, v in b.items():
        have = [_norm(s) for s, _ in out.get(i, [])]
        for s, k in v:
            ns = _norm(s)
            if not any(ns in h or h in ns for h in have):
                out.setdefault(i, []).append((s, k))
    return dict(sorted(out.items()))


def detect_parts(paras: list[str], max_words: int = 2500) -> list[str]:
    parts, cur, n = [], [], 0
    for p in paras:
        cur.append(p); n += len(p.split())
        if n >= max_words:
            parts.append("\n\n".join(cur)); cur, n = [], 0
    if cur:
        parts.append("\n\n".join(cur))
    return parts
