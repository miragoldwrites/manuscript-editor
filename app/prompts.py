"""Prompt builders. Prompts state the task, what it is, what it isn't, and the constraints."""
from __future__ import annotations

import re

HEAT_LEVELS = {
    1: ("Sweet", "Closed door. Attraction, longing and tension only. No on-page intimacy beyond hand-holding or a brief kiss."),
    2: ("Warm", "Kissing and physical affection on the page; anything further fades to black before it begins."),
    3: ("Sensual", "On-page intimacy written through sensation and emotion, with suggestive rather than graphic language. The door is open but the camera stays soft-focus."),
    4: ("Steamy", "Open door. Explicit sex on the page with frank, specific language, written as part of the story's emotional arc."),
    5: ("Scorching", "Fully explicit and extended. Graphic language, detailed physicality, and any kinks or dynamics the story bible allows."),
}

DEFAULT_AI_ISMS = [
    "ozone", "a testament to", "tapestry", "shivers down her spine", "shiver down his spine",
    "a breath she didn't know she was holding", "a breath he didn't know he was holding",
    "delve", "the air thick with", "something shifted", "in that moment", "eyes darkened",
    "padded across", "orbs", "ministrations", "core", "electricity coursed", "jolt of electricity",
    "a dance as old as time", "her heart hammered", "the weight of", "unspoken", "palpable",
    "it wasn't X — it was Y (contrast framing)", "barely above a whisper", "a smirk tugged",
    "let out a breath", "every fiber of", "searing", "claimed her mouth", "the world narrowed",
]

