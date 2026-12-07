"""MkDocs hooks: regenerate the rule health check, and write redirect pages for old addresses."""
import html
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def on_pre_build(config, **kwargs):
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_rules.py"), "--write-report"],
        cwd=ROOT, check=False, capture_output=True,
    )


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
