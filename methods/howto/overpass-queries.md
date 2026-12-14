---
title: "How-to: Overpass queries for OpenStreetMap"
kind: howto
audience: researcher
form_language: en
draft: false
---

## What it is

[Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API) lets you ask OpenStreetMap for
features of a given kind near a place. Use it for quick checks and one-off maps. For counts at
many sites the atlas uses whole-country extracts instead, because the public Overpass servers
limit heavy use and refused GitHub's runners (see the [status page](../../about/status.qmd)).

## Try it in the browser

Open <https://overpass-turbo.eu>, paste a query, press **Run**, then **Export** to save GeoJSON.

### Coaching centres within 1 km of a point

```
[out:json][timeout:60];
(
  nwr(around:1000,28.7060,77.2085)["amenity"~"^(prep_school|training)$"];
  nwr(around:1000,28.7060,77.2085)["name"~"coaching|classes|tutorial|tuition|IAS|UPSC|NEET|JEE",i];
);
out center tags;
```

### PGs, hostels and student housing

```
[out:json][timeout:60];
(
  nwr(around:1000,28.7060,77.2085)["building"="dormitory"];
  nwr(around:1000,28.7060,77.2085)["amenity"="dormitory"];
  nwr(around:1000,28.7060,77.2085)["tourism"="hostel"];
  nwr(around:1000,28.7060,77.2085)["name"~"paying guest|\\bPG\\b|hostel",i];
);
out center tags;
```

### Photocopy and stationery

```
[out:json][timeout:60];
(
  nwr(around:1000,28.7060,77.2085)["shop"~"^(stationery|copyshop)$"];
  nwr(around:1000,28.7060,77.2085)["name"~"xerox|photocopy|photostat|stationer",i];
);
out center tags;
```

Replace the coordinates (latitude first) with a point from `config/sites.yaml`. The tags and name
patterns match the atlas groups in `config/atlas.yaml`, so results should agree with the atlas
for the same date.

## From Python

```python
import json, urllib.parse, urllib.request
q = open("query.overpassql").read()
req = urllib.request.Request(
    "https://overpass-api.de/api/interpreter",
    data=urllib.parse.urlencode({"data": q}).encode(),
    headers={"User-Agent": "campus-city-research/1.0"},
)
data = json.load(urllib.request.urlopen(req, timeout=120))
print(len(data["elements"]), "features")
```

Keep queries small (one site, a few kilometres), wait between requests, and cache results in
`data/raw/` rather than re-querying.

## Limits to keep in mind

- OpenStreetMap is uneven: a low count can mean "not mapped". Check against a
  [street frontage audit](../observation/street-frontage-audit.md).
- Name patterns only catch English or transliterated names. Add Hindi or other scripts if you
  need them (for example `"name"~"कोचिंग"`).
- Results change as people edit the map. Note the date of every query.
- Data © OpenStreetMap contributors, ODbL. Credit it wherever you show the results.