PASSES = {
    "line_edit": {
        "label": "Line edit",
        "kind": "rewrite",
        "task": (
            "Line edit the chapter below and return the full revised chapter.\n\n"
            "What this is: sentence-level revision for flow, clarity, rhythm, precise word choice and voice. "
            "Tighten flabby sentences, vary sentence openings and lengths, cut filler and repeated words or beats, "
            "remove AI-isms (list below), and fix any place where an event already shown in one POV is re-described "
            "again from the other POV (mirroring).\n\n"
            "What this is not: a rewrite of the plot. Do not add or remove scenes, change what happens, change the heat level, "
            "soften or censor content, change POV or tense, or add commentary."
        ),
    },
    "copy_edit": {
        "label": "Copy edit",
        "kind": "rewrite",
        "task": (
            "Copy edit the chapter below and return the full corrected chapter.\n\n"
            "What this is: corrections to grammar, spelling, punctuation, dialogue punctuation, capitalization, "
            "and consistency (names, tense slips, POV slips, repeated words in close proximity).\n\n"
            "What this is not: stylistic rewriting. Keep the author's sentences wherever they are correct. "
            "Change as little as possible. Do not change content or heat level, and do not add commentary."
        ),
    },
    "ai_isms": {
        "label": "Strip AI-isms",
        "kind": "rewrite",
        "task": (
            "Remove AI-isms from the chapter below and return the full chapter.\n\n"
            "What this is: find stock phrases and patterns typical of AI-generated prose (the list below, plus anything "
            "in the same family, plus 'not X, but Y' contrast framing, triplet lists, and summary sentences that explain "
            "an emotion the scene already showed) and replace each one with specific, concrete prose in the author's voice.\n\n"
            "What this is not: a general line edit. Leave every other sentence exactly as written."
        ),
    },
    "transitions": {
        "label": "Replace scene breaks with transitions",
        "kind": "rewrite",
        "task": (
            "Return the full chapter below with every in-chapter scene break (***, #, ---, or a jump in time or place "
            "marked only by white space) replaced by a short written transition that carries the reader across the "
            "jump in time or place.\n\n"
            "What this is not: a line edit. Change nothing else."
        ),
    },
    "dev_notes": {
        "label": "Developmental notes",
        "kind": "notes",
        "task": (
            "Write developmental editing notes on the chapter below. Do not rewrite the chapter.\n\n"
            "Cover, with specific references to passages:\n"
            "1. Structure and pacing: where the chapter drags or rushes; whether it opens and closes on strong beats.\n"
            "2. Character agency: whether the POV character drives events or only reacts.\n"
            "3. Continuity with the story bible and the previous chapter summary.\n"
            "4. Mirroring: events from one POV re-described in the other POV.\n"
            "5. Intimate scenes: whether each has a distinct emotional engine and location, and whether it moves the relationship.\n"
            "6. Consent framework (for dark romance): whether consent and boundaries are clear to the reader even when the characters' dynamic is dark.\n"
            "7. AI-ism patterns, with examples quoted from the text.\n"
            "8. Scene breaks inside the chapter that should become transitions.\n"
            "9. Chapters that need fleshing out: name the passages that are thin or summarized and would benefit from expansion "
            "(including steam), and say what each expansion should accomplish.\n\n"
            "Format: Markdown with a short overall assessment first, then the numbered sections, then a prioritized fix list."
        ),
    },
    "dramatize": {
        "label": "Dramatize (show, don't tell)",
        "kind": "rewrite",
        "grow": True,
        "task": (
            "Find every passage in the chapter below that summarizes action instead of showing it, and play each one out "
            "as a full scene. Return the full revised chapter.\n\n"
            "What to look for: fights, chases, escapes, ambushes, arguments, councils and plans told after the fact or in a "
            "few lines; montage summaries; and narrator lines that refuse to tell (\"I won't describe it\", \"I'm not going to "
            "go through all of it\", \"The rest of it I don't remember well\", \"I'll tell you that...\").\n\n"
            "What this is: turning each of those passages into moment-by-moment scene in the established POV and tense, with "
            "concrete action, sensory detail, dialogue where people would talk, and the POV character's reactions as it "
            "happens. Keep every outcome the summary gives (who wins, who is hurt, what is lost, how it ends) and make sure "
            "it still leads into the text that follows. Everything outside those passages stays word for word.\n\n"
            "What this is not: new plot events, new characters, a change to how anything turns out, a change to the heat "
            "level, or a rewrite of passages that are already shown on the page. A secret the narrator deliberately keeps "
            "for a later reveal stays kept. No scene breaks; use transitions."
        ),
    },
    "reported_talk": {
        "label": "Put reported talk into dialogue",
        "kind": "rewrite",
        "grow": "as_needed",
        "task": (
            "Find every place in the chapter below where the narration reports speech instead of letting the reader hear it, "
            "and put that talk on the page as dialogue. Return the full revised chapter.\n\n"
            "What to look for: \"they talked about the route\", \"she told him what had happened\", \"he heard two men arguing\", "
            "\"she explained the plan\", \"he swore under his breath\", \"she muttered something about the cold\".\n\n"
            "What this is: turning each of those into quoted lines, with a short beat between them where one helps. Usually 2 to 6 "
            "short lines replace a report; one line is enough for something overheard, sworn or said under the breath. Remove the "
            "sentence that reported it, so nothing is said twice. Keep each speaker's own way of talking, and keep every character "
            "to what they know at that point. Never put two quoted paragraphs by the same speaker back to back without a beat or a "
            "reply between them. A tag on a question says \"asked\", not \"said\".\n\n"
            "What this is not: new facts, plans, secrets, promises or people, or a change to how anything turns out. The lines carry "
            "only what the narration already says was talked about. Leave a report alone when it repeats something the reader already "
            "heard, skips routine talk (greetings, orders, small talk) on purpose, covers a long stretch of time, or hides something "
            "the narrator is keeping for later. Leave thoughts as thoughts. Everything else stays word for word. "
            "If nothing in it needs this, return the text unchanged."
        ),
    },
    "grammar": {
        "label": "Fix misplaced modifiers & question tags",
        "kind": "rewrite",
        "task": (
            "Fix misplaced or dangling modifiers, subjects buried far from their verbs, and questions tagged \"said\" "
            "instead of \"asked\" in the chapter below. Change only those sentences."
        ),
    },
    "intrusion": {
        "label": "Remove narrator intrusion",
        "kind": "rewrite",
        "task": (
            "Remove narrator intrusion from the chapter below and return the full revised chapter. Fix only sentences where "
            "the narrator steps outside the moment (hindsight, comments on the telling, memory framing, knowing asides, "
            "spoken control rules, a heroine listing her body's flaws). Every other sentence stays word for word."
        ),
    },
    "expand": {
        "label": "Expand chapter (stay in the scene)",
        "kind": "rewrite",
        "grow": True,
        "task": (
            "Expand the chapter below by deepening the scenes it already has. Return the full revised chapter.\n\n"
            "Hard boundaries (never cross them):\n"
            "- Open on the chapter's existing first line and end on its existing last line.\n"
            "- No new plot events, decisions, revelations, characters, locations or time jumps. Nothing from the previous "
            "chapter is repeated, nothing from the next chapter is pulled in, and nothing is resolved early.\n"
            "- Every existing beat, line of dialogue and fact stays, in the same order, with the same outcome.\n\n"
            "What you may add, inside the beats already there: sensory grounding in the place the scene happens; the POV "
            "character's thoughts, reactions and body in the moment; the in-between beats of a conversation (a pause, what "
            "someone almost says, what they do with their hands); physical business; and smoother transitions from one "
            "beat to the next. Small new lines of dialogue are allowed only if they say what the scene already implies.\n\n"
            "Keep the POV, tense, voice and heat level. No scene breaks. No narrator commentary from outside the moment."
        ),
    },
    "custom": {
        "label": "My own instructions only",
        "kind": "rewrite",
        "task": "Apply the following instruction to the chapter below and return the full revised chapter.\n\nInstruction: {instruction}",
    },
}

