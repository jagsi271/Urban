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
- **Add a glossary term:** copy `_templates/glossary-term.md` into `glossary/<term>.md`. Cite only
  keys that are in `references/references.bib` (the quality check warns otherwise). When you have
  checked a term, change `review_status: needs my review` to `approved`. Same for theory pages.
- **Add a survey, guide or checklist:** copy `_templates/method.md` into the matching folder under
  `methods/` (`surveys/`, `interview-guides/`, `consent/`, `observation/`, `howto/`).
- **Hide any page:** add `draft: true` to its front-matter.

To create a file: open the folder → **Add file → Create new file** → paste the template → **Commit changes**.

## Home page and workspace tools

The home page is a dashboard. Its counts, the latest radar items, recently updated pages and the
"waiting for your review" list come from `data/derived/dashboard.json`, which
`scripts/dashboard.py` rebuilds on every publish (from the repo and its git history).

Some things are saved in your browser (localStorage). Pins, quick notes and the reading list
can also be synced across devices: paste a GitHub key in **Sync across devices** on the home page
(steps in `about/editing.qmd`). They are then saved to `workspace/state.json` on the
`workspace-data` branch, which is public and has no workflows. The sync code is the second script
in `assets/workspace.html`.

- **Pin to home**: a button under every page title; pinned pages show on the home page.
- **Recently opened**: the last pages you opened in that browser.
- **Quick notes**: a notes box on the home page, with a button to download it as Markdown.
  Without sync, clearing the browser's site data deletes it, so download anything worth keeping into
  `ideas/` or `fieldnotes/`.
- **My reading list**: on Suggested readings, mark each work To read, Reading or Read, and filter
  the page by that.

- **Add a work** (`tools/add-work.qmd`, `assets/addwork.js`): paste a DOI to get the citation,
  BibTeX and RIS from Crossref (OpenAlex as fallback), add it to the reading list, or copy a line
  for `config/readings.yaml`. Runs in the browser; nothing is written to the repo.
- **Idea bank** (`tools/idea-bank.qmd`): suggested research questions, marked as needing your
  review. "Start this idea" opens GitHub with a prefilled `ideas/` page saved as `draft: true`.
- **Timeline** (`timeline/index.qmd`): dated rules and events in India, one source link per line.
- **Glossary flashcards** (`tools/flashcards.qmd`, `assets/flashcards.js`): built from
  `data/derived/glossary.json`, which `scripts/dashboard.py` writes from the glossary's `plain`
  lines. Scores stay in the browser.

Search opens with `/` or `s` from any page. Every page has an "Edit this page" link (bottom right)
that opens the file on GitHub.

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
"country" empty to redo every country in `config/atlas.yaml`, or type one code such as `IN`,
or several separated by commas (`GB,US`). It also runs by itself on the 1st of each month.
Each country is counted on its own runner at the same time, so a full run takes about as long
as the slowest country (India, about an hour on 14 Dec 2026). If one country fails, the others
are still saved and that country keeps its previous numbers; the run is marked as failed so you
notice. The Tier 2 lists come from Wikidata, which may limit queries to one a minute; the script
waits, so that step can take 20 minutes or more. It saves
the new numbers to `data/derived/` and rebuilds the site.

On a computer (Linux or macOS):

```bash
sudo apt install osmium-tool          # macOS: brew install osmium-tool
pip install -r requirements.txt -r requirements-atlas.txt
python scripts/build_sites.py         # refresh the site points
python scripts/tier2_wikidata.py      # institutions from Wikidata (India: AISHE list; elsewhere: near the Tier 1 sites)
python scripts/osm_atlas.py --country IN   # downloads the India extract (about 1.5 GB) into data/raw/osm/
python scripts/osm_atlas.py --country IN --no-download   # recount with the extract you already have
```

Outputs:

- `data/derived/atlas_counts.csv`: one row per point and ring, one column per feature group.
- `data/derived/tier2_<CC>.csv`: one institution list per country, with a `usable` column and
  a note on why a point was left out of the counts.
- `data/derived/point_check.csv`: for each site anchor, the nearest OpenStreetMap features
  whose name matches it, with distances. Use it to correct points in `config/sites.yaml`.
- `data/derived/atlas_meta.json`: pull dates and totals, shown on the atlas page.

