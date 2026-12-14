---
title: Wikidata
dataset_id: wikidata
publisher: Wikimedia Foundation and Wikidata contributors
measures: 'Structured facts about institutions: type, founding date, location, identifiers such as AISHE code'
geography: Global
years: Current
licence: CC0 (public domain)
access: open
access_method: Query service (SPARQL) at query.wikidata.org
url: https://www.wikidata.org/
used_by_scripts:
- scripts/tier2_wikidata.py
last_checked: '2026-12-14'
draft: false
---

## What it measures

Linked facts about each institution: its type, inception date, administrative area,
coordinates and identifiers such as the AISHE code
([property P6392](https://www.wikidata.org/wiki/Property:P6392)).

## Coverage

Uneven. A query on 14 December 2026 found 8,558 items in India classed as higher-education
institutions (or a subclass) with a coordinate. That is far fewer than the AISHE total.

## Licence and access

Data is CC0. The query service is free and needs no account.

## Known problems

- Coordinates are often a town centre, not the campus. The script only uses coordinates
  precise to about 110 m or better, and drops points shared by three or more institutions.
  Both limits can be changed in `config/atlas.yaml`.
- Founding dates and types are crowd-edited. Treat them as leads to check, not as sources
  for case pages.

## How this workspace uses it

`scripts/tier2_wikidata.py` builds the Tier 2 layer: Indian institutions with an AISHE code
and a usable coordinate, in `data/derived/tier2_IN.csv`.
