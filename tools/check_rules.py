#!/usr/bin/env python3
"""Rule health check for the SSR library.

Finds, across every page in docs/:
  * duplicate rule numbers (two rules sharing one number)
  * rule numbers out of sequence within a chapter
  * cross-references to rules that do not exist in the library
  * cross-references to chapters that have been rescinded or moved
  * references to appendices that do not exist

Known issues live in tools/baseline.json. CI fails only on issues that are NOT in
the baseline, so existing problems stay visible without blocking unrelated edits,
and nobody can add a new broken reference.

Usage:
  python tools/check_rules.py                 # print report, exit 1 on new issues
  python tools/check_rules.py --write-report  # also write docs/review/health-check.md
  python tools/check_rules.py --update-baseline
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASELINE = ROOT / "tools" / "baseline.json"
REGISTER = ROOT / "data" / "chapters.yml"

RULE_DEF = re.compile(r'(?:id="|\{ #)(\d{1,2}(?:\.\d{1,2}){0,5})(?:"| \})')
NUM = r"\d{1,2}(?:\.\d{1,2}){1,5}"
# a rule reference: keyword followed by a dotted number (not a calibre, weight or distance)
REF = re.compile(
    rf"\b(?:[Rr]ules?|[Ss]ection|per|under|of|in|see|See|to)\s+(?:current\s+)?(?:[Rr]ule\s+)?"
    rf"(?P<num>{NUM})(?:\.?\s?\([a-z]\))?(?P<range>[–-]\s?{NUM})?(?![\dx]|\s?(?:mm|kg|kilo|pound|lb|inch|m\b|g\b|grain|power|yds?|yard|metre|meter|%))"
)
CHAP_REF = re.compile(r"\b[Cc]hapter\s+(\d{1,2})(?:\.(\d{1,2}(?:\.\d{1,2})*))?\b")
APP_REF = re.compile(r"\bAPPENDIX\s+(\d{1,2}[a-e]?)\b|\bAppendix\s+(\d{1,2}[a-e]?)\b")


def load_register():
    return yaml.safe_load(REGISTER.read_text(encoding="utf-8"))


def pages():
    for p in sorted(DOCS.rglob("*.md")):
        rel = p.relative_to(DOCS).as_posix()
        # pages that describe the rules rather than state them are not checked
        if rel.startswith(("review/", "about/", "new-ssr/")) or rel in ("index.md", "legacy/index.md", "legacy/rescinded.md"):
            continue
        yield rel, p.read_text(encoding="utf-8")


def strip_code(text):
    return re.sub(r"```.*?```", "", text, flags=re.S)


def body_lines(text):
    """Lines of rule text, skipping front matter and headings' anchor syntax."""
    in_fm = False
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.strip() == "---":
            in_fm = not in_fm if i <= 1 or in_fm else in_fm
            continue
        if in_fm:
            continue
        yield i, ln


def run():
    reg = load_register()
    active = {str(c["chapter"]): c for c in reg["chapters"] if c["status"] == "active"}
    inactive = {str(c["chapter"]): c for c in reg["chapters"] if c["status"] != "active"}
    appendices = {str(a) for a in reg.get("appendices", [])}

    defined = defaultdict(list)  # num -> [(page, line)]
    order = defaultdict(list)    # chapter -> [(num, page, line)]
    texts = {}
    for rel, text in pages():
        texts[rel] = text
        for i, ln in body_lines(strip_code(text)):
            for m in RULE_DEF.finditer(ln):
                num = m.group(1)
                if ln.startswith("#") or "rule-num" in ln:
                    defined[num].append((rel, i))
                    order[num.split(".")[0]].append((num, rel, i))

    issues = []

    def containing_rule(rel, line):
        best = None
        for num, where in defined.items():
            for r, i in where:
                if r == rel and i <= line and (best is None or i > best[1]):
                    best = (num, i)
        return best[0] if best else None

    def add(kind, rel, line, num, msg):
        issues.append({"kind": kind, "page": rel, "line": line, "ref": num, "message": msg,
                       "rule": containing_rule(rel, line)})

    for num, where in defined.items():
        if len(where) > 1:
            for rel, i in where[1:]:
                add("duplicate", rel, i, num, f"Rule {num} is defined more than once (first at {where[0][0]} line {where[0][1]}).")

    def key(n):
        return [int(x) for x in n.split(".")]

    for chap, seq in order.items():
        for (a, _, _), (b, rel, i) in zip(seq, seq[1:]):
            if key(b) < key(a):
                add("sequence", rel, i, b, f"Rule {b} appears after {a} — numbering is out of order.")

    for rel, text in texts.items():
        for i, ln in body_lines(strip_code(text)):
            if ln.startswith("#"):
                continue
            plain = re.sub(r"<[^>]+>", " ", ln)
            plain = re.sub(r"\]\([^)]*\)", "]", plain)
            for m in REF.finditer(plain):
                nums = [m.group("num")]
                if m.group("range"):
                    nums.append(re.sub(r"^[–-]\s?", "", m.group("range")))
                for num in nums:
                    chap = num.split(".")[0]
                    if num in defined or any(d.startswith(num + ".") for d in defined):
                        continue  # exists, or is the parent of rules that exist (e.g. 24.7.3 -> 24.7.3.1)
                    if chap in inactive:
                        c = inactive[chap]
                        add("rescinded", rel, i, num,
                            f"Refers to {num}, but legacy Chapter {chap} ({c['title']}) was {c['status']} in {c['since']}. "
                            f"{c.get('note', '')}".strip())
                    elif chap in active:
                        add("missing", rel, i, num, f"Refers to {num}, which does not exist in Chapter {chap}.")
                    else:
                        add("missing", rel, i, num, f"Refers to {num}, but there is no Chapter {chap} in the library.")
            for m in CHAP_REF.finditer(plain):
                chap = m.group(1)
                if chap in inactive:
                    c = inactive[chap]
                    add("rescinded", rel, i, f"Chapter {chap}",
                        f"Refers to Chapter {chap} ({c['title']}), which was {c['status']} in {c['since']}. {c.get('note', '')}".strip())
                elif chap not in active:
                    add("missing", rel, i, f"Chapter {chap}", f"Refers to Chapter {chap}, which does not exist.")
            for m in APP_REF.finditer(plain):
                app = (m.group(1) or m.group(2)).lower()
                if app not in appendices:
                    add("missing", rel, i, f"Appendix {app}", f"Refers to Appendix {app}, which does not exist.")

    # de-duplicate identical findings on the same line
    seen, unique = set(), []
    for it in issues:
        k = (it["kind"], it["page"], it["line"], it["ref"])
        if k not in seen:
            seen.add(k)
            unique.append(it)
    return unique


