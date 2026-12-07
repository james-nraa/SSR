#!/usr/bin/env python3
"""Build the PDF edition of the SSR straight from the Markdown pages.

The chapters listed in mkdocs.yml (under the rule sections of the nav) are
rendered in order with a print stylesheet: cover, contents, running footer
with the edition, and page numbers.

Usage: python tools/build_pdf.py OUTPUT.pdf "V9.0 (1 Jan 2027)"
"""
import html
import re
import sys
from datetime import date
from pathlib import Path

import markdown
import yaml
from weasyprint import HTML

sys.path.insert(0, str(Path(__file__).resolve().parent))
import linkrefs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SECTIONS = ("Standard Shooting Rules",)


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_multi_constructor("tag:yaml.org,2002:python/", lambda *a: None)


def nav_pages(nav, take=False):
    for item in nav:
        if isinstance(item, str):
            if take:
                yield item
        elif isinstance(item, dict):
            for key, val in item.items():
                inner = take or key in SECTIONS
                if isinstance(val, list):
                    yield from nav_pages(val, inner)
                elif inner and isinstance(val, str):
                    yield val


def render(rel, href_for=None):
    text = (DOCS / rel).read_text(encoding="utf-8")
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    if rel in ("legacy/rescinded.md", "ssr/former-numbering.md") or rel.endswith("index.md"):
        return None
    md = markdown.Markdown(extensions=["attr_list", "md_in_html", "tables", "admonition", "toc"])
    body = md.convert(text)
    # images are relative to the page's folder
    base = (DOCS / rel).parent
    body = re.sub(r'src="([^"]+)"', lambda m: f'src="{(base / m.group(1)).resolve().as_uri()}"', body)
    # internal links become in-document links where possible
    body = re.sub(r'href="[^"#]*\.md#([^"]+)"', r'href="#\1"', body)
    if href_for and rel.startswith("ssr/"):
        body = linkrefs.link_html(body, href_for)
    title = re.search(r"<h1[^>]*>(.*?)</h1>", body)
    return (title.group(1) if title else rel), body


CSS = """
@page { size: A4; margin: 18mm 17mm 20mm 17mm;
  @bottom-left { content: "NRAA Standard Shooting Rules — EDITION"; font: 8pt sans-serif; color: #555; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8pt sans-serif; color: #555; } }
@page :first { @bottom-left { content: none } @bottom-right { content: none } }
body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 10pt; line-height: 1.35; }
h1 { font-size: 16pt; page-break-before: always; color: #131e35; border-bottom: 2px solid #008948; padding-bottom: 4pt; }
h2 { font-size: 12pt; margin-top: 14pt; } h3 { font-size: 10.5pt; } h4 { font-size: 10pt; }
h2, h3, h4 { page-break-after: avoid; }
a { color: inherit; text-decoration: none; }
a.rule-num { font-weight: bold; margin-right: 4pt; }
a.rule-ref { color: #008948; }
p { margin: 4pt 0; orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; font-size: 7.5pt; }
th, td { border: 1px solid #999; padding: 2pt 3pt; vertical-align: top; }
th { background: #eee; } tr { page-break-inside: avoid; }
img { max-width: 48%; }
.cover { text-align: center; padding-top: 35mm; page-break-after: always; }
.cover .logo { width: 70mm; margin-bottom: 14mm; }
.cover h1 { color: #131e35; border-bottom: 3px solid #ffcb05 !important; display: inline-block; padding-bottom: 4pt; }
.cover h1 { page-break-before: avoid; border: none; font-size: 26pt; }
.toc h2 { page-break-before: always; } .toc ul { list-style: none; padding-left: 0; } .toc li { margin: 3pt 0; }
.toc a::after { content: leader(".") target-counter(attr(href), page); }
.admonition { border-left: 3px solid #888; padding: 2pt 8pt; background: #f6f6f6; }
"""


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "SSR.pdf")
    edition = sys.argv[2] if len(sys.argv) > 2 else "Draft"
    cfg = yaml.load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"), Loader=_Loader)
    parts, toc = [], []
    pages = list(nav_pages(cfg["nav"]))
    anchors = {rel: f"page-{n}" for n, rel in enumerate(pages)}
    index = dict(zip(("rule", "chapter", "appendix"), linkrefs.build_index(DOCS)))

    def href_for(kind, key):
        rel = index[kind].get(key)
        if not rel or rel not in anchors:
            return None
        return f"#{key}" if kind == "rule" else f"#{anchors[rel]}"

    for n, rel in enumerate(pages):
        r = render(rel, href_for)
        if not r:
            continue
        title, body = r
        anchor = f"page-{n}"
        toc.append(f'<li><a href="#{anchor}">{title}</a></li>')
        parts.append(f'<section id="{anchor}">{body}</section>')
    doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>NRAA SSR — {html.escape(edition)}</title></head><body>
<div class="cover"><img class="logo" src="assets/brand/nraa-logo.png" alt="NRAA"><h1>STANDARD SHOOTING RULES</h1>
<p style="font-size:13pt">National Rifle Association of Australia</p>
<p style="font-size:12pt">{html.escape(edition)}</p>
<p style="margin-top:60mm; font-size:8pt">Generated from the SSR library on {date.today():%d %B %Y}.<br>
&copy; National Rifle Association of Australia. For use by NRAA members and affiliated clubs.</p></div>
<div class="toc"><h2>Contents</h2><ul>{''.join(toc)}</ul></div>
{''.join(parts)}</body></html>"""
    css = CSS.replace("EDITION", edition.replace('"', "'"))
    HTML(string=doc.replace("</head>", f"<style>{css}</style></head>"), base_url=str(DOCS)).write_pdf(str(out))
    print("wrote", out)


if __name__ == "__main__":
    main()
