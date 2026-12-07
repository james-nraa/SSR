"""Publish the versions of the rules to the website (GitHub Pages, via mike).

    python tools/site_versions.py draft    # push to main: the draft, then sync the versions
    python tools/site_versions.py sync     # a release was published or edited, or the daily check

The site follows the GitHub releases page: the release marked "Latest" is the default
version; pre-releases are published as "(proposed)".

Version numbers count changes to the RULES only. The current version, and any proposed
version after it, are rebuilt with the latest website (layout, links, previews), but their
rule text always comes from the commit they were released from, so improving the website
never changes what a version's rules say. Earlier versions are frozen: built once, from
their own commit; only their look (logo, colours, fonts) follows the current site.
"""
import json
import os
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
RULE_PATHS = ["docs/ssr", "data/chapters.yml", "data/redirects.yml"]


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


def gh_json(path):
    repo = os.environ.get("GITHUB_REPOSITORY", "james-nraa/SSR")
    try:
        return json.loads(sh("gh", "api", f"repos/{repo}/{path}", capture=True) or "null")
    except subprocess.CalledProcessError:
        return None


def released_versions():
    """Versions on the GitHub releases page (tags vX.Y, or older tags mapped in
    data/site-versions.yml), and which one is marked Latest."""
    cfg = yaml.safe_load((ROOT / "data/site-versions.yml").read_text()) or {}
    known = {v["version"]: dict(v, prerelease=False, released=False) for v in cfg.get("versions", [])}
    by_tag = {v["release_tag"]: v["version"] for v in known.values() if v.get("release_tag")}
    releases = gh_json("releases?per_page=100") or []
    for r in releases:
        if r["draft"]:
            continue
        m = TAG.match(r["tag_name"])
        v = f"{m.group(1)}.{m.group(2)}" if m else by_tag.get(r["tag_name"])
        if not v:
            print(f"!! Release {r['tag_name']} is not a rules version (vX.Y) and is not mapped; ignored.")
            continue
        info = known.setdefault(v, {"version": v, "replaces": [], "rules_from": r["tag_name"]})
        info.setdefault("rules_from", r["tag_name"])
        info["title"] = (r["name"] or info.get("title") or f"V{v}").strip()
        info["prerelease"] = r["prerelease"]
        info["released"] = True
    for info in known.values():
        if info["prerelease"] and "(proposed)" not in info["title"]:
            info["title"] += " (proposed)"
    latest = gh_json("releases/latest")
    current = None
    if latest:
        m = TAG.match(latest["tag_name"])
        current = f"{m.group(1)}.{m.group(2)}" if m else by_tag.get(latest["tag_name"])
    if not current:  # no releases readable: the highest version that is not proposed
        settled = [v for v, i in known.items() if not i["prerelease"]]
        current = max(settled, key=vkey) if settled else None
    return known, current


def vkey(v):
    return tuple(int(x) for x in v.split("."))


def build_tree(dest, rules_from, presentation_from=None):
    """Check out a tree to build from: all of `rules_from`, or the rule text of `rules_from`
    on top of `presentation_from` (normally main)."""
    if presentation_from and sh("git", "cat-file", "-e", f"{rules_from}:docs/ssr", check=False) != 0:
        return False  # released before the single book: its pages don't fit the current site
    sh("git", "worktree", "add", "--detach", str(dest), presentation_from or rules_from)
    if presentation_from:
        for p in RULE_PATHS:
            if sh("git", "cat-file", "-e", f"{rules_from}:{p}", check=False, cwd=dest) == 0:
                sh("git", "rm", "-rq", "--ignore-unmatch", p, cwd=dest)
                sh("git", "checkout", rules_from, "--", p, cwd=dest)
    return True


STYLE_KEYS = ("theme", "extra_css", "extra_javascript", "extra")
# files that give a version the current look and make it installable/offline
STYLE_PATHS = ["docs/assets", "overrides", "tools/pwa_hook.py", "tools/sw_template.js"]
STYLE_HOOKS = ["tools/pwa_hook.py"]


def top_level_blocks(text):
    """Split a mkdocs.yml into its top-level keys, keeping each block's text as written."""
    blocks, key, buf = {}, None, []
    order = []
    for line in text.splitlines(keepends=True):
        m = re.match(r"^([A-Za-z_]+):", line)
        if m:
            if key is not None or buf:
                blocks[key] = "".join(buf)
                order.append(key)
            key, buf = m.group(1), []
        buf.append(line)
    blocks[key] = "".join(buf)
    order.append(key)
    return blocks, order


