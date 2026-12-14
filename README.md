# Campus & City — research workspace

A Quarto website and data workspace for a PhD-scale project on how universities, colleges and
coaching centres reshape the urban areas around them, in India and internationally.
It holds the atlas, data catalogue, case studies, literature, theory map, glossary, idea log,
field notes and methods kit.

The site rebuilds and publishes itself to GitHub Pages whenever `main` changes.

## Repo layout

| Path | What's in it |
|---|---|
| `config/sites.yaml` | Every study site and its anchor points. Edit to add sites. |
| `config/atlas.yaml` | Ring sizes, OSM feature groups, countries covered by the Tier 2 atlas. |
| `config/radar.yaml` | Keywords for the Monday OpenAlex radar. |
| `config/taxonomy.yaml` | Allowed theme and region tags. |
| `_templates/` | One Markdown template per content type (never published). |
| `atlas/`, `cases/`, `data-catalogue/`, `literature/`, `radar/`, `theory/`, `glossary/`, `ideas/`, `fieldnotes/`, `methods/`, `about/` | Site sections. |
| `scripts/` | Python scripts that build data files and run the quality checks. |
| `data/derived/` | Small generated files the site loads (each under 5 MB). |
| `data/raw/` | Large downloads. Git-ignored; rebuilt by scripts. |
| `references/references.bib` | Bibliography for `[@key]` citations. |
| `.github/workflows/` | Publish, quality checks (and from phase 2–3, atlas, Zotero sync, radar). |

## Editing from a tablet

Use the GitHub app or github.com in a browser. Each change you commit to `main` rebuilds the
site in about a minute or two.

- **Add a site:** open `config/sites.yaml`, tap the pencil, copy an existing entry, change the
  `id`, name, location and anchors, and commit. For a Tier 1 site also add a case page (below).
- **Add a case page:** copy `_templates/case-study.qmd` into `cases/<site-id>.qmd`.
- **Add a paper note:** copy `_templates/paper-note.md` into `literature/notes/<ZOTERO_KEY>.md`,
  where the key is the 8-character Zotero item key (in Zotero: right-click → copy item link, the
  last part of the link).
- **Add an idea:** copy `_templates/idea.md` into `ideas/<short-name>.md`. It stays a draft
  (unpublished) until you set `draft: false`. Change `status:` to `open`, `exploring`,
  `parked` or `dropped` to move it between groups on the Idea log.
- **Add a field note:** copy `_templates/field-note.md` into `fieldnotes/FN-YYYYMMDD-SITE-NN.md`.
  Use respondent IDs only. The quality check fails on anything that looks like a phone or email.
- **Hide any page:** add `draft: true` to its front-matter.

To create a file: open the folder → **Add file → Create new file** → paste the template → **Commit changes**.

## Running things on a computer

```bash
pip install -r requirements.txt
python scripts/build_sites.py        # sites.yaml -> data/derived/sites.geojson + sites.csv
python scripts/check_repo.py         # the same quality checks the Action runs
quarto preview                       # live local preview (shows drafts)
quarto render                        # full build into _site/ (drafts left out)
```

Quarto: <https://quarto.org/docs/get-started/> (or `pip install quarto-cli`).

### Rerunning the data scripts

Phase 2 adds the atlas scripts (OpenStreetMap counts per ring) and phase 5 the change-over-time
scripts (GHSL built-up area, VIIRS night lights). Each one downloads what it needs into
`data/raw/` and writes only small summaries to `data/derived/`. They also run as GitHub Actions
that you can start from the **Actions** tab → choose the workflow → **Run workflow**.
Exact commands are added here as each script lands.

### Adding a country to the Tier 2 atlas

Add its ISO code to `tier2.wikidata_countries` in `config/atlas.yaml` and rerun the atlas
workflow (phase 2 onward).

### Changing radar keywords

Edit `config/radar.yaml`. The Monday run picks up the new list (phase 3 onward).

## Quality checks

`.github/workflows/checks.yml` runs on every push:

- **Fails** on files over 5 MB, any PDF, phone numbers or emails in `fieldnotes/`, a broken
  `sites.yaml`, or broken internal links.
- **Warns** on case-study facts without a citation, unverified references, missing front-matter
  fields, and broken external links.

## Moving the site to another host

All links are relative, so the built `_site/` folder works from any address or subfolder.

1. Run `quarto render` (or download the `github-pages` artifact from the latest
   **Build and publish site** run in the Actions tab; it's a tar of `_site/`).
2. Copy the contents of `_site/` to the new host's web folder (for example a
   `public_html` directory on an institute server).
3. Optionally turn off GitHub Pages in the repo's Settings → Pages.

Nothing on the site needs a server-side language or database.

## Content rules

- No identifiable field data: no names, phone numbers, emails or addresses of respondents.
- No copyrighted PDFs: link papers by DOI or publisher page.
- Every fact on a case-study page carries a citation.
- References are checked against OpenAlex or Crossref; unverified ones are flagged.
- Large raw data is never committed; committed files stay under 5 MB.

## Licences

Map data © OpenStreetMap contributors (ODbL). Other sources are listed on the site under
About → Sources and licences, and on each dataset's page.