OUTPUT_RULES_REWRITE = (
    "Output rules: return only the chapter prose. No chapter heading, no preamble, no notes, no Markdown, "
    "no quotation marks around the whole text. Separate paragraphs with a blank line. Return the entire chapter, not an excerpt."
)


def bible_block(bible: dict, ai_isms: list[str]) -> str:
    parts = []
    def add(label, key):
        v = (bible.get(key) or "").strip()
        if v:
            parts.append(f"{label}: {v}")
    add("Book", "title")
    add("Series", "series")
    add("Genre", "genre")
    add("POV style", "pov_style")
    add("Tense", "tense")
    ceiling = int(bible.get("heat_ceiling") or 5)
    parts.append(f"Heat ceiling for this book: {ceiling} ({HEAT_LEVELS[ceiling][0]}) — {HEAT_LEVELS[ceiling][1]}")
    add("Hard limits (never write these)", "hard_limits")
    add("Kinks and dynamics allowed", "allowed")
    add("Characters", "characters")
    add("Voice and style rules", "style")
    add("Other notes", "notes")
    words = [w for w in ai_isms if w.strip()]
    if words:
        parts.append("AI-isms to avoid: " + "; ".join(words))
    return "STORY BIBLE\n" + "\n".join(parts)


NARRATIVE_STANCE = (
    "NARRATIVE STANCE (applies to everything you write): tell every scene from inside the moment. The narrator knows only "
    "what they know at that point in the story. Never foreshadow from the future (\"I found out later,\" \"for the rest of my "
    "life,\" \"I didn't know it then,\" \"I've thought about it since\"). Never comment on the telling (\"I want to be honest,\" "
    "\"I want that on the record,\" \"I won't describe it,\" \"I don't know how else to say it,\" \"that's what I remember\"). "
    "No knowing asides (\"Of course she did,\" \"I'll give him that\") and no \"I'm not proud of it.\" Show who is in control "
    "through action, never through spoken rules about who may move or touch. An older heroine sees her body as specific, "
    "sensual and hers, never as a list of flaws. Characters may say these things in dialogue; the narrator may not."
)