def restyle(tree, style_from="origin/main"):
    """Give a version that keeps its own pages the current look: logo, colours, fonts and
    page scripts, and the ability to install it as an app and read it offline. Only the
    theme settings, docs/assets and those page tools change; rule pages, navigation and
    everything else stay exactly as released."""
    for path in STYLE_PATHS:
        if sh("git", "cat-file", "-e", f"{style_from}:{path}", check=False, cwd=tree) == 0:
            sh("git", "checkout", style_from, "--", path, cwd=tree)
    new, _ = top_level_blocks(sh("git", "show", f"{style_from}:mkdocs.yml", capture=True) + "\n")
    old, order = top_level_blocks((tree / "mkdocs.yml").read_text(encoding="utf-8"))
    for k in STYLE_KEYS:
        if k in new:
            if k not in old:
                order.insert(order.index("theme") + 1 if "theme" in order else len(order), k)
            old[k] = new[k] if new[k].endswith("\n\n") else new[k] + "\n"
    hooks = old.get("hooks", "hooks:\n")
    for h in STYLE_HOOKS:
        if (tree / h).exists() and h not in hooks:
            hooks = hooks.rstrip("\n") + f"\n  - {h}\n\n"
    if "hooks" not in old:
        order.append("hooks")
    old["hooks"] = hooks
    (tree / "mkdocs.yml").write_text("".join(old[k] for k in order), encoding="utf-8")


def keep_pdf(version, pdfs):
    """mike replaces a version's folder, so keep its released PDF to put back afterwards."""
    pdf = Path(tempfile.mkdtemp()) / "SSR.pdf"
    r = subprocess.run(["git", "show", f"origin/gh-pages:{version}/SSR.pdf"], cwd=ROOT, capture_output=True)
    if r.returncode == 0:
        pdf.write_bytes(r.stdout)
        pdfs[version] = pdf


def deploy(tree, version, title, aliases=(), pdfs=None, label=None, quiet_fail=False):
    if sh("mkdocs", "build", "--strict", "-q", "-d", str(tree / "_check"), cwd=tree, check=False) != 0:
        if quiet_fail:
            print(f"V{version} pages predate the current layout: rebuilt with its own pages and the current look.")
        else:
            print(f"!! V{version} did not build; the published copy is left unchanged.")
        shutil.rmtree(tree / "_check", ignore_errors=True)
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
    mode = sys.argv[1] if len(sys.argv) > 1 else "sync"
    sh("git", "fetch", "-q", "--tags", "origin")
    sh("git", "fetch", "-q", "origin", "gh-pages", check=False)
    versions, current = released_versions()
    print(f"Versions: {', '.join(sorted(versions, key=vkey))}; current (Latest): {current}")
    work = Path(tempfile.mkdtemp())
    pdfs = {}

    if mode == "draft":
        deploy(ROOT, "draft", "Draft (not approved)", pdfs=pdfs,
               label=subprocess.run(["date", "-u", "+Draft as at %d %b %Y — not an approved edition"],
                                    capture_output=True, text=True).stdout.strip())

    have = deployed()
    for v in sorted(versions, key=vkey):
        info = versions[v]
        live = current is not None and vkey(v) >= vkey(current)  # current, or proposed after it
        tree = work / v
        built = False
        if live:
            # latest website, this version's rule text
            if build_tree(tree, info["rules_from"], presentation_from="origin/main"):
                built = deploy(tree, v, info["title"], pdfs=pdfs, label=info["title"], quiet_fail=True)
                sh("git", "worktree", "remove", "--force", str(tree))
            else:
                print(f"V{v} predates the single book: its own pages and rules, with the current look.")
        if not built:
            # rules and pages exactly as released, with the current look
            build_tree(tree, info["rules_from"])
            restyle(tree)
            if v in have:
                keep_pdf(v, pdfs)
                built = deploy(tree, v, info["title"])
            else:
                built = deploy(tree, v, info["title"], pdfs=pdfs, label=info["title"])
            sh("git", "worktree", "remove", "--force", str(tree))
            if not built:
                pdfs.pop(v, None)
                if v in have and have[v].get("title") != info["title"]:
                    sh("mike", "retitle", "--push", v, info["title"])

    # old site names become redirects to the version that replaced them
    for v, info in versions.items():
        for old in info.get("replaces", []):
            now = deployed()
            if old in now and old != v:
                sh("mike", "delete", "--push", old)
                now = deployed()
            if v in now and old not in now[v].get("aliases", []):
                sh("mike", "alias", "--push", "--alias-type", "redirect", v, old, check=False)

    # the release marked Latest on GitHub is the default
    now = deployed()
    if current in now and "latest" not in now[current].get("aliases", []):
        sh("mike", "alias", "--push", "--update-aliases", current, "latest")
    if current:
        sh("mike", "set-default", "--push", "latest", check=False)
    add_pdfs(pdfs)

    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"current={current or ''}\n")


if __name__ == "__main__":
    main()
