---
title: OpenStreetMap
dataset_id: openstreetmap
publisher: OpenStreetMap contributors (OpenStreetMap Foundation)
measures: 'Crowd-mapped features: shops, eateries, hostels, libraries, coaching centres, bus stops, land use'
geography: Global
years: Current snapshot (updated daily)
licence: ODbL 1.0
access: open
access_method: Country extracts from Geofabrik (daily); Overpass API for small queries
url: https://www.openstreetmap.org/copyright
used_by_scripts:
- scripts/osm_atlas.py
last_checked: '2026-12-14'
draft: false
---

## What it measures

Whatever volunteers and companies have mapped: points of interest, buildings, roads and
land-use areas, with tags such as `amenity=library` or `shop=copyshop`.

## Coverage

Global, but very uneven. Data is licensed under the Open Database License
([OSM copyright page](https://www.openstreetmap.org/copyright)). Geofabrik's country extracts
are updated daily and carry the same licence
([Geofabrik download server](https://www.geofabrik.de/data/download.html)).

## Licence and access

Free. Credit "© OpenStreetMap contributors" and note that the data is under ODbL. Derived
databases must keep the same licence, so `data/derived/atlas_counts.csv` is ODbL too.

## Known problems

- **Uneven mapping in India.** PGs, reading rooms, photocopy shops and coaching centres are
  often not mapped, or are mapped as a plain building with a name. A low count may mean
  "not mapped", not "not there".
- Feature groups partly rely on **name matching** (for example "PG", "xerox", "coaching"),
  which catches some wrong features and misses others. The patterns are in
  `config/atlas.yaml`.
- Mapping effort differs between cities, so compare counts between sites with care. Changes
  over time can reflect mapping campaigns as much as real change.
- The public Overpass server (overpass-api.de) refuses queries from GitHub's runners, so the
  atlas uses Geofabrik extracts instead.

## How this workspace uses it

`scripts/osm_atlas.py` downloads the India extract, keeps the tags in `config/atlas.yaml`,
and counts features in 500 m, 1 km and 2 km rings around every atlas point. It also measures
the share of each ring mapped as residential or commercial land use. Results are in
`data/derived/atlas_counts.csv`, with the OSM snapshot date in `data/derived/atlas_meta.json`.
