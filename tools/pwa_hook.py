"""MkDocs hook: make each published version installable as an app and usable offline.

After the build it writes, at the root of the version:
  manifest.webmanifest  name, icons and colours used when the site is added to a home screen
  sw.js                 the service worker: saves every page of this version on the device,
                        so the rules open at the range with no signal
  offline.json          when this copy was built, shown to readers who are offline

The page list and a fingerprint of the content are baked into sw.js, so whenever a version
is republished, phones that installed it fetch the new copy in the background and show
"Rules updated".
"""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

SKIP_SUFFIXES = (".map", ".gz", ".pdf")
SKIP_PARTS = ("/lunr/min/", "/lunr/wordcut.js", "/lunr/tinyseg.js")


def on_post_build(config, **kwargs):
    site = Path(config["site_dir"])
    files, digest = [], hashlib.sha256()
    for p in sorted(site.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(site).as_posix()
        if rel in ("sw.js", "offline.json") or rel.endswith(SKIP_SUFFIXES) or any(s in "/" + rel for s in SKIP_PARTS):
            continue
        if rel.endswith("index.html"):
            url = rel[: -len("index.html")] or "./"
        else:
            url = rel
        files.append(url)
        digest.update(rel.encode())
        digest.update(p.read_bytes())
    build = digest.hexdigest()[:12]
    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    name = config.get("site_name", "NRAA Standard Shooting Rules")
    manifest = {
        "name": name,
        "short_name": "NRAA SSR",
        "description": config.get("site_description", ""),
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#131e35",
        "icons": [
            {"src": "assets/brand/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "assets/brand/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "assets/brand/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    (site / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (site / "offline.json").write_text(json.dumps({"build": build, "built": built}), encoding="utf-8")
    template = (Path(__file__).parent / "sw_template.js").read_text(encoding="utf-8")
    sw = (template.replace("__BUILD__", build).replace("__BUILT__", built)
          .replace("__FILES__", json.dumps(files + ["offline.json"], indent=0)))
    (site / "sw.js").write_text(sw, encoding="utf-8")