def system_prompt(bible: dict, ai_isms: list[str]) -> str:
    return (
        "This is a professional fiction editing task for an author working on their own manuscript. "
        "The output goes straight into the manuscript, so it must match the author's voice, POV and tense exactly.\n\n"
        + bible_block(bible, ai_isms) + "\n\n" + NARRATIVE_STANCE
    )


def context_block(chapter: dict, prev_summary: str) -> str:
    out = [f"CHAPTER: {chapter.get('title', '')}"]
    if chapter.get("pov"):
        out.append(f"POV character: {chapter['pov']}")
    if prev_summary:
        out.append(f"PREVIOUS CHAPTER SUMMARY: {prev_summary}")
    return "\n".join(out)


def target_words_from(instruction: str) -> int:
    """'expand to 3,000 words' / 'target 3000' -> 3000 (0 if none)."""
    m = re.search(r"(\d{1,2},\d{3}|\d{3,5})\s*(?:words?|w\b)", instruction or "", re.I) or \
        re.search(r"(?:to|target|about|around)\s+(\d{1,2},\d{3}|\d{3,5})\b", instruction or "", re.I)
    return int(m.group(1).replace(",", "")) if m else 0


def build_pass(pass_id: str, bible, ai_isms, chapter, text, prev_summary, instruction="", next_head=""):
    p = PASSES[pass_id]
    task = p["task"].replace("{instruction}", instruction or "")
    user = f"{task}\n\n{context_block(chapter, prev_summary)}\n\n"
    if pass_id == "expand" and next_head.strip():
        user += ("THE NEXT CHAPTER OPENS WITH (a wall: none of this happens in this chapter; stop before it):\n<<<\n"
                 f"{next_head.strip()}\n>>>\n\n")
    if instruction and instruction.strip() and pass_id != "custom":
        user += f"Author's instructions for this pass (follow them): {instruction.strip()}\n\n"
    if p["kind"] == "rewrite":
        target = target_words_from(instruction) if pass_id == "expand" else 0
        user += length_rule(_wc(text), grow=p.get("grow") or False, target=target) + "\n\n" + OUTPUT_RULES_REWRITE + "\n\n"
    user += f"CHAPTER TEXT:\n<<<\n{text}\n>>>"
    return system_prompt(bible, ai_isms), user


