"""Builds the Word version of the report from report.json (same content as the PDF)."""
import json
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.expanduser("~/.claude/skills/college-report/assets/logo.png")
FONT, MONO = "Times New Roman", "Courier New"
BLACK = RGBColor(0, 0, 0)
TEXT_W = 6.27  # A4 width minus two 1-inch margins

spec = json.load(open(os.path.join(HERE, "report.json")))

# ------------------------------------------------------------------ page numbers
# Lay the report out once with the PDF builder and record where every heading
# and caption lands, so the Word TOC / lists open already filled in (Word
# refreshes them on open; Pages and Google Docs show these values).
sys.path.insert(0, os.path.expanduser("~/.claude/skills/college-report/scripts"))
import build_report  # noqa: E402

_seen = {}
_orig_notify = build_report.Report.notify


def _record(self, kind, stuff):
    if kind in ("TOCEntry", "LOFigure", "LOTable", "LOListing"):
        level, text, page = stuff[0], stuff[1], stuff[2]
        _seen[(kind, text)] = (level, text, page, len(_seen) if (kind, text) not in _seen else _seen[(kind, text)][3])
    return _orig_notify(self, kind, stuff)


build_report.Report.notify = _record
_pdf_tmp = os.path.join(HERE, ".pagemap.pdf")
build_report.build(spec, _pdf_tmp)
os.remove(_pdf_tmp)
ENTRIES = {}
for (kind, _), v in sorted(_seen.items(), key=lambda kv: kv[1][3]):
    ENTRIES.setdefault(kind, []).append(v[:3])
cover, body = spec["cover"], spec["body"]
doc = Document()

# ------------------------------------------------------------------ page + styles
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Inches(1))
sec.different_first_page_header_footer = True


def set_font(style, size, bold=False, italic=False, name=FONT):
    style.font.name = name
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    style.font.color.rgb = BLACK
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), name)


normal = doc.styles["Normal"]
set_font(normal, 11)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.15
for lvl, size in ((1, 16), (2, 13), (3, 11.5), (4, 11)):
    st = doc.styles["Heading %d" % lvl]
    set_font(st, size, bold=True)
    st.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.keep_with_next = True
for name in ("TOC Heading", "Title"):
    try:
        set_font(doc.styles[name], 16, bold=True)
    except KeyError:
        pass

from docx.enum.style import WD_STYLE_TYPE  # noqa: E402
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER  # noqa: E402


def entry_style(name, size, bold, indent):
    st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = normal
    set_font(st, size, bold=bold)
    pf = st.paragraph_format
    pf.left_indent = Inches(indent)
    pf.space_before = Pt(5 if bold else 0)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    pf.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    return st


entry_style("toc 1", 11, True, 0)
entry_style("toc 2", 10.5, False, 0.25)
entry_style("table of figures", 10.5, False, 0)
cap_style = doc.styles["Caption"]
set_font(cap_style, 10)
cap_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
cap_style.paragraph_format.space_after = Pt(10)

