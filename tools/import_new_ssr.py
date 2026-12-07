#!/usr/bin/env python3
"""One-off importer for the New SSR (Parts 1-8), e.g. "SSR PART 1-7 All Chap v2.0 Jan 26".

Usage:  python tools/import_new_ssr.py path/to/SSR-PART-1-7_v2.0.pdf "V2.0 (1 Jan 2026)"

Writes docs/new-ssr/*.md, one page per chapter and appendix. Page ranges are
for V2.0; check them against the table of contents when importing a later version.
"""
import re
import sys
from pathlib import Path

import pdfplumber
import pypdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textfix import rejoin, word_counts  # noqa: E402

COUNTS = {}

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "new-ssr"

PARTS = {
    1: "Part 1 — Safety and Control of Competitions",
    2: "Part 2 — Long Range Target Shooting Disciplines (Centrefire)",
    3: "Part 3 — Service Shooting Disciplines",
    4: "Part 4 — Field Class Shooting Disciplines",
    5: "Part 5 — Rimfire Target Shooting Disciplines",
    6: "Part 6 — Benchrest Shooting Disciplines",
    7: "Part 7 — Miscellaneous Disciplines",
    8: "Part 8 — Appendices",
}

# (chapter, part, title, first page, last page)
CHAPTERS = [
    (1, 1, "Intent of the Rules", 8, 10),
    (2, 1, "Safety – Applicable to All Disciplines", 11, 21),
    (3, 1, "Matches and Competitions", 22, 39),
    (4, 1, "NRAA Classification Rules", 40, 44),
    (5, 1, "Signalling and Scoring", 45, 53),
    (6, 1, "Target Dimensions", 54, 54),
    (7, 2, "Target Rifle [TR]", 56, 59),
    (8, 2, "F Class – Open [FO]", 60, 63),
    (9, 2, "F Class – TR [FTR]", 64, 67),
    (10, 2, "F Class Standard [FSTD]", 68, 72),
    (11, 2, "Match Rifle Target Shooting [MR]", 73, 76),
    (12, 2, "300M ISSF", 77, 78),
    (13, 2, "Sporter Class [SC]", 79, 82),
    (14, 3, "Service Rifle Shooting [SR]", 84, 84),
    (15, 3, "Precision Service Rifle [PSR]", 85, 85),
    (16, 3, "Run-sheets for Service Rifle and PSR", 86, 86),
    (17, 4, "Field Class Target Shooting [FCTS]", 88, 88),
    (18, 4, "Field Class Metal Plate [FCMPS]", 89, 89),
    (19, 4, "Run-sheets for Field Class Shooting", 90, 90),
    (20, 5, "Long Range Rimfire [LRF]", 92, 92),
    (21, 5, "Air Rifle", 93, 93),
    (22, 6, "Long Range Benchrest [LRB] – 600 & 1000 yds", 95, 95),
    (23, 6, "Short Range Benchrest [SRB] – 50 & 100 m", 96, 96),
    (24, 7, "Biathlon [BI]", 98, 98),
    (25, 7, "Long Range Black Powder [LRBP]", 99, 99),
]

# (letter, title, first page, last page)
APPENDICES = [
    ("A", "Glossary", 101, 104),
    ("B", "NRAA Incident Form", 105, 108),
    ("C", "Targets – ICFRA Dimensions for Long Range Shooting", 109, 110),
    ("D", "Targets – Service Shooting", 111, 112),
    ("E", "Targets – Field Class", 113, 114),
    ("F", "Targets – Benchrest", 115, 115),
    ("G", "Targets – Long Range Rimfire", 116, 116),
    ("H", "Approved Rifles for Sporter – Production Class", 117, 118),
]

SKIP = re.compile(r"^(Page \d+ of \d+( NRAA SSR.*)?|NRAA SSR V[\d.]+\s*-.*|Return to Table of Contents|STANDARD SHOOTING RULES|PART \d+ -.*|\.{5,})\s*$")
RULE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,5})\.\s?(\S.*)$")


def clean(s):
    s = s.replace(" ", " ")
    s = re.sub(r"(\w) -(\w)", r"\1-\2", s)
    s = re.sub(r"(\d)- (\d)", r"\1–\2", s)
    return rejoin(re.sub(r"\s+", " ", s).strip(), COUNTS)


def lines(reader, a, b):
    for n in range(a, b + 1):
        for ln in (reader.pages[n - 1].extract_text() or "").splitlines():
            if not SKIP.match(ln.strip()):
                yield ln.rstrip()


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower().replace("–", "-")).strip("-")[:48].strip("-")


def chapter_md(reader, chap, a, b):
    out, para = [], []

    def flush():
        if para:
            out.extend([clean(" ".join(para)), ""])
            para.clear()

    for raw in lines(reader, a, b):
        ln = raw.strip()
        if not ln:
            continue
        m = RULE.match(ln)
        if m and m.group(1).split(".")[0] == str(chap) and (m.group(2)[:1].isupper() or m.group(2)[:1] in "(‘'\"“"):
            num, text = m.group(1), m.group(2)
            depth = num.count(".")
            flush()
            if depth == 0:
                continue  # chapter title: the page heading already carries it
            if depth == 1:
                out.extend([f"## {num} {clean(text)} {{ #{num} }}", ""])
            else:
                para.append(f'<a class="rule-num" id="{num}" href="#{num}" data-depth="{depth}">{num}</a> {text}')
            continue
        para.append(ln)
    flush()
    return out