def fingerprint(it):
    # line numbers move as text is edited, so the baseline matches on page + ref + kind
    return f'{it["kind"]}|{it["page"]}|{it["ref"]}'


LABEL = {
    "duplicate": "Duplicate rule number",
    "sequence": "Numbering out of order",
    "rescinded": "Reference to a rescinded or moved chapter",
    "missing": "Reference to a rule that does not exist",
}


def write_report(issues, new):
    out = [
        "---",
        "title: Rule health check",
        "---",
        "",
        "# Rule health check",
        "",
        "This page is generated automatically every time the library is built. It lists rule-numbering",
        "and cross-reference problems that a reader of the PDF would only find by accident.",
        "",
        f"**{len(issues)} issue(s)** found"
        + (f", of which **{len(new)} are new** since the baseline." if new else ", all already known (none new)."),
        "",
        '!!! info "How to fix one"',
        "    Click the page link, then the edit (pencil) icon at the top of the page. Fix the wording and",
        "    propose the change. The check re-runs on every proposal; once fixed, the issue disappears from",
        "    this list.",
        "",
    ]
    by_kind = defaultdict(list)
    for it in issues:
        by_kind[it["kind"]].append(it)
    for kind in ("rescinded", "missing", "duplicate", "sequence"):
        items = by_kind.get(kind)
        if not items:
            continue
        out += [f"## {LABEL[kind]} ({len(items)})", "", "| Where | Reference | Problem |", "|---|---|---|"]
        for it in items:
            page_link = "../" + it["page"] + (f'#{it["rule"]}' if it.get("rule") else "")
            fm = re.search(r'^title: "?(.*?)"?$', (DOCS / it["page"]).read_text(encoding="utf-8"), re.M)
            title = fm.group(1).split(" — ")[0] if fm else it["page"]
            where = f'Rule {it["rule"]}' if it.get("rule") else f'line {it["line"]}'
            out.append(f'| [{title}, {where}]({page_link}) | `{it["ref"]}` | {it["message"]} |')
        out.append("")
    (DOCS / "review").mkdir(exist_ok=True)
    (DOCS / "review" / "health-check.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-report", action="store_true")
    ap.add_argument("--update-baseline", action="store_true")
    args = ap.parse_args()

    issues = run()
    baseline = set(json.loads(BASELINE.read_text())) if BASELINE.exists() else set()
    if args.update_baseline:
        BASELINE.write_text(json.dumps(sorted({fingerprint(i) for i in issues}), indent=2) + "\n")
        print(f"Baseline updated: {len(issues)} known issue(s).")
        baseline = {fingerprint(i) for i in issues}
    new = [i for i in issues if fingerprint(i) not in baseline]
    fixed = baseline - {fingerprint(i) for i in issues}

    if args.write_report:
        write_report(issues, new)

    for it in issues:
        flag = "NEW " if it in new else "    "
        print(f'{flag}{it["page"]}:{it["line"]}: [{it["kind"]}] {it["message"]}')
    print(f"\n{len(issues)} issue(s); {len(new)} new; {len(fixed)} fixed since baseline.")
    if fixed:
        print("Fixed (remove from baseline with --update-baseline):")
        for f in sorted(fixed):
            print("  ", f)
    if new:
        print("::error::New rule-reference problems introduced — see above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