# ------------------------------------------------------------------ helpers
TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`|\*.+?\*)")


def add_runs(p, text, size=None, bold=False):
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = p.add_run(part[1:-1]); r.font.name = MONO
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = p.add_run(part[1:-1]); r.italic = True
        else:
            r = p.add_run(part)
        if bold:
            r.bold = True
        if size:
            r.font.size = Pt(size)
        r.font.color.rgb = BLACK
    return p


def para(text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=None, bold=False, after=None):
    p = doc.add_paragraph()
    p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    add_runs(p, text, size, bold)
    return p


def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    add_runs(p, text, size=10)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def field(p, code, placeholder=""):
    r = p.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin"); r._r.append(b)
    r = p.add_run()
    t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = code; r._r.append(t)
    r = p.add_run()
    s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate"); r._r.append(s)
    p.add_run(placeholder)
    r = p.add_run()
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end"); r._r.append(e)


def _fld(p, kind):
    r = p.add_run()
    el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind); r._r.append(el)


def _instr(p, code):
    r = p.add_run()
    t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = code; r._r.append(t)


def list_field(code, entries, style_for_level):
    """A TOC field whose cached result already lists `entries` (level, text, page)."""
    if not entries:
        entries = [(0, "Update this field to build the list.", "")]
    for i, (lvl, text, page) in enumerate(entries):
        p = doc.add_paragraph(style=style_for_level(lvl))
        if i == 0:
            _fld(p, "begin"); _instr(p, code); _fld(p, "separate")
        p.add_run(text)
        p.add_run("\t%s" % page)
        if i == len(entries) - 1:
            _fld(p, "end")


def tc_entry(p, text, ident):
    """Hidden TC field: what the List of Figures/Tables shows for this caption."""
    _fld(p, "begin")
    _instr(p, ' TC "%s" \\f %s \\l 1 ' % (text.replace('"', "'"), ident))
    _fld(p, "end")


def seq_caption(label, n, text, short, ident):
    p = doc.add_paragraph(style="Caption")
    r = p.add_run(label + " "); r.font.color.rgb = BLACK
    _fld(p, "begin"); _instr(p, " SEQ %s \\* ARABIC " % label.replace(" ", "_")); _fld(p, "separate")
    p.add_run(str(n)); _fld(p, "end")
    add_runs(p, " — " + text, size=10)
    tc_entry(p, short, ident)
    return p


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill)
    tcpr.append(sh)


def no_borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:%s" % edge); el.set(qn("w:val"), "nil"); borders.append(el)
    tblpr.append(borders)


def grid_borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:%s" % edge)
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "6"); el.set(qn("w:color"), "000000")
        borders.append(el)
    tblpr.append(borders)


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    h = OxmlElement("w:tblHeader"); h.set(qn("w:val"), "true"); trpr.append(h)


def table(headers, rows, widths=None, size=10, bold_rows=()):
    n = len(headers)
    widths = widths or [1] * n
    tot = float(sum(widths))
    inches = [w / tot * TEXT_W for w in widths]
    t = doc.add_table(rows=1, cols=n)
    t.style = "Table Grid"
    grid_borders(t)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]
        c.paragraphs[0].paragraph_format.space_after = Pt(2)
        add_runs(c.paragraphs[0], h, size=size, bold=True)
    repeat_header(t.rows[0])
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            add_runs(p, v, size=size, bold=ri in bold_rows)
    for row in t.rows:
        for i, c in enumerate(row.cells):
            c.width = Inches(inches[i])
    fix_width(t, inches)
    return t


def fix_width(t, inches):
    for i, col in enumerate(t.columns):
        col.width = Inches(inches[i])
    tblpr = t._tbl.tblPr
    w = tblpr.find(qn("w:tblW"))
    if w is None:
        w = OxmlElement("w:tblW"); tblpr.append(w)
    w.set(qn("w:w"), str(int(sum(inches) * 1440))); w.set(qn("w:type"), "dxa")


# ------------------------------------------------------------------ cover sheet
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(LOGO, width=Inches(1.75))
para(cover["program"], WD_ALIGN_PARAGRAPH.CENTER, bold=True, after=0)
para("Assignment Cover Sheet", WD_ALIGN_PARAGRAPH.CENTER, bold=True, after=14)

ct = doc.add_table(rows=3, cols=2)
no_borders(ct)
fix_width(ct, [TEXT_W / 2, TEXT_W / 2])
pairs = [("Course Code:", cover["course_code"]), ("Course Title:", cover["course_title"]),
         ("Assignment Title:", cover["assignment_title"]), ("Due Date:", cover.get("due_date", "")),
         ("Date Submitted:", cover.get("date_submitted", "")), ("Lecturer Name:", cover["lecturer"])]
for i, (k, v) in enumerate(pairs):
    cp = ct.rows[i // 2].cells[i % 2].paragraphs[0]
    cp.add_run(k + " ").bold = True
    cp.add_run(v)
doc.add_paragraph()
para("We declare that this is a group assignment and that no part of this submission has been copied "
     "from any other student’s work or from any other source except where due acknowledgment is made "
     "explicitly in the text, nor has any part been written for us by another person.")
mt = table(["Student Id", "Student Name", "Student Signature"],
           [[m["id"], m["name"], ""] for m in cover["members"]], size=11)
for row in mt.rows:
    row.height = Inches(0.4)
doc.add_paragraph()
p = para("", WD_ALIGN_PARAGRAPH.LEFT); p.add_run("Lecturer's comments: ").bold = True
p.add_run("_" * 62)
para("_" * 82, WD_ALIGN_PARAGRAPH.LEFT)
p = para("", WD_ALIGN_PARAGRAPH.LEFT); p.add_run("Total Marks: ").bold = True
p.add_run("__________      "); p.add_run("Lecturer's Signature: ").bold = True; p.add_run("_________________")
p = para("", WD_ALIGN_PARAGRAPH.LEFT, after=0); p.add_run("Feedback to Student:").bold = True
para("I/We acknowledge receiving feedback from the lecturer on this assignment.", WD_ALIGN_PARAGRAPH.LEFT, after=0)
para("Student’s Signature: ________________________", WD_ALIGN_PARAGRAPH.LEFT)
p = para("", WD_ALIGN_PARAGRAPH.LEFT, after=0); p.add_run("Extension certification:").bold = True
para("This assignment has been given an extension and is now due on _______________.", WD_ALIGN_PARAGRAPH.LEFT, after=0)
para("Lecturer’s Signature: ____________", WD_ALIGN_PARAGRAPH.LEFT)
page_break()

# footer page number (right-aligned; first page has its own empty footer)
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
field(fp, "PAGE", "2")

# ------------------------------------------------------------------ body
LISTS = {
    "list_of_figures": ("LOFigure", "List of Figures", "F"),
    "list_of_tables": ("LOTable", "List of Tables", "T"),
    "list_of_listings": ("LOListing", "List of Code Listings", "L"),
}
short_of = build_report._short
counters = [0, 0, 0, 0]
fig = tab = code = 0
for b in body:
    k = b["type"]
    if k == "toc":
        depth = int(b.get("depth", 3))
        tp = doc.add_paragraph(style="TOC Heading")
        tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        tp.paragraph_format.space_after = Pt(14)
        add_runs(tp, b.get("title", "Table of Contents"))
        list_field(' TOC \\o "1-%d" \\h \\z \\u ' % depth,
                   [e for e in ENTRIES.get("TOCEntry", []) if e[0] < depth],
                   lambda lvl: "toc %d" % (min(lvl, 1) + 1))
        page_break()
    elif k in LISTS:
        notify_kind, title, ident = LISTS[k]
        h = doc.add_heading(level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_runs(h, b.get("title", title))
        list_field(" TOC \\h \\z \\f %s " % ident, ENTRIES.get(notify_kind, []),
                   lambda lvl: "table of figures")
        if b.get("page_break", True):
            page_break()
        else:
            doc.add_paragraph()
    elif k == "heading":
        lvl = b["level"]
        text = b["text"]
        if not b.get("unnumbered"):
            counters[lvl - 1] += 1
            for j in range(lvl, 4):
                counters[j] = 0
            num = ".".join(str(c) for c in counters[:lvl])
            text = (num + ". " if lvl == 1 else num + " ") + text
        h = doc.add_heading(level=lvl)
        add_runs(h, text)
    elif k == "paragraph":
        para(b["text"])
    elif k in ("bullets", "numbers"):
        style = "List Bullet" if k == "bullets" else "List Number"
        for it in b["items"]:
            lp = doc.add_paragraph(style=style)
            lp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_runs(lp, it)
    elif k == "image":
        w = TEXT_W * b.get("width", 1.0)
        iw, ih = Image.open(b["path"]).size
        maxh = b.get("max_height_in", 8.0)
        if w * ih / iw > maxh:
            w = maxh * iw / ih
        ip = doc.add_paragraph(); ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ip.paragraph_format.keep_with_next = True
        ip.add_run().add_picture(b["path"], width=Inches(w))
        fig += 1
        seq_caption("Figure", fig, b["caption"],
                    "Figure %d: %s" % (fig, b.get("list_caption") or short_of(b["caption"])), "F")
    elif k == "table":
        table(b["headers"], b["rows"], b.get("col_widths"))
        tab += 1
        seq_caption("Table", tab, b["caption"],
                    "Table %d: %s" % (tab, b.get("list_caption") or short_of(b["caption"])), "T")
    elif k == "code":
        t = doc.add_table(rows=1, cols=1)
        no_borders(t)
        c = t.rows[0].cells[0]
        shade(c, "F2F2F2")
        c.width = Inches(TEXT_W)
        fix_width(t, [TEXT_W])
        lines = b["text"].split("\n")
        for i, line in enumerate(lines):
            cp = c.paragraphs[0] if i == 0 else c.add_paragraph()
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.line_spacing = 1.0
            r = cp.add_run(line); r.font.name = MONO; r.font.size = Pt(8.5)
        code += 1
        seq_caption("Code Listing", code, b["caption"],
                    "Code Listing %d: %s" % (code, b.get("list_caption") or short_of(b["caption"])), "L")
    elif k == "pagebreak":
        page_break()

# ------------------------------------------------------------------ marking scheme
page_break()
para("Assignment Marking Scheme", WD_ALIGN_PARAGRAPH.CENTER, bold=True, after=12)
rows = spec["marking_scheme"]
for i, m in enumerate(cover["members"]):
    if i:
        page_break()
    p = para("", WD_ALIGN_PARAGRAPH.LEFT, after=0); p.add_run("Student Name: ").bold = True; p.add_run(m["name"])
    p = para("", WD_ALIGN_PARAGRAPH.LEFT); p.add_run("Student ID: ").bold = True; p.add_run(m["id"])
    data = [[r["criteria"], r["marks"], "", ""] for r in rows]
    bold_rows = [j for j, r in enumerate(rows) if r.get("bold")]
    t = table(spec["marking_headers"], data, spec["marking_col_widths"], size=11, bold_rows=bold_rows)
    for row in t.rows[1:]:
        row.height = Inches(0.45)

# ask Word to refresh the TOC and page fields on open
settings = doc.settings.element
upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true"); settings.append(upd)

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "EC3354_Final_System_Report_Group.docx")
doc.save(out)
print("wrote", out, "| figures", fig, "tables", tab, "code", code)
