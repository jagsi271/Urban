---
title: Google Open Buildings (v3)
dataset_id: google-open-buildings
publisher: Google Research
measures: Building footprint polygons detected from satellite imagery, each with a confidence score
geography: Africa, South Asia (India included), South-East Asia, Latin America and the Caribbean
years: Imagery to May 2023 (v3); a separate temporal dataset is also published
licence: CC BY 4.0 or ODbL 1.0, at the user's choice
access: open
access_method: Tile download, Colab notebook, country files on HDX, Google Cloud bulk download, Earth Engine
url: https://sites.research.google/open-buildings/
used_by_scripts: []
last_checked: '2026-12-15'
draft: false
---

## What it measures

About 1.8 billion building outlines, each with a confidence score and a Plus Code for its centre.
There is no building type, height or address. Source: the
[Open Buildings site](https://sites.research.google/open-buildings/).

## Coverage

Large parts of the Global South, India included. Version 3 is the current one.

## Licence and access

Free. Users choose CC BY 4.0 or ODbL 1.0. The data comes as map tiles, a Colab notebook,
country files on the Humanitarian Data Exchange, a bulk bucket (polygons are about 178 GB, so
download by area) and an [Earth Engine collection](https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings_v3_polygons).

## Known problems

- Dense, attached buildings in urban villages and old cores often merge into one outline, so
  building counts there are low; area is more reliable than count.
- Low-confidence outlines should be filtered with the published score thresholds.

## How this workspace uses it

Not used by a script yet. It can fill gaps where OpenStreetMap buildings are sparse (most Indian
student neighbourhoods) and give building density inside the 500 m and 1 km rings. Keep only
summaries in the repo; the raw files are far over the 5 MB limit.

*Note added by Claude, 15 Dec 2026; needs your review.*
