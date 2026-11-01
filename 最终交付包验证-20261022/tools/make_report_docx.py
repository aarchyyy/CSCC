#!/usr/bin/env python3
"""Convert the P2 report Markdown to a clean DOCX for PDF export."""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


def clean(text: str) -> str:
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"\$([^$]*)\$", r"\1", text)
    return text.strip()


def set_font(run, size=10.5, bold=False, mono=False, color=None):
    run.font.name = "Menlo" if mono else "Helvetica"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "PingFang SC")
    run.font.size = Pt(size)
    run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_para(doc, text, size=10.5, bold=False, align=None, mono=False, color=None,
             space_before=0, space_after=4):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    run = p.add_run(text)
    set_font(run, size=size, bold=bold, mono=mono, color=color)
    return p


def add_table(doc, rows):
    cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for ri, row in enumerate(rows):
        for ci in range(cols):
            cell = table.cell(ri, ci)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            run = p.add_run(clean(row[ci]) if ci < len(row) else "")
            set_font(run, size=8.5, bold=(ri == 0))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def main(src: Path, dst: Path):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Helvetica"
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "PingFang SC")
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(4)

    lines = src.read_text(encoding="utf-8").splitlines()
    i = 0
    in_code = False
    code = []
    first_title = True
    while i < len(lines):
        raw = lines[i].rstrip()
        line = raw.strip()
        if line.startswith("```"):
            if in_code:
                add_para(doc, "\n".join(code), size=8.5, mono=True,
                         color=RGBColor(0x33, 0x33, 0x33), space_after=6)
                code = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code.append(raw)
            i += 1
            continue
        if not line:
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for row in block:
                cells = [c.strip() for c in row.strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    continue
                rows.append(cells)
            if rows:
                add_table(doc, rows)
            continue
        if line.startswith("# "):
            text = clean(line[2:])
            if first_title:
                add_para(doc, text, size=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                         space_before=12, space_after=10)
                first_title = False
            else:
                add_para(doc, text, size=14, bold=True, space_before=10, space_after=5)
        elif line.startswith("## "):
            add_para(doc, clean(line[3:]), size=13, bold=True, space_before=10, space_after=5)
        elif line.startswith("### "):
            add_para(doc, clean(line[4:]), size=11.5, bold=True, space_before=7, space_after=3)
        elif line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(clean(line[2:]))
            set_font(run, size=10.5)
        elif re.match(r"^\d+\.\s+", line):
            p = doc.add_paragraph(style="List Number")
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(clean(re.sub(r"^\d+\.\s+", "", line)))
            set_font(run, size=10.5)
        else:
            add_para(doc, clean(line), size=10.5)
        i += 1
    doc.core_properties.title = "先导杯第二题最终技术报告（2fe7a85）"
    doc.core_properties.author = "CSCC P2"
    doc.save(dst)
    print("saved", dst, dst.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