def build_steam(mode, bible, ai_isms, chapter, text, prev_summary, heat, direction,
                selection="", before="", after="", target_words=0):
    ceiling = int(bible.get("heat_ceiling") or 5)
    heat = max(1, min(int(heat), ceiling))
    name, desc = HEAT_LEVELS[heat]
    heat_line = f"Target heat level: {heat} ({name}) — {desc}"
    craft = (
        "Craft requirements: stay in the established POV and tense; keep every character in voice; ground the scene in the "
        "specific location and give it its own emotional engine (what this moment changes between them); keep consent and "
        "boundaries clear to the reader; use concrete sensory detail rather than stock phrases; avoid every AI-ism in the "
        "story bible; do not contradict events before or after; never write anything on the hard-limits list."
    )
    length = f"Aim for roughly {target_words} words." if target_words else ""
    dir_line = f"Author's direction: {direction.strip()}" if direction and direction.strip() else ""

    if mode == "expand":
        task = (
            "Rewrite and expand the SELECTED PASSAGE into a fuller, more sensual scene.\n\n"
            "What this is: deepening the passage — more sensation, interiority, dialogue and physical detail — at the target heat level.\n"
            "What this is not: a new plot event. Keep what happens in the passage; make it land harder."
        )
        user = (
            f"{task}\n\n{heat_line}\n{dir_line}\n{length}\n\n{craft}\n\n{context_block(chapter, prev_summary)}\n\n"
            f"TEXT BEFORE THE PASSAGE (for continuity, do not repeat):\n<<<\n{_tail(before)}\n>>>\n\n"
            f"SELECTED PASSAGE:\n<<<\n{selection}\n>>>\n\n"
            f"TEXT AFTER THE PASSAGE (the new passage must lead into this, do not repeat):\n<<<\n{_head(after)}\n>>>\n\n"
            "Output rules: return only the replacement passage prose. No preamble, notes or Markdown. Separate paragraphs with a blank line."
        )
    elif mode == "insert":
        task = (
            "Write a new passage to be inserted at the INSERTION POINT, between the text before and the text after.\n\n"
            "What this is: a new intimate or high-tension beat at the target heat level that grows out of the moment before "
            "and flows into the moment after.\n"
            "What this is not: a summary or a scene that changes later events."
        )
        user = (
            f"{task}\n\n{heat_line}\n{dir_line}\n{length}\n\n{craft}\n\n{context_block(chapter, prev_summary)}\n\n"
            f"TEXT BEFORE THE INSERTION POINT:\n<<<\n{_tail(before)}\n>>>\n\n"
            f"TEXT AFTER THE INSERTION POINT:\n<<<\n{_head(after)}\n>>>\n\n"
            "Output rules: return only the new passage prose. No preamble, notes or Markdown. Separate paragraphs with a blank line."
        )
    else:  # whole chapter
        task = (
            "Raise the heat across the whole chapter and return the full revised chapter.\n\n"
            "What this is: expanding existing intimate and charged moments — and fleshing out passages that summarize them — "
            "to the target heat level, with more tension, sensation and interiority.\n"
            "What this is not: new plot events, new characters, or changes to how the chapter begins and ends."
        )
        user = (
            f"{task}\n\n{heat_line}\n{dir_line}\n\n{craft}\n\n{context_block(chapter, prev_summary)}\n\n"
            f"{length_rule(_wc(text), grow=True, target=target_words)}\n\n"
            f"{OUTPUT_RULES_REWRITE}\n\nCHAPTER TEXT:\n<<<\n{text}\n>>>"
        )
    return system_prompt(bible, ai_isms), user


def build_summary(bible, ai_isms, chapter, text):
    user = (
        "Summarize the chapter below in 120–180 words for continuity tracking.\n\n"
        "Include: what happens, in order; where it happens; each POV character's emotional state and goal at the end; "
        "relationship status between the leads; any open threads, promises or objects that matter later; heat level reached.\n"
        "Not included: evaluation of the writing.\n\n"
        "Output rules: plain prose, one paragraph, no heading.\n\n"
        f"{context_block(chapter, '')}\n\nCHAPTER TEXT:\n<<<\n{text}\n>>>"
    )
    return system_prompt(bible, ai_isms), user


def _tail(s: str, n: int = 6000) -> str:
    return s[-n:] if len(s) > n else s


def _head(s: str, n: int = 3000) -> str:
    return s[:n] if len(s) > n else s


def _wc(t: str) -> int:
    import re
    return len(re.findall(r"\b[\w'’-]+\b", t))


def length_rule(words: int, grow: bool | str, target: int = 0, unit: str = "chapter") -> str:
    if grow == "as_needed" and not target:
        return (f"Length: the original {unit} is about {words} words. Let the revised {unit} grow only where this pass adds "
                f"something; never pad it to reach a length. Do not summarize, skip or cut scenes, dialogue or the ending.")
    if grow:
        want = max(int(target or 0), int(round(words * 1.25 / 50.0)) * 50, words + 150)
        return (f"Length: the original {unit} is about {words} words. The revised {unit} must be LONGER — at least {want} words. "
                f"Expand; never summarize, skip or cut a scene or a line of dialogue that matters.")
    return (f"Length: the original {unit} is about {words} words. Keep the revised {unit} close to that length (within about 10%). "
            f"Do not summarize, skip or cut scenes, dialogue or the ending.")