def appendix_md(reader, a, b):
    out, para = [], []

    def flush():
        if para:
            out.extend([clean(" ".join(para)), ""])
            para.clear()

    for raw in lines(reader, a, b):
        ln = raw.strip()
        if not ln:
            flush()
            continue
        if re.match(r"^[A-H]\.\s+\S", ln) and len(ln) < 70 and not out and not para:
            continue  # appendix title
        if re.match(r"^(\d{1,2}|[a-z])\.\s?\S", ln):
            flush()
        para.append(ln)
    flush()
    return out


# Tables the PDF text layer scrambles, rebuilt by hand: (chapter, scrambled text, replacement, insert-after rule)
FIXUPS = {
    3: [(
        " 20 Shot Match 26 mins 27 mins 29 mins 15 Shot Match 20 mins 21 mins 23 mins 10 Shot Match 14 mins "
        "15 mins 16 mins 7 Shot Match 10 mins 11 mins 12 mins Range (From/To) 300 - 500 yds/mtrs 600 - 700 "
        "yds/mtrs 800 - 1000 yds/mtrs",
        "",
        "3.17.1.11.1",
        "| Range (from/to) | 20 shot match | 15 shot match | 10 shot match | 7 shot match |\n"
        "|---|---|---|---|---|\n"
        "| 300 – 500 yds/m | 26 mins | 20 mins | 14 mins | 10 mins |\n"
        "| 600 – 700 yds/m | 27 mins | 21 mins | 15 mins | 11 mins |\n"
        "| 800 – 1000 yds/m | 29 mins | 23 mins | 16 mins | 12 mins |",
    )],
}


def apply_fixups(chap, body):
    for bad, good, after, table in FIXUPS.get(chap, []):
        text = "\n".join(body)
        if bad in text:
            text = text.replace(bad, good)
            i = text.index(f'id="{after}"')
            end = text.index("\n", i)
            text = text[:end] + "\n\n" + table + "\n" + text[end:]
            body = text.splitlines()
    return body


def appendix_h_table(pdf_path, a, b):
    """Appendix H is a comparison table; rebuild it from the PDF's table structure."""
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for n in range(a, b + 1):
            for table in pdf.pages[n - 1].extract_tables():
                for r in table:
                    if r and (r[0] or "").strip().isdigit():
                        rows.append(r)
    out = ["| Serial | Rule category | Sporter – Production (SP) | Sporter Open (SO) |", "|---|---|---|---|"]
    for r in rows:
        def cell(i):
            lines = [clean(x) for x in (r[i] or "").split("\n") if x.strip()]
            if r[0].strip() == "14" and i in (2, 4):  # list of makes: one per line
                joined, buf = [], ""
                for ln in lines:  # rejoin names the PDF wrapped: "Howa (+ CMC" + "Mountaineer)"
                    buf = f"{buf} {ln}".strip()
                    if buf.count("(") == buf.count(")"):
                        joined.append(buf)
                        buf = ""
                return "<br>".join(joined + ([buf] if buf else []))
            return clean(" ".join(lines)).replace("|", "/")
        out.append(f"| {r[0].strip()} | {cell(1)} | {cell(2)} | {cell(4)} |")
    return out


def main(pdf, edition):
    reader = pypdf.PdfReader(pdf)
    COUNTS.update(word_counts(p.extract_text() or "" for p in reader.pages))
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.md"):
        if old.name != "index.md":
            old.unlink()
    for chap, part, title, a, b in CHAPTERS:
        name = f"chapter-{chap:02d}-{slug(title)}.md"
        fm = ["---", f'title: "Chapter {chap} — {title}"', f'edition: "New SSR {edition}"', f'part: "{PARTS[part]}"',
              f'source_pages: "{a}-{b}"', "---", "", f"# Chapter {chap} — {title}", ""]
        body = apply_fixups(chap, chapter_md(reader, chap, a, b))
        (OUT / name).write_text("\n".join(fm + body).rstrip() + "\n", encoding="utf-8")
        print("wrote", name)
    for letter, title, a, b in APPENDICES:
        name = f"appendix-{letter.lower()}-{slug(title)}.md"
        fm = ["---", f'title: "Appendix {letter} — {title}"', f'edition: "New SSR {edition}"', f'part: "{PARTS[8]}"',
              f'source_pages: "{a}-{b}"', "---", "", f"# Appendix {letter} — {title}", ""]
        body = appendix_md(reader, a, b)
        if letter == "H":
            intro = [ln for ln in body if re.match(r"^[1-3]\. ", ln)]
            body = []
            for ln in intro:
                body += [ln, ""]
            body += ["4. The table below is the definitive list for Approved Rifles in Sporter Class.", ""]
            body += appendix_h_table(pdf, a, b) + [""]
        (OUT / name).write_text("\n".join(fm + body).rstrip() + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "V2.0 (1 Jan 2026)")
