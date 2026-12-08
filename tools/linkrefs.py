"""Turn rule, chapter and appendix references in the text into links.

Used by the site build (tools/hooks.py) and the PDF build (tools/build_pdf.py), so the
Markdown sources stay plain: "as per Rule 3.24.5" links to 3.24.5 wherever it is.

A dotted number is linked only when that rule actually exists. Two-part numbers (4.7)
also need a word such as "Rule", "Chapter" or "see" just before them, so that scores,
distances and calibres (50.7, 1.5 m, 7.62) are never linked.
"""
import re
from pathlib import Path

RULE_DEF = re.compile(r'(?:id="|\{ #)(\d{1,2}(?:\.\d{1,2}){1,5})(?:"| \})')
TITLE = re.compile(r'^title: "(Chapter (\d+)|Appendix ([A-Z])) ', re.M)

NUM = r"\d{1,2}(?:\.\d{1,2}){1,5}"
UNITS = r"\s?(?:mm|cm|kg|kilo|pound|lb|inch|m\b|g\b|gr\b|grain|power|x\b|yds?\b|yard|metre|meter|%|sec|min|MOA|moa)"
RULE_RE = re.compile(rf"(?<![\d.\w$])(?P<num>{NUM})(?![\d.]\d|\d|{UNITS})")
# words that make a two-part number a rule reference (looked for just before it)
CONTEXT = re.compile(
    r"(?:\b(?:[Rr]ules?|RULES?|[Ss]ections?|[Pp]aragraphs?|[Pp]aras?|[Cc]hapters?|[Ss]ee|per|under|with|in|of|to|and|or|by):?"
    r"\s+(?:current\s+)?(?:[Rr]ule\s+)?|(?:\d\.\d{1,2}[a-z]?|\)),?\s+(?:and|or|to|–|-)?\s*|[–-]\s?)$"
)
SKIP_BEFORE = re.compile(r"(?:score\s+of|scores?\s+|total\s+of|V\s?|version\s+|V-?bulls?\s+)$", re.I)
CHAP_RE = re.compile(r"\b(?P<word>[Cc]hapter|CHAPTER)\s+(?P<n>\d{1,2})\b(?!\.\d)")
APP_RE = re.compile(r"\b(?P<word>[Aa]ppendix|APPENDIX|[Aa]nnex)\s+(?P<n>[A-N])\b")

SKIP_TAGS = ("a", "code", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "script", "style", "title")


def build_index(docs: Path, prefix="ssr"):
    """rule id -> page path, chapter number -> page path, appendix letter -> page path."""
    rules, chapters, appendices = {}, {}, {}
    for p in sorted((docs / prefix).rglob("*.md")):
        rel = p.relative_to(docs).as_posix()
        text = p.read_text(encoding="utf-8")
        for m in RULE_DEF.finditer(text):
            rules.setdefault(m.group(1), rel)
        t = TITLE.search(text)
        if t and t.group(2):
            chapters.setdefault(t.group(2), rel)
        elif t and t.group(3):
            appendices.setdefault(t.group(3), rel)
    return rules, chapters, appendices


def exists(num, rules):
    return num in rules


def _link_text(text, href_for):
    out, pos = [], 0
    spans = []
    for m in RULE_RE.finditer(text):
        num = m.group("num")
        before = text[max(0, m.start() - 40):m.start()]
        if SKIP_BEFORE.search(before):
            continue
        if num.count(".") == 1 and not CONTEXT.search(before):
            continue
        href = href_for("rule", num)
        if href:
            spans.append((m.start(), m.end(), href, f"Rule {num}"))
    for m in CHAP_RE.finditer(text):
        href = href_for("chapter", m.group("n"))
        if href:
            spans.append((m.start(), m.end(), href, None))
    for m in APP_RE.finditer(text):
        if m.group("word").lower() == "annex":
            continue
        href = href_for("appendix", m.group("n"))
        if href:
            spans.append((m.start(), m.end(), href, None))
    spans.sort()
    for s, e, href, title in spans:
        if s < pos:
            continue
        out.append(text[pos:s])
        t = f' title="{title}"' if title else ""
        out.append(f'<a class="rule-ref" href="{href}"{t}>{text[s:e]}</a>')
        pos = e
    out.append(text[pos:])
    return "".join(out)


TOKEN = re.compile(r"(<[^>]+>)")


def link_html(html, href_for):
    """Link references in the text parts of an HTML fragment, leaving links, code and headings alone."""
    parts = TOKEN.split(html)
    skip = []  # stack of tag names we are inside that must not be linked
    for i, part in enumerate(parts):
        if part.startswith("<"):
            m = re.match(r"<(/?)([a-zA-Z0-9]+)", part)
            if not m:
                continue
            closing, tag = m.group(1) == "/", m.group(2).lower()
            # old-numbering references, and anything marked class="no-ref", are never linked
            is_former = tag == "span" and ("former-ref" in part or "no-ref" in part)
            if closing:
                if skip and skip[-1] == tag:
                    skip.pop()
            elif tag in SKIP_TAGS or is_former:
                if not part.endswith("/>"):
                    skip.append(tag)
            elif tag == "span" and skip and skip[-1] == "span":
                skip.append("span")  # nested span inside a former-ref
            continue
        if not skip and part.strip():
            parts[i] = _link_text(part, href_for)
    return "".join(parts)
