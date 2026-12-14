---
title: Harmonized DMSP and VIIRS night-time lights, 1992–2024
dataset_id: night-lights-harmonized
publisher: Li, Zhou, Zhao and Zhao (figshare)
measures: Yearly night-time brightness on the DMSP scale (0 to 63)
geography: Global; 30 arc-second grid (about 1 km)
years: 1992–2024, yearly (2014 onwards converted from VIIRS)
licence: Not stated on the figshare record (the paper is CC BY)
access: open
access_method: Direct download from figshare, no account
url: https://doi.org/10.6084/m9.figshare.9828827.v10
used_by_scripts:
- scripts/change_over_time.py
last_checked: '2026-12-14'
draft: false
---

## What it measures

How bright the ground is at night in each year, on the 0 to 63 scale of the older DMSP
satellites. Years up to 2013 are calibrated DMSP data. From 2014 the values are VIIRS data
converted to look like DMSP, so the whole run from 1992 can be read as one series.

## Coverage

Global, about 1 km cells, every year from 1992 to 2024 (version 10 on figshare).

## Licence and access

Open download from figshare with no account. The figshare record states no licence (checked through its API on 14 December 2026); the paper is open access under CC BY. Cite both when you use it. Cite the data as: Li, X., Zhou, Y.,
Zhao, M. and Zhao, X. (2020), "A harmonized global nighttime light dataset 1992–2018",
*Scientific Data* 7, 168, doi:[10.1038/s41597-020-0510-y](https://doi.org/10.1038/s41597-020-0510-y) (checked against OpenAlex on 14 December 2026), and the figshare record
doi:[10.6084/m9.figshare.9828827.v10](https://doi.org/10.6084/m9.figshare.9828827.v10).

## Known problems

- Cells are about 1 km wide, so the 1 km ring holds only a few cells. Read the 2 km ring.
- The DMSP scale tops out at 63, so city centres saturate and growth there is hidden.
- The joint between 2013 and 2014 is a model, not a measurement. A jump at 2014 may be the
  sensor change. The charts mark it.
- Bright highways, malls and stadiums can dominate a ring.

## How this workspace uses it

`scripts/change_over_time.py` reads every year's file and, for each Tier 1 point, works out the
mean brightness in the 1 km and 2 km rings and the share of cells brighter than 7, the cut-off
the authors suggest for lit areas. Files are deleted after use; only the summary table
`data/derived/change_over_time.csv` is kept.
