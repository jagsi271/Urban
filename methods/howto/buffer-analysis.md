---
title: "How-to: buffer (ring) analysis"
kind: howto
audience: researcher
form_language: en
draft: false
---

## What it is

Draw rings of fixed radius around a point (a campus gate, a coaching cluster) and count or
measure what falls inside each ring. The atlas uses 500 m, 1 km and 2 km. See the
[glossary entry](../../glossary/buffer-analysis.md).

## The quick way: use the atlas

Tap a point on the [atlas](../../atlas/index.qmd) to see the rings and counts, or download
`data/derived/atlas_counts.csv` (one row per point and ring). The rings are drawn with distances
measured on the ground, not in degrees, so a 1 km ring is 1 km everywhere.

## Doing it yourself in Python

```bash
pip install geopandas shapely pyproj
```

```python
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

# 1. Points: one row per site point, in longitude/latitude (EPSG:4326)
pts = gpd.GeoDataFrame(
    {"point_id": ["mukherjee-nagar-1"]},
    geometry=[Point(77.2085, 28.7060)],   # example coordinates, use config/sites.yaml
    crs="EPSG:4326",
)

# 2. Project to metres. UTM zone 43N suits Delhi; use pts.estimate_utm_crs() elsewhere.
utm = pts.estimate_utm_crs()
pts_m = pts.to_crs(utm)

# 3. Rings: concentric buffers, or "donuts" if you want 0-500, 500-1000, 1000-2000 m bands.
rings = []
for r in (500, 1000, 2000):
    g = pts_m.copy()
    g["radius_m"] = r
    g["geometry"] = pts_m.buffer(r, resolution=64)
    rings.append(g)
rings = gpd.GeoDataFrame(pd.concat(rings), crs=utm)

# 4. Features (for example shops from an OpenStreetMap export, or your own street audit)
shops = gpd.read_file("my_shops.geojson").to_crs(utm)
joined = gpd.sjoin(shops, rings, predicate="within")
counts = joined.groupby(["point_id", "radius_m"]).size().unstack(fill_value=0)
print(counts)
```

## Choices to report

- **Where the point is.** A gate, a building centroid and a cluster centre give different answers.
  Note which, and check it on a map (the atlas marks unchecked points).
- **Cumulative or bands.** The atlas reports cumulative rings (the 2 km ring includes the 1 km ring).
  Use bands for distance-decay comparisons.
- **Straight line or network.** Rings ignore rivers, walls, rail lines and campus fences. For walking
  catchments, build an isochrone on the street network instead (for example with OSMnx).
- **Overlapping sites.** Rings around nearby points overlap; don't add their counts together.
- **Density, not totals.** Divide by ring area (or by land area, excluding water) when comparing
  rings of different sizes.
