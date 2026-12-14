---
title: GHSL built-up surface (GHS-BUILT-S R2023A)
dataset_id: ghsl
publisher: European Commission Joint Research Centre
measures: Square metres of built-up surface in each 100 m grid cell, with a non-residential share
geography: Global; 100 m grid
years: 1975–2030 in 5-year steps (2025 and 2030 are projections)
licence: Free reuse with acknowledgement (European Commission reuse notice)
access: open
access_method: Direct download from the JRC data catalogue; also in Google Earth Engine
url: https://data.jrc.ec.europa.eu/dataset/9f06f36f-4b11-47ec-abb0-4f8b7b1d72ea
used_by_scripts:
- scripts/change_over_time.py
last_checked: '2026-12-14'
draft: false
---

## What it measures

How much of each 100 m cell is covered by buildings. There are two layers: all built-up
surface, and built-up surface in mainly non-residential cells
([Earth Engine catalogue entry](https://developers.google.com/earth-engine/datasets/catalog/JRC_GHSL_P2023A_GHS_BUILT_S)).

## Coverage

Global, for 1975 to 2030 in 5-year steps. Values between the dates are interpolated, and
later years are projected.

## Licence and access

Open and free. Reuse is allowed if the source is acknowledged. Cite it as: Pesaresi, M. and
Politis, P. (2023), *GHS-BUILT-S R2023A*, European Commission JRC,
doi:[10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA](https://doi.org/10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA).

## Known problems

- Epochs are modelled, not observed every five years. Small changes inside a 2 km ring are
  near the limit of what the data can show.
- Dense low-rise housing, typical of urban villages like Ber Sarai or Katwaria Sarai, may be
  under-counted.

## How this workspace uses it

`scripts/change_over_time.py` (run by the **Change over time** Action) downloads the
10-degree tiles of the WGS84 version (3 arc-seconds, about 90 m cells) that cover the Tier 1
points, for every epoch from 1975 to 2025. For each point and ring (500 m, 1 km, 2 km) it adds
up the built-up square metres of the cells whose centres fall inside the ring and divides by
the ring's area. The result is a built-up share in per cent. Tiles are deleted after use; only
the summary table `data/derived/change_over_time.csv` is kept. 2025 is a projection and is
shaded on the charts. 2030 is left out.

Shown on each case page under "Timeline of urban change", in the atlas popups and on the
comparison page.
