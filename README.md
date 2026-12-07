# NRAA Standard Shooting Rules — library (demonstration)

The Standard Shooting Rules kept as text, one page per chapter, instead of a PDF.
The website, search and PDF are all generated from the files in `docs/`.

> **Status:** demonstration. Contains the V9.0 legacy volume (draft, effective 1 Jan 2027),
> imported from the PDF. The PDF published by the NRAA remains authoritative.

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
  legacy/             V9.0 legacy volume: Chapters 16, 17, 22, 24 and appendices
  new-ssr/            New SSR Parts 1–8 (to be imported)
  review/             health-check page (generated)
data/chapters.yml     register of chapter numbers: active, rescinded or moved
tools/check_rules.py  rule health check
tools/build_pdf.py    PDF edition
tools/import_pdf.py   one-off importer used to create docs/legacy from the PDF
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