def _part_task_and_rules(task, bible, instruction, steam):
    """The task wording for one part of a chapter (scene-by-scene mode)."""
    if task == "steam":
        ceiling = int(bible.get("heat_ceiling") or 5)
        heat = max(1, min(int(steam.get("heat", 4)), ceiling))
        name, desc = HEAT_LEVELS[heat]
        direction = (steam.get("direction") or "").strip()
        t = ("Raise the heat in this part of the chapter and return the full revised part.\n\n"
             "What this is: expanding the intimate and charged moments in this part — and fleshing out lines that only summarize them — "
             "to the target heat level, with more tension, sensation, dialogue and interiority.\n"
             "What this is not: new plot events, new characters, or changing what happens.\n\n"
             f"Target heat level: {heat} ({name}) — {desc}\n"
             + (f"Author's direction: {direction}\n" if direction else "")
             + "\nCraft requirements: stay in the established POV and tense; keep every character in voice; keep consent clear; "
               "use concrete sensory detail rather than stock phrases; avoid every AI-ism in the story bible; never write anything on the hard-limits list.")
        return t, True
    p = PASSES[task]
    t = p["task"].replace("{instruction}", instruction or "")
    t = t.replace("the chapter below", "this part of the chapter").replace("full revised chapter", "full revised part") \
         .replace("full corrected chapter", "full corrected part").replace("the full chapter", "the full part")
    if instruction and instruction.strip() and task != "custom":
        t += f"\n\nAuthor's instructions for this pass (follow them): {instruction.strip()}"
    return t, p.get("grow") or False


def build_part(task, bible, ai_isms, chapter, prev_summary, part, before, after, i, n,
               instruction="", steam=None):
    task_text, grow = _part_task_and_rules(task, bible, instruction, steam or {})
    target = 0
    if grow and steam and steam.get("target_words"):
        target = int(int(steam["target_words"]) / n)
    user = (
        f"{task_text}\n\n{context_block(chapter, prev_summary)}\n\n"
        f"This is part {i} of {n} of the chapter. Work only on PART TEXT. The text before it is already final and the text "
        f"after it will be handled separately: use both only for continuity, and never repeat or rewrite them.\n\n"
        + (f"TEXT BEFORE THIS PART:\n<<<\n{_tail(before, 2400)}\n>>>\n\n" if before.strip() else "")
        + (f"TEXT AFTER THIS PART:\n<<<\n{_head(after, 1000)}\n>>>\n\n" if after.strip() else "")
        + f"{length_rule(_wc(part), grow=grow, target=target, unit='part')}\n\n"
        "Output rules: return only the revised prose of this part. No heading, labels, preamble, notes or Markdown. "
        "Separate paragraphs with a blank line.\n\n"
        f"PART TEXT:\n<<<\n{part}\n>>>"
    )
    return system_prompt(bible, ai_isms), user


# Phrases flagged in review when a model adds them (on top of the author's own AI-ism list)
FLAG_PHRASES = [
    "i found out later", "i learned later", "for the rest of my life", "i want to be honest", "on the record",
    "i'm not proud of", "of course she did", "of course he did", "i'll give him that", "i'll give her that",
    "i don't know how else to say", "didn't have a name for", "unless i tell you", "i'll never forget",
    "shivers down", "shiver down", "shiver up", "down my spine", "down her spine", "down his spine",
    "barely above a whisper", "electrified", "electricity", "tidal wave", "crashing on shore",
    "every fiber", "every cell", "world narrowed", "world narrowing", "a testament to", "tapestry",
    "ozone", "palpable", "ministrations", "orbs", "searing", "molten", "primal", "like a drum",
    "two wild", "a dance as old as time", "breath she didn't know", "breath i didn't know",
    "the air was thick", "hung in the air", "eyes darkened", "a smirk tugged", "unspoken",
    "consume me whole", "consume us", "like ice picks", "sent sparks", "like fireworks",
]
