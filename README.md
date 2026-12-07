# NRAA Standard Shooting Rules — library (demonstration)

The Standard Shooting Rules kept as text, one page per chapter, instead of a PDF.
The website, search and PDF are all generated from the files in `docs/`.

> **Status:** demonstration. Published versions: V2.0 (1 Jan 2026), V2.1 (1 May 2026) and V3.0, the
> proposed single book (1 Jan 2027). Version numbers change only when the rules do; see
> `data/site-versions.yml`.
> The PDFs published by the NRAA remain authoritative.

## What it does

- **Every rule has a permanent link**, e.g. `/legacy/chapter-24-psr/#24.9.4`.
- **Changes are proposals** (pull requests): reviewers see exactly which words change and comment
  on the line, instead of managing tracked changes in a PDF.
- **Rule health check** (`tools/check_rules.py`) runs on every proposal and finds duplicate rule
  numbers, out-of-order numbering and references to rules or chapters that don't exist or have been
  rescinded. Existing problems are listed in `tools/baseline.json` and shown on the site; a proposal
  that adds a *new* problem is blocked.
- **Editions**: publishing a GitHub release `vX.Y` publishes that edition to the website's version
  menu and attaches the PDF to the release. `main` is always the draft.
- **PDF** is generated from the pages (`tools/build_pdf.py`), so it can never disagree with the website.

## Layout

```
docs/                 the rules (Markdown) and the about pages
  ssr/                Standard Shooting Rules: Chapters 1–25, Appendices A–N, rulings
  about/, review/     how the library works; generated rule health check
  review/             health-check page (generated)
data/chapters.yml     register of chapter numbers, including where each old chapter number went
data/redirects.yml    old page addresses, so old links keep working
data/site-versions.yml  rules versions published before V-numbering, and their old site names
tools/site_versions.py  publishes the versions to the website (run by the Publish workflow)
tools/check_rules.py  rule health check
tools/build_pdf.py    PDF edition
tools/import_new_ssr.py, tools/import_pdf.py  importers used for the 2026 editions (New SSR and old SSR PDFs)
tools/merge_v3.py     one-off merge of the old SSR chapters into the single V3.0 book
.github/workflows/fetch-source.yml  downloads a published SSR PDF from nraa.com.au for import
.github/              proposal form, PR checklist, CI workflows
```

## Run it locally

```bash
pip install -r requirements.txt
mkdocs serve                       # http://127.0.0.1:8000
python tools/check_rules.py        # health check
python tools/build_pdf.py SSR.pdf "Draft"
```

## Publishing the website

`.github/workflows/publish.yml` publishes to GitHub Pages using `gh-pages`
(Settings → Pages → *Deploy from a branch* → `gh-pages`). GitHub Pages for a **private**
repository needs a paid GitHub plan; until then set the repository variable
`PUBLISH_SITE=false` and download the built site and PDF from each workflow run.
