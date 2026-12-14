---
title: "How-to: change over time with GHSL and night lights"
kind: howto
audience: researcher
form_language: en
draft: false
---

## What it is

Two satellite-based series show how the area around a site changed:

- **Built-up share** from the JRC [GHSL](../../data-catalogue/ghsl.md), every five years from 1975.
- **Night light** from the [harmonized DMSP and VIIRS series](../../data-catalogue/night-lights-harmonized.md), yearly from 1992.

The workspace already computes both for every Tier 1 point (`data/derived/change_over_time.csv`)
and draws them on each case page. This page explains how to read them and how to rerun or extend
the calculation.

## Reading a before-and-after comparison

1. Find the founding year of the institution (case page, "Institutions"). Prefer a checked year.
2. Pick the epochs either side. For GHSL that means the five-year steps (for a 2008 campus,
   compare 2005 with 2010 and 2020). For night light, compare a few years before with a few after.
3. Compare the change with a **reference area**: another ring of the same size in the same city
   but away from campuses. Cities grow everywhere; the question is whether growth near the site is
   faster. Add a reference point to `config/sites.yaml` with `tier: 2` and rerun.
4. Use the 2 km ring for night light (its cells are about 1 km) and any ring for GHSL (cells about 90 m).
5. Report differences, not single values, and say which years you compared.

## Rerunning or extending

See the README section "Rerunning change over time". To add points, add them to
`config/sites.yaml`; to change rings or years, edit `change_over_time` in `config/atlas.yaml`.

## Doing a single site by hand

```python
import rasterio, numpy as np
from rasterio.windows import from_bounds
lat, lon, r = 28.7060, 77.2085, 1000               # point and radius in metres
dlat = r / 111_320; dlon = r / (111_320 * np.cos(np.radians(lat)))
with rasterio.open("GHS_BUILT_S_E2020_GLOBE_R2023A_4326_3ss_V1_0_R{row}_C{col}.tif") as src:
    win = from_bounds(lon - dlon, lat - dlat, lon + dlon, lat + dlat, src.transform)
    a = src.read(1, window=win).astype(float)        # square metres built per cell
    t = src.window_transform(win)
rows, cols = np.indices(a.shape)
xs, ys = rasterio.transform.xy(t, rows, cols)
xs, ys = np.array(xs), np.array(ys)
d = 6_371_000 * 2 * np.arcsin(np.sqrt(np.sin(np.radians(ys - lat) / 2) ** 2 +
    np.cos(np.radians(lat)) * np.cos(np.radians(ys)) * np.sin(np.radians(xs - lon) / 2) ** 2))
share = 100 * a[d <= r].sum() / (np.pi * r ** 2)
print(f"built-up share within {r} m: {share:.1f}%")
```

Fill in the tile row and column from the GHSL tile schema; the script
`scripts/change_over_time.py` finds it for you.

## Pitfalls

- **Saturation.** Night light tops out at 63 in dense centres, so growth there is invisible.
- **Sensor change.** The night-light series joins two satellites at 2013/2014; treat a jump there with suspicion.
- **Modelled epochs.** GHSL epochs are modelled from images of different quality; small changes
  in a 500 m ring are near the noise level. 2025 is a projection.
- **Proxy, not process.** More light or more buildings near a campus does not show the campus caused
  them. Pair the numbers with documents, interviews and the street audits.
