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

### Rerunning the atlas (OpenStreetMap counts and Wikidata institutions)

The easy way, from the tablet: **Actions** tab → **Atlas data** → **Run workflow**. Leave
"country" empty to redo every country in `config/atlas.yaml`, or type one code such as `IN`.
It also runs by itself on the 1st of each month. The India run took about an hour on 14 Dec 2026. It saves
the new numbers to `data/derived/` and rebuilds the site.

On a computer (Linux or macOS):

```bash
sudo apt install osmium-tool          # macOS: brew install osmium-tool
pip install -r requirements.txt -r requirements-atlas.txt
python scripts/build_sites.py         # refresh the site points
python scripts/tier2_wikidata.py      # Indian institutions with an AISHE code, from Wikidata
python scripts/osm_atlas.py --country IN   # downloads the India extract (about 1.5 GB) into data/raw/osm/
python scripts/osm_atlas.py --country IN --no-download   # recount with the extract you already have
```

Outputs:

- `data/derived/atlas_counts.csv`: one row per point and ring, one column per feature group.
- `data/derived/tier2_IN.csv`: the institution list, with a `usable` column and a note on
  why a point was left out of the counts.
- `data/derived/point_check.csv`: for each site anchor, the nearest OpenStreetMap features
  whose name matches it, with distances. Use it to correct points in `config/sites.yaml`.
- `data/derived/atlas_meta.json`: pull dates and totals, shown on the atlas page.

To change what counts as a coaching centre, a PG and so on, edit `osm_categories` in
`config/atlas.yaml`. Each line is either a tag (`amenity=library`, `shop=stationery|copyshop`)
or a name pattern (`name~"coaching|classes"`).

Phase 5 adds the change-over-time scripts (GHSL built-up area, VIIRS night lights) here.

### Adding a country to the atlas

1. Add the country to `countries` in `config/atlas.yaml` with its Geofabrik extract link
   (find it on <https://download.geofabrik.de/>). For a big country, pick a region extract.
2. Add its sites to `config/sites.yaml`.
3. Run **Atlas data** with that country code.

Only India has an institution layer from Wikidata so far (`tier2_wikidata: true`).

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

Map data and atlas counts © OpenStreetMap contributors (ODbL; `data/derived/atlas_counts.csv` is a derived database under the same licence). Institution list from Wikidata (CC0). Other sources are listed on the site under
About → Sources and licences, and on each dataset's page.
