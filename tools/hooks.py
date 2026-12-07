"""MkDocs hooks: regenerate the rule health check, link rule references, and write redirect pages for old addresses."""
import html
import posixpath
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import linkrefs  # noqa: E402

_INDEX = {}


def on_pre_build(config, **kwargs):
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_rules.py"), "--write-report"],
        cwd=ROOT, check=False, capture_output=True,
    )
    rules, chapters, appendices = linkrefs.build_index(Path(config["docs_dir"]))
    _INDEX.update(rule=rules, chapter=chapters, appendix=appendices)


def _url(rel, use_dir_urls):
    stem = rel[:-3]
    if not use_dir_urls:
        return stem + ".html"
    return (stem[:-5] if stem.endswith("index") else stem + "/")


def on_page_content(html_text, page, config, **kwargs):
    """Link every reference to a rule, chapter or appendix to where it is defined."""
    if not page.file.src_uri.startswith("ssr/") and not page.file.src_uri.startswith("about/"):
        return html_text
    use_dir = config["use_directory_urls"]
    here = page.url  # e.g. "ssr/chapter-04-.../"
    here_dir = here if here.endswith("/") else posixpath.dirname(here) + "/"

    def href_for(kind, key):
        rel = _INDEX.get(kind, {}).get(key)
        if not rel:
            return None
        target = _url(rel, use_dir)
        anchor = f"#{key}" if kind == "rule" else ""
        if target == here:
            return anchor or "#"
        return posixpath.relpath(target or ".", here_dir.rstrip("/") or ".") + ("/" if use_dir and not target.endswith(".html") else "") + anchor

    return linkrefs.link_html(html_text, href_for)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Moved</title><meta name="robots" content="noindex">
<script>
(function () {{
  var to = "{to}", from = "{a}", repl = "{b}";
  var hash = window.location.hash;
  if (from && hash.indexOf("#" + from) === 0) hash = "#" + repl + hash.slice(1 + from.length);
  window.location.replace(to + hash);
}})();
</script>
<meta http-equiv="refresh" content="0; url={to}">
</head><body>This page has moved to <a href="{to}">{to}</a>.</body></html>
"""


def on_post_build(config, **kwargs):
    redirects = yaml.safe_load((ROOT / "data" / "redirects.yml").read_text(encoding="utf-8")) or []
    site = Path(config["site_dir"])
    for r in redirects:
        src = site / r["from"] / "index.html"
        if src.exists():
            continue  # never overwrite a real page
        depth = r["from"].strip("/").count("/") + 1
        to = "../" * depth + r["to"]
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(PAGE.format(to=html.escape(to), a=r["anchor_from"], b=r["anchor_to"]), encoding="utf-8")
