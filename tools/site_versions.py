"""Publish the versions of the rules to the website (GitHub Pages, via mike).

    python tools/site_versions.py draft            # main: the draft, plus refresh the current version
    python tools/site_versions.py release v3.1 "Name of release"

Version numbers count changes to the RULES only. The current (latest) version is
rebuilt on every push to main with the latest website (layout, links, previews), but
its rule text always comes from the commit it was released from, so improving the
website never changes what a version's rules say.

Earlier versions are frozen: built once, from their own commit, then left alone.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"^v(\d+)\.(\d+)$")
# The rule text of a version. Everything else (theme, tools, home and about pages) comes
# from main when the current version is refreshed.
RULE_PATHS = ["docs/ssr", "data/chapters.yml", "data/redirects.yml", "docs/about/editions.md"]


def sh(*args, cwd=ROOT, check=True, capture=False):
    print("+", " ".join(args), flush=True)
    r = subprocess.run(args, cwd=cwd, check=check, text=True, capture_output=capture)
    return r.stdout.strip() if capture else r.returncode


def deployed():
    out = sh("git", "show", "origin/gh-pages:versions.json", check=False, capture=True)
    try:
        return {v["version"]: v for v in json.loads(out or "[]")}
    except json.JSONDecodeError:
        return {}


def released_versions():
    """Versions from GitHub releases tagged vX.Y, plus those recorded in data/site-versions.yml."""
    cfg = yaml.safe_load((ROOT / "data/site-versions.yml").read_text()) or {}
    known = {v["version"]: dict(v) for v in cfg.get("versions", [])}
    try:
        rel = json.loads(sh("gh", "release", "list", "--limit", "100", "--json", "tagName,name,isDraft",
                            capture=True) or "[]")
    except subprocess.CalledProcessError:
        rel = []
    for r in rel:
        m = TAG.match(r["tagName"])
        if m and not r["isDraft"]:
            v = f"{m.group(1)}.{m.group(2)}"
            known.setdefault(v, {"version": v, "replaces": []})
            known[v]["rules_from"] = r["tagName"]
            known[v].setdefault("title", f"V{v} — {r['name']}" if r["name"] else f"V{v}")
    return known


def vkey(v):
    return tuple(int(x) for x in v.split("."))


def build_tree(dest, rules_from, presentation_from=None):
    """Check out a tree to build from: all of `rules_from`, or the rule text of `rules_from`
    on top of `presentation_from` (normally main)."""
    sh("git", "worktree", "add", "--detach", str(dest), presentation_from or rules_from)
    if presentation_from:
        for p in RULE_PATHS:
            if sh("git", "cat-file", "-e", f"{rules_from}:{p}", check=False, cwd=dest) == 0:
                sh("git", "rm", "-rq", "--ignore-unmatch", p, cwd=dest)
                sh("git", "checkout", rules_from, "--", p, cwd=dest)


def deploy(tree, version, title, aliases=(), pdfs=None, label=None):
    if sh("mkdocs", "build", "--strict", "-q", "-d", str(tree / "_check"), cwd=tree, check=False) != 0:
        print(f"!! V{version} did not build; the published copy is left unchanged.")
        return False
    shutil.rmtree(tree / "_check", ignore_errors=True)
    sh("mike", "deploy", "--push", "--update-aliases", "--title", title, version, *aliases, cwd=tree)
    if pdfs is not None:
        pdf = Path(tempfile.mkdtemp()) / "SSR.pdf"
        if sh(sys.executable, "tools/build_pdf.py", str(pdf), label or title, cwd=tree, check=False) == 0:
            pdfs[version] = pdf
    return True


def add_pdfs(pdfs):
    if not pdfs:
        return
    wt = Path(tempfile.mkdtemp()) / "ghp"
    sh("git", "fetch", "-q", "origin", "gh-pages")
    sh("git", "worktree", "add", "-B", "gh-pages", str(wt), "origin/gh-pages")
    for v, pdf in pdfs.items():
        shutil.copy(pdf, wt / v / "SSR.pdf")
        sh("git", "add", "-f", f"{v}/SSR.pdf", cwd=wt)
    if sh("git", "diff", "--cached", "--quiet", cwd=wt, check=False) != 0:
        sh("git", "commit", "-qm", "Add PDFs: " + ", ".join(f"V{v}" for v in pdfs), cwd=wt)
        sh("git", "push", "-q", "origin", "gh-pages", cwd=wt)
    sh("git", "worktree", "remove", "--force", str(wt))


def main():
    mode = sys.argv[1]
    sh("git", "fetch", "-q", "--tags", "origin")
    sh("git", "fetch", "-q", "origin", "gh-pages", check=False)
    versions = released_versions()
    if mode == "release":
        m = TAG.match(sys.argv[2])
        if not m:
            sys.exit(f"Release tags must be vMAJOR.REVISION, e.g. v3.1 (got {sys.argv[2]}).")
    current = max(versions, key=vkey) if versions else None
    work = Path(tempfile.mkdtemp())
    pdfs = {}

    # 1. the draft (main as it stands)
    if mode == "draft":
        deploy(ROOT, "draft", "Draft (not approved)", pdfs=pdfs,
               label=subprocess.run(["date", "-u", "+Draft as at %d %b %Y — not an approved edition"],
                                    capture_output=True, text=True).stdout.strip())

    have = deployed()
    for v in sorted(versions, key=vkey):
        info = versions[v]
        is_current = v == current
        tree = work / v
        if is_current:
            # latest website, this version's rule text
            build_tree(tree, info["rules_from"], presentation_from="origin/main")
        elif v not in have:
            build_tree(tree, info["rules_from"])  # frozen: built once from its own commit
        else:
            if have[v].get("title") != info["title"]:
                sh("mike", "retitle", "--push", v, info["title"])
            continue
        aliases = ["latest"] if is_current else []
        deploy(tree, v, info["title"], aliases, pdfs=pdfs, label=info["title"])
        sh("git", "worktree", "remove", "--force", str(tree))

    # 2. old site names become redirects to the version that replaced them
    have = deployed()
    for v, info in versions.items():
        for old in info.get("replaces", []):
            if old in have and old != v:
                sh("mike", "delete", "--push", old)
            now = deployed()
            if v in now and old not in now[v].get("aliases", []):
                sh("mike", "alias", "--push", "--alias-type", "redirect", v, old, check=False)
    if current:
        sh("mike", "set-default", "--push", "latest")
    add_pdfs(pdfs)


if __name__ == "__main__":
    main()
