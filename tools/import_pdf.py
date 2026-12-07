#!/usr/bin/env python3
"""One-off importer: converts an NRAA SSR PDF (V9.0 legacy volume) into Markdown pages.

Usage:  python tools/import_pdf.py path/to/SSR_V9.0.pdf

This is only used to seed the library. After import, the Markdown files in
docs/ are the master copy and the PDF is generated from them.
"""
import re
import sys
from pathlib import Path

import pdfplumber
import pypdf

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# (output path, title, first page, last page, kind)
SECTIONS = [
    ("legacy/chapter-16-service-rifle.md", "Chapter 16 — Service Rifle Shooting", 5, 20, "rules"),
    ("legacy/chapter-17-field-rimfire.md", "Chapter 17 — Field & Rimfire Class Target Shooting [FCTS & RCTS]", 21, 31, "rules"),
    ("legacy/chapter-22-benchrest.md", "Chapter 22 — 600 & 1000 Yard Global Bench Rest", 32, 41, "rules"),
    ("legacy/chapter-24-psr.md", "Chapter 24 — Precision Service Rifle", 42, 53, "rules"),
    ("legacy/appendix-3.md", "Appendix 3 — Service Rifle Range Commands (Chapter 16)", 54, 58, "lines"),
    ("legacy/appendix-4a.md", "Appendix 4a — Field & Rimfire Class Range Orders (Chapter 17)", 59, 61, "lines"),
    ("legacy/appendix-4b.md", "Appendix 4b — Field Class Course of Fire (Chapter 17)", 62, 63, "lines"),
    ("legacy/appendix-4c.md", "Appendix 4c — Rimfire Class Course of Fire (Chapter 17)", 64, 65, "lines"),
    ("legacy/appendix-4d.md", "Appendix 4d — FCTS & RCTS Targets and Ancillary Equipment (Chapter 17)", 66, 66, "lines"),
    ("legacy/appendix-4e.md", "Appendix 4e — Field & Rimfire Class Grading (Chapter 17)", 67, 67, "lines"),
    ("legacy/appendix-9.md", "Appendix 9 — Service Rifle Approved Standard Class Firearms", 68, 70, "table"),
    ("legacy/appendix-10.md", "Appendix 10 — Service Rifle Approved Sniper Rifles", 71, 73, "table"),
]

HEADER_RE = re.compile(r"^(Standard Shooting Rules Page|National Rifle Association of Australia Limited)")
# A rule number at the start of a line, e.g. "16.3.1.1 Standard Class:- ..."  or "24. Preamble"
RULE_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,4})\.?\s+(\S.*)$")
ITEM_RE = re.compile(r"^\(([a-z]|[ivx]+|\d+)\)\s*(.*)$")


def clean(s: str) -> str:
    s = s.replace(" ", " ")
    s = re.sub(r"(\w) -(\w)", r"\1-\2", s)  # pypdf artefact: "non -original"
    s = re.sub(r"(\d)- (\d)", r"\1–\2", s)  # "24.7.1- 24.7.3" line-break artefact
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def page_lines(reader, first, last):
    lines = []
    for n in range(first, last + 1):
        text = reader.pages[n - 1].extract_text() or ""
        for ln in text.splitlines():
            if HEADER_RE.match(ln.strip()):
                continue
            lines.append(ln.rstrip())
    return lines


def anchor(num: str) -> str:
    return f'<a class="rule-num" id="{num}" href="#{num}">{num}</a>'


def is_title(text: str) -> bool:
    t = text.strip()
    return len(t) <= 60 and not t.endswith((".", ",", ";")) and not t.endswith(":-") and t[:1].isupper() and len(t.split()) <= 9


def convert_rules(lines, chapter_no):
    out, para = [], []

    def flush():
        if para:
            out.append(clean(" ".join(para)))
            out.append("")
            para.clear()

    started = False
    for raw in lines:
        ln = raw.strip()
        if not ln:
            continue
        m = RULE_RE.match(ln)
        if m and m.group(1).split(".")[0] == str(chapter_no) and (m.group(2)[:1].isupper() or m.group(2)[:1] in "(‘'"):
            started = True
            num, text = m.group(1), m.group(2)
            flush()
            depth = num.count(".")
            if depth <= 1 or (depth == 2 and is_title(text)):
                level = "#" * min(max(depth, 1) + 1, 4)
                out.append(f"{level} {num} {clean(text)} {{ #{num} }}")
                out.append("")
            else:
                para.append(f"{anchor(num)} {text}")
            continue
        if not started:
            # chapter preamble: title lines and precedence note
            if re.match(r"^CHAPTER \d+", ln) or (ln.isupper() and len(ln) < 80):
                continue
            para.append(ln)
            if ln.endswith((".", "states.")):
                flush()
            continue
        im = ITEM_RE.match(ln)
        if im:
            flush()
            para.append(f"({im.group(1)}) {im.group(2)}")
            continue
        para.append(ln)
    flush()
    return out


