"""Convert merged OCR markdown into a single .docx (Word) document.

Usage:
    python md_to_docx.py <input.md> <output.docx> [title]

Used by server.js after the merge step so the combined downloadable file is a
Word document. Handles the constructs DeepSeek-OCR emits: headings,
paragraphs, bullet/numbered lists, pipe tables, fenced code blocks,
blockquotes, horizontal rules, bold/italic/inline code/links, and strips
grounding layout tokens (<|ref|>, <|det|>, [[x1,y1,x2,y2]]).

Each source file is merged into the combined markdown as:

    file name: <name>

    ...content...

The converter renders that marker as a page break plus a Heading 1, so every
OCR'd source file starts on its own page in the final document.
"""
import re
import sys
import unicodedata

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

GROUNDING_RE = re.compile(r"<\|[^|>]*\|>")
DET_COORDS_RE = re.compile(r"\[\[[0-9.,\s\[\]]+\]\]")
FILENAME_RE = re.compile(r"^\s*file name:\s*(.+?)\s*$", re.IGNORECASE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
BULLET_RE = re.compile(r"^(\s*)([-*+])\s+(.*)$")
NUMBERED_RE = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
IMAGE_RE = re.compile(r"^\s*!\[(.*?)\]\((.*?)\)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

INLINE_RE = re.compile(
    r"(\*\*(?P<b>.+?)\*\*"
    r"|__(?P<b2>.+?)__"
    r"|\*(?P<i>[^*\n]+)\*"
    r"|`(?P<c>[^`\n]+)`"
    r"|\[(?P<t>[^\]]+)\]\((?P<u>[^)\s]+)\))"
)

CODE_FONT = "Consolas"
LINK_COLOR = "1D4ED8"
RTL_COMPLEX_FONT = "Vazirmatn"


def contains_rtl(text):
    """Return whether text contains a strong right-to-left character."""
    return any(unicodedata.bidirectional(char) in ("R", "AL") for char in text)


def get_or_add(parent, tag):
    child = parent.find(qn(tag))
    if child is None:
        child = OxmlElement(tag)
        parent.append(child)
    return child


def set_paragraph_direction(paragraph, text):
    """Apply Word RTL paragraph/run properties when Persian or Arabic is present."""
    if not contains_rtl(text):
        return False

    p_pr = paragraph._p.get_or_add_pPr()
    bidi = get_or_add(p_pr, "w:bidi")
    bidi.set(qn("w:val"), "1")
    if paragraph.alignment not in (WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.JUSTIFY):
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    # Include runs inside hyperlinks too; python-docx's Paragraph.runs omits them.
    for run in paragraph._p.iter(qn("w:r")):
        r_pr = run.find(qn("w:rPr"))
        if r_pr is None:
            r_pr = run.get_or_add_rPr()
        rtl = get_or_add(r_pr, "w:rtl")
        rtl.set(qn("w:val"), "1")
        fonts = get_or_add(r_pr, "w:rFonts")
        fonts.set(qn("w:cs"), RTL_COMPLEX_FONT)
        lang = get_or_add(r_pr, "w:lang")
        lang.set(qn("w:bidi"), "fa-IR")
    return True


def clean(text):
    """Strip model grounding/layout artifacts from a line of OCR output."""
    text = GROUNDING_RE.sub("", text)
    text = DET_COORDS_RE.sub("", text)
    return text.replace("\x00", "").rstrip()


def add_hyperlink(par, text, url):
    r_id = par.part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), LINK_COLOR)
    rPr.append(color)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)
    run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    hl.append(run)
    par._p.append(hl)


def add_runs(par, text):
    """Fill a paragraph with runs for bold/italic/code/links."""
    pos = 0
    for m in INLINE_RE.finditer(text):
        if m.start() > pos:
            par.add_run(text[pos:m.start()])
        if m.group("b") is not None or m.group("b2") is not None:
            r = par.add_run(m.group("b") or m.group("b2"))
            r.bold = True
        elif m.group("i") is not None:
            r = par.add_run(m.group("i"))
            r.italic = True
        elif m.group("c") is not None:
            r = par.add_run(m.group("c"))
            r.font.name = CODE_FONT
            r.font.size = Pt(9.5)
        elif m.group("t") is not None and m.group("u") is not None:
            add_hyperlink(par, m.group("t"), m.group("u"))
        pos = m.end()
    if pos < len(text):
        par.add_run(text[pos:])
    set_paragraph_direction(par, text)


