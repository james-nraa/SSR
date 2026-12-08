"""Write docs/ssr/former-numbering.md from the register in data/chapters.yml.

    python tools/build_former_page.py

Run it after changing the 'former' section of the register; CI checks that the page is
up to date (python tools/build_former_page.py --check).
"""
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs/ssr/former-numbering.md"


def page_for(prefix):
    return next((ROOT / "docs/ssr").glob(prefix)).name


def nice(d):
    d = date.fromisoformat(str(d))
    return f"{d.day} {d:%b %Y}"


def link(dest):
    kind, x = dest.split()
    f = page_for(f"chapter-{int(x):02d}-*") if kind == "Chapter" else page_for(f"appendix-{x.lower()}-*")
    return f"[{dest}]({f})"


def render():
    reg = yaml.safe_load((ROOT / "data/chapters.yml").read_text(encoding="utf-8"))["former"]
    chapters, appendices = reg["chapters"], reg["appendices"]
    gone = [c for c in chapters if c["status"] == "rescinded"]
    moved = [c for c in chapters if c["status"] == "renumbered"]
    gone_a = [a for a in appendices if a["status"] == "rescinded"]
    moved_a = [a for a in appendices if a["status"] == "renumbered"]

    rows = []
    for c in chapters:
        if c["status"] == "renumbered":
            what = f"Renumbered: now **{link('Chapter ' + str(c['now']))}**"
        else:
            what = "Rescinded. " + c.get("note", "")
        rows.append(f"| {c['chapter']} | {c['title']} | {what.strip()} | {nice(c['date'])} | {c['since'].split()[0]} |")
    arows = []
    for a in appendices:
        of = f' (to old <span class="no-ref">{a["to"]}</span>)' if a.get("to") else ""
        what = f"Renumbered: now **{link(a['now'])}**" if a["status"] == "renumbered" else "Rescinded. Replaced by the New SSR V2.0 (now Parts 1–8)."
        arows.append(f"| {a['appendix']} | {a['title']}{of} | {what} | {nice(a['date'])} | {a['since'].split()[0]} |")

    return f"""---
title: "Former chapter numbers"
---

# Former chapter numbers

Until V3.0 the rules were published as two books: the New SSR (V2.0) and the old SSR
(V8.0, then the V9.0 draft), each with its own chapter numbers. V3.0 brings them into one
book. This page shows what happened to each chapter and appendix of the old SSR, and when.

## Timeline

| Date | Version | What happened |
|---|---|---|
| 1 Jul 2023 | Old SSR V7.3 | Last complete edition of the old SSR: Chapters 1–26 and Appendices 1–10. |
| {nice(gone[0]['date'])} | Old SSR V8.0, with New SSR V2.0 | **{len(gone)} chapters and {len(gone_a)} appendices rescinded**, replaced by the New SSR V2.0. The other {len(moved)} chapters and {len(moved_a)} appendices stay in the old SSR, to be read with the New SSR. |
| {nice(moved[0]['date'])} | V3.0 (proposed) | **One book.** The remaining {len(moved)} chapters and {len(moved_a)} appendices move into the Standard Shooting Rules and are renumbered. |

## Old SSR chapters

| Old chapter | Title (V7.3) | What happened | Date | Version |
|---|---|---|---|---|
{chr(10).join(rows)}

## Old SSR appendices

| Old appendix | Title (V7.3) | What happened | Date | Version |
|---|---|---|---|---|
{chr(10).join(arows)}

Old links still work: an address such as `.../legacy/chapter-16-service-rifle/#16.3.1`
opens the same rule at its new number (`#14.3.1`).

Chapter numbers are never reused. The rule health check reads this register
(`data/chapters.yml`) and lists any rule that still uses old numbering.

*{reg.get('source', '')}*
"""


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        if PAGE.read_text(encoding="utf-8") != text:
            sys.exit("docs/ssr/former-numbering.md is out of date: run python tools/build_former_page.py")
        print("former-numbering page is up to date")
    else:
        PAGE.write_text(text, encoding="utf-8")
        print(f"wrote {PAGE.relative_to(ROOT)}")