def convert_lines(lines):
    """Appendix run-sheets: numbered steps become lists, short title lines become headings."""
    blocks = []  # (kind, text)
    for raw in lines:
        ln = clean(raw)
        if re.match(r"^APPENDIX \w+ ", ln):
            continue
        if not ln:
            blocks.append(("blank", ""))
            continue
        num = re.match(r"^(\d{1,2})\.\s+(.*)$", ln)
        title_like = (ln.isupper() and len(ln) < 70) or (
            len(ln) < 45 and not ln.endswith((".", ",", "’", "'")) and ln[:1].isupper() and len(ln.split()) <= 6
            and not re.search(r"\d", ln[:3]))
        prev = blocks[-1] if blocks else ("blank", "")
        if num:
            blocks.append(("item", f"{num.group(1)}. {num.group(2)}"))
        elif title_like and prev[0] in ("blank", "item", "head", "para") and not (prev[0] == "item" and not prev[1].rstrip().endswith((".", "’", "?", "'", "]", ")"))):
            blocks.append(("head", ln.rstrip(":-").rstrip(":").strip()))
        elif prev[0] in ("item", "para") and not prev[1].rstrip().endswith((".", ":", ":-", "?")):
            blocks[-1] = (prev[0], prev[1] + " " + ln)
        elif prev[0] == "item" and ln[:1].islower():
            blocks[-1] = (prev[0], prev[1] + " " + ln)
        else:
            blocks.append(("para", ln))
    out = []
    for kind, text in blocks:
        if kind == "blank":
            if out and out[-1] != "":
                out.append("")
        elif kind == "head":
            if out and out[-1] != "":
                out.append("")
            out += [f"### {text}", ""]
        elif kind == "item":
            out.append(text)
        else:
            if out and out[-1] != "" and not out[-1][:1].isdigit():
                out.append("")
            out += [text, ""]
    return out


def convert_table(pdf, first, last):
    bounds = [100, 175, 272, 308, 415]  # column x-boundaries measured from the PDF
    rows = []
    for n in range(first, last + 1):
        page = pdf.pages[n - 1]
        words = [w for w in page.extract_words() if w["top"] > 100]
        words.sort(key=lambda w: (round(w["top"]), w["x0"]))
        for w in words:
            if w["text"] in ("Rds", "Identification", "Calibre") and w["top"] < 125:
                continue
            col = sum(w["x0"] >= b for b in bounds)
            if col == 0 and w["text"] in ("Action",):
                continue
            if w["top"] < 112 and w["text"] in ("Rifle", "Model", "Mag", "Maker", "Manufactured/Comments", "Origin/Comments", "Calibre"):
                continue
            if col == 0:
                rows.append([[] for _ in range(6)])
            if not rows:
                continue
            rows[-1][col].append(w["text"])
    head = "| Action | Calibre | Model | Mag rds | Maker | Origin / comments |\n|---|---|---|---|---|---|"
    body = []
    for r in rows:
        cells = [clean(" ".join(c)).replace("|", "/") for c in r]
        if any(cells):
            body.append("| " + " | ".join(cells) + " |")
    note = [l for l in pdf.pages[last - 1].extract_text().splitlines() if l.startswith("Acknowledgement")]
    return [head] + body + [""] + [f"*{clean(n)}*" for n in note]


def main(pdf_path):
    reader = pypdf.PdfReader(pdf_path)
    with pdfplumber.open(pdf_path) as pdf:
        for rel, title, first, last, kind in SECTIONS:
            dest = DOCS / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            fm = [
                "---",
                f"title: \"{title}\"",
                "edition: \"V9.0 (draft, 1 Jan 2027)\"",
                f"source_pages: \"{first}-{last}\"",
            ] + (["hide:", "  - toc"] if kind == "table" else []) + [
                "---",
                "",
                f"# {title}",
                "",
            ]
            if kind == "rules":
                chap = int(re.search(r"Chapter (\d+)", title).group(1))
                body = convert_rules(page_lines(reader, first, last), chap)
            elif kind == "lines":
                body = convert_lines(page_lines(reader, first, last))
            else:
                body = convert_table(pdf, first, last)
            if rel.endswith("appendix-3.md"):
                body = "\n".join(body).replace("### Service Rifle Target\n\n### Shooting Range\n\n### Commands\n\n", "").splitlines()
            if rel.endswith("chapter-24-psr.md"):
                body = [b.replace("(b) NRAA Chapter 13 Targets. Target No. 1:",
                    "(b) NRAA Chapter 13 Targets.\n\n**Target No. 1:**\n\n"
                    "![PSR Target No. 1 dimensions](../assets/img/psr-target-1-a.png){ width=\"340\" } "
                    "![PSR Target No. 1 colours](../assets/img/psr-target-1-b.png){ width=\"300\" }") for b in body]
            dest.write_text("\n".join(fm + body).rstrip() + "\n", encoding="utf-8")
            print("wrote", dest.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1])