def add_hr(doc):
    par = doc.add_paragraph()
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "AAAAAA")
    pbdr.append(bottom)
    pPr.append(pbdr)


def shade(par, fill="F2F2F2"):
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def add_code_block(doc, lines):
    for line in lines:
        par = doc.add_paragraph()
        shade(par)
        r = par.add_run(line.rstrip())
        r.font.name = CODE_FONT
        r.font.size = Pt(9.5)
        par.paragraph_format.space_after = Pt(0)


def add_table(doc, rows):
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.style = "Table Grid"
    if any(contains_rtl(clean(cell)) for row in rows for cell in row):
        get_or_add(table._tbl.tblPr, "w:bidiVisual").set(qn("w:val"), "1")
    for ri, row in enumerate(rows):
        for ci in range(ncols):
            cell = table.cell(ri, ci)
            text = clean(row[ci]) if ci < len(row) else ""
            par = cell.paragraphs[0]
            add_runs(par, text.strip())
            if ri == 0:
                for r in par.runs:
                    r.bold = True


def list_style(base, level):
    return base if level <= 0 else f"{base} {min(level, 2) + 1}"


def convert(md_path, docx_path, title=None):
    with open(md_path, "r", encoding="utf-8-sig") as fh:
        lines = fh.read().splitlines()

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    if title:
        h = doc.add_heading(title, 0)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_paragraph_direction(h, title)

    para_buf = []
    table_buf = []

    def flush_para():
        if para_buf:
            text = " ".join(para_buf).strip()
            if text:
                par = doc.add_paragraph()
                add_runs(par, text)
            para_buf.clear()

    def flush_table():
        if table_buf:
            add_table(doc, table_buf)
            table_buf.clear()
            doc.add_paragraph().paragraph_format.space_after = Pt(4)

    in_code = False
    code_buf = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = clean(raw)

        if in_code:
            if FENCE_RE.match(raw):
                add_code_block(doc, code_buf)
                code_buf = []
                in_code = False
            else:
                code_buf.append(line)
            i += 1
            continue

        if FENCE_RE.match(raw):
            flush_para()
            flush_table()
            in_code = True
            code_buf = []
            i += 1
            continue

        m = FILENAME_RE.match(line)
        if m:
            flush_para()
            flush_table()
            doc.add_page_break()
            heading_text = clean(m.group(1))
            heading = doc.add_heading(heading_text, 1)
            set_paragraph_direction(heading, heading_text)
            i += 1
            continue

        if TABLE_ROW_RE.match(raw):
            flush_para()
            cells = [c.strip() for c in raw.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                i += 1  # header separator row
                continue
            table_buf.append(cells)
            i += 1
            continue
        flush_table()

        if not line.strip():
            flush_para()
            i += 1
            continue

        m = HEADING_RE.match(line)
        if m:
            flush_para()
            heading_text = clean(m.group(2))
            heading = doc.add_heading(heading_text, min(len(m.group(1)), 6))
            set_paragraph_direction(heading, heading_text)
            i += 1
            continue

        if HR_RE.match(raw):
            flush_para()
            add_hr(doc)
            i += 1
            continue

        m = IMAGE_RE.match(line)
        if m:
            flush_para()
            cap = doc.add_paragraph()
            r = cap.add_run(f"[image: {clean(m.group(1)) or 'untitled'}]")
            r.italic = True
            r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
            set_paragraph_direction(cap, r.text)
            i += 1
            continue

        m = QUOTE_RE.match(line)
        if m:
            flush_para()
            par = doc.add_paragraph(style="Intense Quote")
            add_runs(par, clean(m.group(1)))
            i += 1
            continue

        m = BULLET_RE.match(raw)
        if m:
            flush_para()
            level = len(m.group(1).replace("\t", "    ")) // 2
            par = doc.add_paragraph(style=list_style("List Bullet", level))
            add_runs(par, clean(m.group(3)))
            i += 1
            continue

        m = NUMBERED_RE.match(raw)
        if m:
            flush_para()
            level = len(m.group(1).replace("\t", "    ")) // 2
            par = doc.add_paragraph(style=list_style("List Number", level))
            add_runs(par, clean(m.group(3)))
            i += 1
            continue

        para_buf.append(line.strip())
        i += 1

    if in_code:
        add_code_block(doc, code_buf)
    flush_para()
    flush_table()

    doc.save(docx_path)


def main():
    if len(sys.argv) < 3:
        print("usage: md_to_docx.py <input.md> <output.docx> [title]", file=sys.stderr)
        return 2
    convert(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
