---
title: ESA WorldCover 10 m (v200, 2021)
dataset_id: esa-worldcover
publisher: European Space Agency (with VITO and partners)
measures: Land cover in 11 classes at 10 m, from Sentinel-1 and Sentinel-2
geography: Global; 10 m grid
years: 2020 (v100) and 2021 (v200)
licence: CC BY 4.0
access: open
access_method: Download from the WorldCover site, Zenodo, AWS open data or Earth Engine
url: https://doi.org/10.5281/zenodo.7254221
used_by_scripts: []
last_checked: '2026-12-15'
draft: false
---

## What it measures

The main land cover in each 10 m cell (built-up, trees, grassland, cropland, water and others,
11 classes in all, following the FAO land cover classification). Source: the
[Zenodo record](https://zenodo.org/records/7254221) for v200, published 28 October 2022.

## Coverage

Global, for 2020 and 2021 only. It is a snapshot, not a time series.

## Licence and access

Open under CC BY 4.0. Cite Zanaga et al. (2022), *ESA WorldCover 10 m 2021 v200*,
doi:[10.5281/zenodo.7254221](https://doi.org/10.5281/zenodo.7254221).

## Known problems

- The 2020 and 2021 maps used different algorithms, so differences between them are not
  reliable change.
- Only two years, so for change over time use [GHSL](ghsl.md) instead.

## How this workspace uses it

Not used by a script yet. At 10 m it shows the green and open land left around a campus far
better than GHSL's 100 m grid, which suits the "recreational land" and open-space questions
raised for Kota and Delhi's coaching areas.

*Note added by Claude, 15 Dec 2026; needs your review.*
