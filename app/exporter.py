"""Export a project to .docx (manuscript format), .md or .txt."""
from __future__ import annotations

import io
import re

from docx import Document
from docx.enum.text import WD_BREAK, WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

SCENE_BREAK = re.compile(r"^\s*([*#~•]\s*){1,5}$|^\s*-{3,}\s*$")


def _heading_text(ch: dict) -> str:
    title = ch.get("title", "").strip()
    pov = (ch.get("pov") or "").strip()
    if pov and pov.lower() not in title.lower():
        return f"{title} — {pov}"
    return title


def to_docx(project: dict, chapters: list[tuple[dict, str]]) -> bytes:
    doc = Document()
    for section in doc.sections:
        section.top_margin = section.bottom_margin = Inches(1)
        section.left_margin = section.right_margin = Inches(1)

    normal = doc.styles["Normal"]
    normal.font.name = "Georgia"
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Georgia")
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)

    h = doc.styles["Heading 1"]
    h.font.name = "Georgia"
    h.font.size = Pt(16)
    h.font.bold = True
    h.font.color.rgb = None
    if h.element.rPr is not None and h.element.rPr.rFonts is not None:
        rf = h.element.rPr.rFonts
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rf.get(qn(attr)) is not None:
                del rf.attrib[qn(attr)]
        rf.set(qn("w:ascii"), "Georgia")
        rf.set(qn("w:hAnsi"), "Georgia")
    h.paragraph_format.space_after = Pt(24)
    h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for idx, (ch, text) in enumerate(chapters):
        heading = doc.add_heading(_heading_text(ch), level=1)
        for run in heading.runs:
            run.font.name = "Georgia"
            run.font.color.rgb = None
        first = True
        for para in [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]:
            if SCENE_BREAK.match(para):
                p = doc.add_paragraph("* * *")
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                first = True
                continue
            p = doc.add_paragraph(para)
            p.paragraph_format.first_line_indent = Inches(0) if first else Inches(0.5)
            first = False
        if idx < len(chapters) - 1:
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def to_markdown(project: dict, chapters) -> str:
    out = [f"# {project['bible'].get('title') or project['name']}", ""]
    for ch, text in chapters:
        out += [f"## {_heading_text(ch)}", "", text.strip(), ""]
    return "\n".join(out)


def to_text(project: dict, chapters) -> str:
    out = []
    for ch, text in chapters:
        out += [_heading_text(ch).upper(), "", text.strip(), "", ""]
    return "\n".join(out)
