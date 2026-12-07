#!/usr/bin/env python3
"""One-off: merge the legacy-volume chapters into the single Standard Shooting Rules (V3.0).

New SSR V2.0 already reserves a chapter for each discipline not yet rewritten
("Existing SSR V8.0 Chapter X are to be used"). This script moves each legacy
chapter into its reserved place and renumbers its rules, e.g. legacy 16.3.1 -> 14.3.1.

Rule text is not reworded, with two exceptions, both listed in the proposal:
  * the "read in conjunction with the New SSR" precedence notes, which no longer
    make sense inside a single book, become a note pointing to Part 1;
  * cross-references are renumbered to the new chapter numbers.

A reference to a chapter that no longer exists in any form (e.g. legacy "Chapter 12",
"Rule 2.5.3.4") is NOT rewritten: it is wrapped in <span class="former-ref"> so that it
shows as old numbering and is listed by the rule health check for the Committee.

Usage: python tools/merge_v3.py   (run once, from the repository root)
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SSR = DOCS / "ssr"
LEGACY = DOCS / "legacy"

# legacy chapter -> new chapter (chapters 19 and 25 come from V8.0: V9.0 dropped them
# pending the V3.0 rewrite, which is not in the library)
CHAPTERS = {16: 14, 24: 15, 17: 17, 22: 22, 25: 24, 19: 25}
SOURCES = {
    16: ("legacy/chapter-16-service-rifle.md", None),
    24: ("legacy/chapter-24-psr.md", None),
    17: ("legacy/chapter-17-field-rimfire.md", None),
    22: ("legacy/chapter-22-benchrest.md", None),
    25: ("docs/legacy/chapter-25-biathlon.md", "ce1148b"),
    19: ("docs/legacy/chapter-19-black-powder.md", "ce1148b"),
}
TARGET_TITLES = {
    14: "Service Rifle Shooting [SR]",
    15: "Precision Service Rifle [PSR]",
    17: "Field & Rimfire Class Target Shooting [FCTS & RCTS]",
    22: "600 & 1000 Yard Global Bench Rest",
    24: "Biathlon [BI]",
    25: "Long Range Black Powder [LRBP]",
}
# legacy appendix -> where it now lives
APPENDICES = {
    "3": ("chapter", 16),
    "4a": ("chapter", 19),
    "4b": ("appendix", "I", "Field Class Course of Fire"),
    "4c": ("appendix", "J", "Rimfire Class Course of Fire"),
    "4d": ("appendix", "K", "FCTS & RCTS Targets and Ancillary Equipment"),
    "4e": ("appendix", "L", "Field & Rimfire Class Grading"),
    "9": ("appendix", "M", "Service Rifle Approved Standard Class Firearms"),
    "10": ("appendix", "N", "Service Rifle Approved Sniper Rifles"),
}
# legacy chapters that no longer exist anywhere (removed in V8.0), plus numbers that never existed
FORMER = {str(n) for n in (*range(1, 16), 18, 20, 21, 23, 26, 28)}

PRECEDENCE = re.compile(r"(?:Rules for [^\n]*?Australia )?Where there is a conflict between this Chapter and the New SSR(?: V2\.0)? on\s+matters of safety, range commands, targetry and competition procedures, the New SSR are\s+to take precedence\.")
WORDS_OF_COMMAND = "Note: New SSR Released on 1 Jan 27 has new words of command and firearm/ weapon states."
NUM = r"\d{1,2}(?:\.\d{1,2}){1,5}"


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower().replace("&", "")).strip("-")[:48].strip("-")


def target_file(chap):
    return next(SSR.glob(f"chapter-{chap:02d}-*.md"))


def appendix_ref(app):
    dest = APPENDICES[app.lower()]
    return f"Chapter {dest[1]}" if dest[0] == "chapter" else f"Appendix {dest[1]}"


def renumber_text(text, old, new):
    """Renumber rule ids/anchors of the moved chapter and its cross-references."""
    o = str(old)

    # 1. anchors, headings and links of the chapter's own rules
    text = re.sub(rf'(id="|href="#|>|{{ #|^## |^### |^#### ){o}(\.|"| |<| }})', lambda m: f"{m.group(1)}{new}{m.group(2)}", text, flags=re.M)
    text = re.sub(rf'^(#{{2,4}}) {o}(\s)', rf"\1 {new}\2", text, flags=re.M)

    # 2. textual cross-references
    def ref(m):
        num = m.group(0)
        chap = num.split(".")[0]
        rest = num[len(chap):]
        if int(chap) in CHAPTERS:
            return f"{CHAPTERS[int(chap)]}{rest}"
        if chap in FORMER:
            return f'<span class="former-ref" title="SSR V8.0 numbering">{num}</span>'
        return num

    def in_text(segment):
        # rule numbers after a referring word, or the second half of a range like 24.7.1-24.7.3
        units = r"(?![\dxX]|\s?(?:mm|kg|kilo|pound|lb|inch|m\b|g\b|grain|power|yds?|yard|metre|meter|%))"
        segment = re.sub(
            rf"\b(Rules|rule|Rule|section|option|per|under|of|in|see|See|to|and|or|either|with|from|by|at)(\s+)((?:current Rule\s+)?)({NUM}){units}",
            lambda m: m.group(1) + m.group(2) + m.group(3) + ref(re.match(".*", m.group(4))), segment)
        segment = re.sub(rf"(\d[–-]\s?)({NUM}){units}", lambda m: m.group(1) + ref(re.match(".*", m.group(2))), segment)
        segment = re.sub(rf"\b{NUM}(?= refers\b)", ref, segment)

        def chapter(m):
            c = m.group(2)
            if int(c) in CHAPTERS:
                return f"{m.group(1)}{CHAPTERS[int(c)]}"
            if c in FORMER:
                return f'<span class="former-ref" title="SSR V8.0 numbering">{m.group(0)}</span>'
            return m.group(0)

        segment = re.sub(r"\b([Cc]hapter\s?)(\d{1,2})\b(?!\.\d)", chapter, segment)
        segment = re.sub(r"\b(APPENDIX|Appendix|Appendices)\s+(\d{1,2}[a-e]?)\b(?:\s+(and)\s+(\d{1,2}[a-e]?)\b)?",
                         lambda m: (("Appendices " if m.group(1) == "Appendices" else "") + appendix_ref(m.group(2))
                                    + (f" and {appendix_ref(m.group(4)).split()[-1]}" if m.group(4) else "")).replace("Appendices Appendix", "Appendices").replace("Appendices Chapter", "Chapters")
                         if m.group(2).lower() in APPENDICES else m.group(0), segment)
        return segment

    out = []
    for line in text.split("\n"):
        if re.fullmatch(rf"{old}(\.\d{{1,2}})+", line.strip()):  # a rule number on its own line
            n = f"{new}{line.strip()[len(str(old)):]}"
            out.append(f'<a class="rule-num" id="{n}" href="#{n}">{n}</a>')
            continue
        if line.startswith("#"):
            out.append(re.sub(rf"\bChapter {old}\b", f"Chapter {new}", line) if old > 0 else line)
            continue
        if line.startswith(("---", "|")) or ":" in line[:12] and not line.startswith("<"):
            out.append(line)
            continue
        # keep HTML tags intact; renumber only the visible text between them
        parts = re.split(r"(<[^>]+>)", line)
        out.append("".join(p if p.startswith("<") else in_text(p) for p in parts))
    return "\n".join(out)


def body_of(md):
    md = re.sub(r"^---\n.*?\n---\n", "", md, flags=re.S)
    return re.sub(r"^# .*\n", "", md.lstrip(), count=1)


def frontmatter(title, part, edition, extra=""):
    return (f'---\ntitle: "{title}"\nedition: "SSR V3.0 (draft, 1 Jan 2027)"\npart: "{part}"\n'
            f'merged_from: "{edition}"\n{extra}---\n\n# {title}\n\n')


def precedence_note(old):
    return ('!!! info "Precedence"\n'
            "    Where there is a conflict between this Chapter and Part 1 (Chapters 1–6) on matters of safety,\n"
            "    range commands, targetry and competition procedures, Part 1 is to take precedence.\n"
            f"    *Formerly SSR V8.0 Chapter {old}.*\n")


def git_show(path, rev):
    return subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def main():
    for old, new in CHAPTERS.items():
        path, rev = SOURCES[old]
        md = git_show(path, rev) if rev else (DOCS / path).read_text(encoding="utf-8")
        part = re.search(r'^part: "(.*)"$', target_file(new).read_text(encoding="utf-8"), re.M).group(1)
        body = body_of(md)
        body = PRECEDENCE.sub("@@PRECEDENCE@@", body, count=1)
        body = body.replace(WORDS_OF_COMMAND, "Note: Words of command and firearm/weapon states are set out in Chapter 2 (Rule 2.7).")
        body = renumber_text(body, old, new)
        body = body.replace("@@PRECEDENCE@@", precedence_note(old))
        if new in (24, 25):
            body = ('!!! warning "Rewrite pending"\n'
                    f"    This chapter is the SSR V8.0 Chapter {old} text. The rewritten chapter in the New SSR V3.0 draft\n"
                    "    has not yet been added to the library.\n\n") + body
        title = f"Chapter {new} — {TARGET_TITLES[new]}"
        edition = "SSR V8.0 (1 Jan 2026)" if rev else "SSR V9.0 legacy volume draft"
        old_file = target_file(new)
        new_file = SSR / f"chapter-{new:02d}-{slug(TARGET_TITLES[new])}.md"
        old_file.unlink()
        new_file.write_text(frontmatter(title, part, f"{edition}, Chapter {old}") + body.lstrip(), encoding="utf-8")
        print(f"legacy Ch {old} -> {new_file.relative_to(ROOT)}")

    for app, dest in APPENDICES.items():
        src = LEGACY / f"appendix-{app}.md"
        md = src.read_text(encoding="utf-8")
        hide = "hide:\n  - toc\n" if "hide:" in md else ""
        body = renumber_text(body_of(md), -1, -1)
        if dest[0] == "chapter":
            target = target_file(dest[1])
            head = target.read_text(encoding="utf-8")
            part = re.search(r'^part: "(.*)"$', head, re.M).group(1)
            title = re.search(r'^title: "(.*)"$', head, re.M).group(1)
            new_md = frontmatter(title, part, f"SSR V9.0 legacy volume draft, Appendix {app}")
            new_md += f"*Formerly SSR V8.0 Appendix {app}.*\n\n## {dest[1]}.1 Words of Command – Reference Sheet {{ #{dest[1]}.1 }}\n\n" + body.lstrip()
            target.write_text(new_md, encoding="utf-8")
            print(f"legacy App {app} -> {target.relative_to(ROOT)}")
        else:
            letter, title = dest[1], dest[2]
            name = SSR / f"appendix-{letter.lower()}-{slug(title)}.md"
            new_md = frontmatter(f"Appendix {letter} — {title}", "Part 8 — Appendices",
                                 f"SSR V9.0 legacy volume draft, Appendix {app}", hide)
            name.write_text(new_md + f"*Formerly SSR V8.0 Appendix {app}.*\n\n" + body.lstrip(), encoding="utf-8")
            print(f"legacy App {app} -> {name.relative_to(ROOT)}")

    # the legacy images move with Chapter 15 (PSR)
    for f in SSR.glob("chapter-15-*.md"):
        f.write_text(f.read_text(encoding="utf-8").replace("../assets/img/", "../assets/img/"), encoding="utf-8")


if __name__ == "__main__":
    main()