To change what counts as a coaching centre, a PG and so on, edit `osm_categories` in
`config/atlas.yaml`. Each line is either a tag (`amenity=library`, `shop=stationery|copyshop`)
or a name pattern (`name~"coaching|classes"`).

### Rerunning change over time (built-up area and night lights)

From the tablet: **Actions** tab → **Change over time** → **Run workflow**. Leave "only"
empty for both measures, or type `ghsl` or `lights` for one. It also runs by itself every
15 February, after the new night-light year is usually out. It saves
`data/derived/change_over_time.csv` and `change_meta.json` and rebuilds the site. A full run takes about two and a half hours, nearly all of it downloading the GHSL tiles.

On a computer:

```bash
pip install -r requirements.txt -r requirements-atlas.txt
python scripts/build_sites.py
python scripts/change_over_time.py              # both measures; downloads tiles into data/raw/
python scripts/change_over_time.py --only ghsl  # built-up area only
python scripts/change_over_time.py --keep       # keep the downloaded files for a rerun
```

What it does, and the settings it reads (`change_over_time` in `config/atlas.yaml`):

- **Built-up area:** JRC GHSL GHS-BUILT-S, every five years from 1975 to 2025 (2025 is a
  projection). Built-up share of the 500 m, 1 km and 2 km rings.
- **Night lights:** the open harmonized DMSP and VIIRS series on figshare, every year from 1992.
  Mean brightness and the share of lit cells in the 1 km and 2 km rings.
- Points: Tier 1 site points. Set `points: tier1+tier2` to add the institution layers too
  (much slower).
- New night-light years: when the authors publish a new figshare version, change
  `figshare_article` only if the article number changes; the script reads the newest version.

The 500 m VIIRS series (EOG or NASA Black Marble) needs a free account, so it isn't used.
To add it: make the account, save its download token as a repository secret, and add a
reader for it to `scripts/change_over_time.py` next to `run_ntl`.

### Adding a country to the atlas

1. Add the country to `countries` in `config/atlas.yaml` with its Geofabrik extract link
   (find it on <https://download.geofabrik.de/>). For a big country, list region extracts
   instead (`extract:` takes a list; the US and UK entries show how). The parts are merged.
2. Set `tier2_wikidata: near_tier1` to pull institutions from Wikidata within
   `tier2.near_tier1_radius_km` (15 km) of the country's Tier 1 sites, or `false` for none.
   India uses `aishe`, the AISHE-coded list.
3. Add its sites to `config/sites.yaml`, then check the points in `point_check.csv`.
4. Run **Atlas data** with that country code, then **Change over time**.

### Connecting Zotero

The **Literature** workflow copies your Zotero library once a day (06:00 India time). It waits
until two repository secrets exist:

1. Sign in at zotero.org and open **Settings → Security** (zotero.org/settings/security). In the
   **Applications** section, the line "Your user ID for use in API calls is ……" gives your
   **user ID** (a number, not your user name).
2. On the same page choose **Create new private key**. Name it "Campus & City", tick
   **Allow library access** only, leave notes and write access off, and choose **Save Key**. Copy the
   key straight away.
3. In this repo on GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
   Add `ZOTERO_USER_ID` (the number) and `ZOTERO_API_KEY` (the key).
4. Open **Actions → Literature → Run workflow** to sync now, or wait for the next morning.

Optional: an OpenAlex API key (free, from openalex.org) as the secret `OPENALEX_API_KEY` raises
the daily allowance for reference checks and the radar. Without it the scripts use OpenAlex's free
no-key allowance and fall back to Crossref.

The site is public, so the Library page shows whatever the sync copies. To limit it, set
`collection:` in `config/literature.yaml` to one Zotero collection key, or tag items `private`.

### Seed reading list

`config/seed_candidates.yaml` lists candidate works (author, year, title, themes). When it changes,
the Literature workflow checks each one against OpenAlex and Crossref and writes
`literature/seed/seed-list.ris` and `.bib` from the matched records, plus
`data/derived/seed_check.csv` showing what matched and what didn't. To re-check everything, run
**Literature** with "Re-check the whole seed list" ticked. Import the `.ris` file with the Zotero desktop app,
**File → Import**; the items then sync to your other devices.

### Suggested readings

The Suggested readings page (Literature menu) is built by `scripts/readings.py` from
`config/readings.yaml`: a start-here path, core books, key papers by theme and related fields with
journals to watch. It names works by key. Seed-list keys are used only if the seed check verified them;
works not in the seed list go under `extras` and are checked against OpenAlex and Crossref the same way.
Anything that doesn't match is left off the page and listed in `data/derived/readings_check.csv`.
Edit the YAML and push; the Literature workflow re-checks and rebuilds the page. The verified extras
are in `literature/seed/readings-extra.ris` for Zotero.

The readings page also has **Indian and Global South cases** (checked like the rest) and
**Policy, law, theses and reports**, which are not in OpenAlex or Crossref. Each of those is
checked on the issuer's or repository's own page, and `checked` in `config/readings.yaml`
records the date.

### Reading notes

Copy `_templates/paper-note.md` to `literature/notes/<zotero-item-key>.md` and fill it in. The
Library links to it and the notes list picks it up.

### Weekly radar: how it runs

Nothing needs doing by hand. Every Monday at 06:30 India time GitHub runs the **Weekly radar**
workflow on its own servers: it searches OpenAlex, writes `radar/<date>.md`, commits it and rebuilds
the site. You don't need a computer on, and no one needs to start it.

**Changing the searches from the tablet:** open `config/radar.yaml` in the GitHub app or on
github.com, tap the pencil (Edit), change the lines under `keywords:` (one search per line; quotes
for phrases, AND / OR / NOT allowed) and commit. The next Monday run uses the new list. To see
results straight away, open **Actions → Weekly radar → Run workflow**.

**If the radar stops:** GitHub pauses scheduled workflows in a public repository after 60 days with
no activity in the repository. GitHub's documentation doesn't say whether the workflows' own
commits count as activity, so if you go two months without editing anything, check **Actions**
now and then. To turn a paused workflow back on: **Actions** tab → choose **Weekly radar** (and
**Literature**) in the list on the left → **Enable workflow**, then **Run workflow** once.
Any edit you commit, even a small one from the tablet, counts as activity.

### Case-study pages

Each Tier 1 site in `config/sites.yaml` has a page at `cases/<site-id>.qmd`.

- **Editing a page:** open it in the GitHub app or on github.com, tap the pencil, write, commit.
  Everything under *Timeline*, *Governance and regulation*, *Key literature*, *Open questions*
  and *My notes* is yours. Every fact needs a citation, footnote or link; leave `- TODO` until
  you have one.
- **Map, counts and founding years** are filled in automatically from the atlas and Wikidata
  each time the site is built. Don't type them into the page.
- **A checked founding year:** in `config/sites.yaml`, give the institution `founded: 1922` and
  `founded_source: "https://…"`. It replaces the unchecked Wikidata year on the page and in the
  comparison table. If Wikidata matched the wrong item, set `wikidata: Q…` to the right one.
- **A new Tier 1 site:** add it to `config/sites.yaml` with `tier: 1` and commit. The Institutions
  workflow then creates its page from the template and looks up founding years; existing pages
  are never overwritten. (On a computer: `python3 scripts/new_case_pages.py`.)
- **The comparison page** (`cases/compare.qmd`) needs no editing; it lists every Tier 1 site.

### Citing

Pages cite with `[@key]`, where `key` is an entry in `references/references.bib`. That file is
rebuilt by the Literature workflow from the seed list and the verified part of your Zotero library
(the Zotero citation key if you use Better BibTeX, otherwise author + year + first title word).

## Quality checks

`.github/workflows/checks.yml` runs on every push:

- **Fails** on files over 5 MB, any PDF, phone numbers or emails in `fieldnotes/`, a broken
  `sites.yaml`, or broken internal links.
- **Warns** on case-study facts without a citation, unverified references (Library and seed
  list), `[@key]` citations that aren't in `references/references.bib`, missing front-matter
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

Map data and atlas counts © OpenStreetMap contributors (ODbL; `data/derived/atlas_counts.csv` is a derived database under the same licence). Institution lists from Wikidata (CC0). Built-up area from the European Commission JRC GHSL
(reuse with acknowledgement); night lights from Li et al. (2020) on figshare. Other sources are listed on the site under
About → Sources and licences, and on each dataset's page.
