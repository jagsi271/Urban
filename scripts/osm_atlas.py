#!/usr/bin/env python3
"""OpenStreetMap counts in 500 m / 1 km / 2 km rings around every atlas point.

Points come from config/sites.yaml (Tier 1 anchors) and data/derived/tier2_<CC>.csv
(Tier 2, made by scripts/tier2_wikidata.py). Feature groups and ring sizes come from
config/atlas.yaml.

How it works, per country:
  1. download the country's OpenStreetMap extract from Geofabrik into data/raw/osm/
     (about 1.5 GB for India; git-ignored, never committed)
  2. keep only the tags the atlas needs (osmium tags-filter) and export them (osmium export)
  3. sort every feature into the groups in config/atlas.yaml
  4. count features whose position (point, or centre of a building/area) falls in each ring,
     and measure the share of each ring covered by residential and commercial land use
  5. for Tier 1 anchors, list the nearest OSM features whose name matches the anchor, so
     the hand-entered coordinates can be checked

Writes (small, committed):
  data/derived/atlas_counts.csv   one row per point and ring
  data/derived/point_check.csv    OSM matches near each Tier 1 anchor
  data/derived/atlas_meta.json    data dates and totals

Needs the osmium command-line tool (apt install osmium-tool) and Python packages in
requirements-atlas.txt. Run from the repo root:
  python scripts/osm_atlas.py                 # all countries in config/atlas.yaml
  python scripts/osm_atlas.py --country IN    # one country
  python scripts/osm_atlas.py --no-download   # reuse the extract already in data/raw/osm/

OpenStreetMap data © OpenStreetMap contributors, ODbL 1.0.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
import yaml

# Some GitHub runners have a broken IPv6 route, which shows up as "Network is unreachable"
# when a download is redirected. Prefer IPv4 addresses whenever a host has them.
_getaddrinfo = socket.getaddrinfo


def _prefer_ipv4(host, *args, **kwargs):
    found = _getaddrinfo(host, *args, **kwargs)
    v4 = [a for a in found if a[0] == socket.AF_INET]
    return v4 or found


socket.getaddrinfo = _prefer_ipv4
from shapely import STRtree, union_all
from shapely.geometry import Point, box, shape

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "osm"
OUT = ROOT / "data" / "derived"
USER_AGENT = "CampusCityResearchWorkspace/1.0 (academic research; GitHub Actions)"
M_PER_DEG_LAT = 110_574.0

FILTER_RE = re.compile(r'^\s*(?P<key>[\w:]+)\s*(?P<op>=|~)\s*(?P<val>.+?)\s*$')


# ---------------------------------------------------------------- config

class Rule:
    def __init__(self, text: str, scope: list[str]):
        m = FILTER_RE.match(text)
        if not m:
            raise ValueError(f"cannot read filter {text!r} in config/atlas.yaml")
        self.key, self.op, val = m["key"], m["op"], m["val"].strip().strip('"').strip("'")
        self.scope = scope if self.op == "~" else []
        if self.op == "~":
            self.regex = re.compile(val, re.I)
        else:
            self.values = None if val == "*" else set(val.split("|"))

    def matches(self, tags: dict) -> bool:
        v = tags.get(self.key)
        if v is None:
            return False
        if self.op == "~":
            if self.scope and not any(k in tags for k in self.scope):
                return False
            return bool(self.regex.search(v))
        return self.values is None or v in self.values

    def osmium_exprs(self) -> list[str]:
        if self.op == "~":
            return [f"nwr/{k}" for k in self.scope]
        if self.values is None:
            return [f"nwr/{self.key}"]
        return [f"nwr/{self.key}={','.join(sorted(self.values))}"]


def load_config():
    atlas = yaml.safe_load((ROOT / "config" / "atlas.yaml").read_text(encoding="utf-8"))
    scope = atlas.get("name_filter_scope") or []
    cats = {}
    for cid, c in (atlas.get("osm_categories") or {}).items():
        cats[cid] = {
            "label": c.get("label", cid),
            "area": bool(c.get("area")),
            "rules": [Rule(f, scope) for f in c.get("filters", [])],
        }
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8"))
    return atlas, cats, sites


def points_for(cc: str, sites: dict) -> list[dict]:
    pts = []
    defaults = sites.get("defaults", {}) or {}
    for s in sites.get("sites", []) or []:
        s = {**defaults, **s}
        if s.get("country") != cc:
            continue
        for a in s.get("anchors") or []:
            pts.append({
                "point_type": "anchor", "point_id": f"{s['id']}/{a['id']}", "site_id": s["id"],
                "tier": s.get("tier", 1), "lat": float(a["lat"]), "lon": float(a["lon"]),
                "name": a.get("name", a["id"]), "osm_name": a.get("osm_name", ""),
                "coords_checked": bool(a.get("coords_checked", s.get("coords_checked"))),
            })
    t2 = OUT / f"tier2_{cc}.csv"
    if t2.exists():
        with t2.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("usable") != "yes":
                    continue
                pts.append({
                    "point_type": "tier2", "point_id": r["id"], "site_id": "", "tier": 2,
                    "lat": float(r["lat"]), "lon": float(r["lon"]), "name": r["name"],
                })
    return pts


# ---------------------------------------------------------------- OSM extract

def run(cmd: list[str]) -> str:
    print("  $", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    print(f"  downloading {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as fh:
                expected = int(r.headers.get("Content-Length") or 0)
                shutil.copyfileobj(r, fh, length=1 << 20)
        except OSError as e:  # network hiccup: wait and try again
            print(f"  download failed ({e}); trying again", flush=True)
            time.sleep(30 * (attempt + 1))
            continue
        got = tmp.stat().st_size
        if not expected or got == expected:
            break
        print(f"  download incomplete ({got:,} of {expected:,} bytes); trying again", flush=True)
    else:
        raise RuntimeError(f"could not download {url} completely")
    tmp.replace(dest)


def snapshot_time(pbf: Path) -> str:
    try:
        out = run(["osmium", "fileinfo", "-g", "header.option.osmosis_replication_timestamp", str(pbf)]).strip()
        return out
    except subprocess.CalledProcessError:
        return ""


def extract(cc: str, urls, cats: dict, no_download: bool) -> tuple[Path, str]:
    """Download the country's extract(s), keep only the tags the atlas needs, export to GeoJSON.

    `urls` is one Geofabrik URL or a list of them. A list is for big countries where only a
    few regions hold study sites (e.g. three US states instead of the whole US); the regions
    are merged into one file. Points outside every region simply get zero counts, so list a
    region for every site in that country.
    """
    if isinstance(urls, str):
        urls = [urls]
    parts = []
    for url in urls:
        pbf = RAW / url.rsplit("/", 1)[-1]
        if not (no_download and pbf.exists()):
            download(url, pbf)
        parts.append(pbf)
    snap = snapshot_time(parts[0])
    if len(parts) > 1:
        merged = RAW / f"{cc}-merged.osm.pbf"
        run(["osmium", "merge", *map(str, parts), "-o", str(merged), "--overwrite"])
        src = merged
    else:
        src = parts[0]
    exprs = sorted({e for c in cats.values() for r in c["rules"] for e in r.osmium_exprs()} | {"nwr/place"})
    filtered = RAW / f"{cc}-atlas.osm.pbf"
    run(["osmium", "tags-filter", str(src), *exprs, "-o", str(filtered), "--overwrite"])
    keys = sorted({r.key for c in cats.values() for r in c["rules"]}
                  | {k for c in cats.values() for r in c["rules"] for k in r.scope}
                  | {"name", "name:en", "place"})
    conf = RAW / "export-config.json"
    conf.write_text(json.dumps({
        "attributes": {"type": True, "id": True},
        "format_options": {"print_record_separator": False},
        "include_tags": keys,
    }))
    seq = RAW / f"{cc}-atlas.geojsonseq"
    run(["osmium", "export", str(filtered), "-c", str(conf), "-f", "geojsonseq", "-o", str(seq), "--overwrite"])
    return seq, snap


def cleanup(cc: str, urls) -> None:
    """Delete the big downloads after a country is done, so many countries fit on one runner."""
    if isinstance(urls, str):
        urls = [urls]
    for f in [RAW / u.rsplit("/", 1)[-1] for u in urls] + [RAW / f"{cc}-merged.osm.pbf", RAW / f"{cc}-atlas.osm.pbf",
                                                         RAW / f"{cc}-atlas.geojsonseq"]:
        f.unlink(missing_ok=True)


# ---------------------------------------------------------------- geometry helpers

def rep_point(geom: dict) -> tuple[float, float] | None:
    t, c = geom.get("type"), geom.get("coordinates")
    if not c:
        return None
    if t == "Point":
        return c[0], c[1]
    if t == "LineString":
        arr = np.asarray(c)
    elif t == "Polygon":
        arr = np.asarray(c[0])
    elif t == "MultiPolygon":
        arr = np.asarray(max(c, key=lambda p: len(p[0]))[0])
    elif t == "MultiLineString":
        arr = np.asarray(c[0])
    else:
        return None
    return float(arr[:, 0].mean()), float(arr[:, 1].mean())


def haversine_m(lat0, lon0, lats, lons):
    p = math.pi / 180
    a = np.sin((lats - lat0) * p / 2) ** 2 + math.cos(lat0 * p) * np.cos(lats * p) * np.sin((lons - lon0) * p / 2) ** 2
    return 2 * 6_371_008.8 * np.arcsin(np.sqrt(a))


# ---------------------------------------------------------------- main work

def process_country(cc: str, ccfg: dict, atlas: dict, cats: dict, sites: dict, no_download: bool):
    pts = points_for(cc, sites)
    if not pts:
        print(f"{cc}: no points, skipping")
        return [], [], {}
    buffers = sorted(int(b) for b in atlas.get("buffers_m", [500, 1000, 2000]))
    rmax = max(buffers)
    seq, snap = extract(cc, ccfg["geofabrik"], cats, no_download)
    # Names on the map can be in the local script; name:en helps the anchor check abroad.

    # Grid cells near any point, to drop far-away land-use polygons early.
    cell = 0.05
    near = set()
    for p in pts:
        ci, cj = int(math.floor(p["lat"] / cell)), int(math.floor(p["lon"] / cell))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                near.add((ci + di, cj + dj))

    point_cats = [cid for cid, c in cats.items() if not c["area"]]
    poi = {cid: [] for cid in point_cats}
    landuse = []          # (class, geometry)
    named = []            # (name, lat, lon, osm id, tag summary) for the anchor check
    anchors = [p for p in pts if p["point_type"] == "anchor"]
    anchor_cells = {(int(math.floor(p["lat"] / 0.2)), int(math.floor(p["lon"] / 0.2))) for p in anchors}

    n = 0
    with seq.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            f = json.loads(line)
            n += 1
            tags = f.get("properties") or {}
            geom = f.get("geometry") or {}
            rp = None
            for cid in point_cats:
                if any(r.matches(tags) for r in cats[cid]["rules"]):
                    rp = rp or rep_point(geom)
                    if rp:
                        poi[cid].append(rp)
            for cid, c in cats.items():
                if c["area"] and geom.get("type") in ("Polygon", "MultiPolygon") and any(r.matches(tags) for r in c["rules"]):
                    rp = rp or rep_point(geom)
                    if rp and (int(math.floor(rp[1] / cell)), int(math.floor(rp[0] / cell))) in near:
                        lu = tags.get("landuse", "")
                        landuse.append(("residential" if lu == "residential" else "commercial", shape(geom)))
            nm = " / ".join(dict.fromkeys(x for x in (tags.get("name"), tags.get("name:en")) if x))
            if nm and anchors:
                rp = rp or rep_point(geom)
                if rp and (int(math.floor(rp[1] / 0.2)), int(math.floor(rp[0] / 0.2))) in anchor_cells:
                    kind = next((f"{k}={tags[k]}" for k in ("place", "amenity", "shop", "office", "tourism", "landuse") if k in tags), "")
                    named.append((nm, rp[1], rp[0], f"{f.get('properties', {}).get('@type', '')}/{f.get('properties', {}).get('@id', '')}", kind))
    print(f"{cc}: read {n:,} OSM features; " + ", ".join(f"{k} {len(v):,}" for k, v in poi.items()) + f", land-use polygons near points {len(landuse):,}")

    # Point counts with a latitude-sorted index.
    arrays = {}
    for cid, lst in poi.items():
        a = np.asarray(lst, dtype=float).reshape(-1, 2)
        order = np.argsort(a[:, 1])
        arrays[cid] = (a[order, 1], a[order, 0])  # lats sorted, lons
    dlat = rmax / M_PER_DEG_LAT * 1.05

    lu_geoms = np.array([g for _, g in landuse], dtype=object)
    lu_class = np.array([c for c, _ in landuse])
    tree = STRtree(lu_geoms) if landuse else None
    rows = []
    for p in pts:
        lat0, lon0 = p["lat"], p["lon"]
        counts = {}
        for cid, (lats, lons) in arrays.items():
            i0, i1 = np.searchsorted(lats, [lat0 - dlat, lat0 + dlat])
            la, lo = lats[i0:i1], lons[i0:i1]
            d = haversine_m(lat0, lon0, la, lo) if len(la) else np.array([])
            for r in buffers:
                counts[(cid, r)] = int((d <= r).sum())
        lu = {}
        if tree is not None:
            dlon = dlat / max(math.cos(math.radians(lat0)), 0.1)
            idx = tree.query(box(lon0 - dlon, lat0 - dlat, lon0 + dlon, lat0 + dlat))
            kx = M_PER_DEG_LAT * math.cos(math.radians(lat0))
            scale = np.array([kx, M_PER_DEG_LAT])
            shift = np.array([lon0, lat0])
            for cls in ("residential", "commercial"):
                sel = idx[lu_class[idx] == cls] if len(idx) else idx
                if len(sel):
                    # Vectorised: project to metres around the point, then clip by each ring.
                    local = shapely.transform(lu_geoms[sel], lambda c: (c - shift) * scale)
                    bad = ~shapely.is_valid(local)
                    if bad.any():
                        local[bad] = shapely.make_valid(local[bad])
                for r in buffers:
                    if not len(sel):
                        lu[(cls, r)] = 0.0
                        continue
                    circle = Point(0, 0).buffer(r, quad_segs=32)
                    clipped = shapely.intersection(local, circle)
                    lu[(cls, r)] = round(100 * union_all(clipped).area / circle.area, 1)
        for r in buffers:
            row = {
                "country": cc, "point_type": p["point_type"], "point_id": p["point_id"],
                "site_id": p["site_id"], "tier": p["tier"], "radius_m": r,
            }
            for cid in point_cats:
                row[cid] = counts[(cid, r)]
            row["landuse_residential_pct"] = lu.get(("residential", r), "")
            row["landuse_commercial_pct"] = lu.get(("commercial", r), "")
            rows.append(row)

    # Anchor check: nearest named features that match the anchor's name.
    checks = []
    for p in anchors:
        pattern = p["osm_name"] or re.sub(r"\b(market|village|area|institutional|sector \d+|,.*)$", "", p["name"], flags=re.I).strip()
        try:
            rx = re.compile(pattern, re.I)
        except re.error:
            rx = re.compile(re.escape(pattern), re.I)
        cands = []
        for nm, la, lo, oid, kind in named:
            if rx.search(nm):
                d = float(haversine_m(p["lat"], p["lon"], np.array([la]), np.array([lo]))[0])
                if d <= 15_000:
                    cands.append((d, nm, la, lo, oid, kind))
        cands.sort()
        if not cands:
            checks.append({"point_id": p["point_id"], "anchor_name": p["name"], "pattern": pattern, "rank": "",
                           "osm_name": "", "osm_id": "", "osm_tags": "", "osm_lat": "", "osm_lon": "", "distance_m": "",
                           "coords_checked": p["coords_checked"]})
        for k, (d, nm, la, lo, oid, kind) in enumerate(cands[:3], 1):
            checks.append({"point_id": p["point_id"], "anchor_name": p["name"], "pattern": pattern, "rank": k,
                           "osm_name": nm, "osm_id": oid, "osm_tags": kind, "osm_lat": round(la, 6), "osm_lon": round(lo, 6),
                           "distance_m": round(d), "coords_checked": p["coords_checked"]})

    meta = {
        "source": "OpenStreetMap extract from Geofabrik (" + ", ".join([ccfg["geofabrik"]] if isinstance(ccfg["geofabrik"], str) else ccfg["geofabrik"]) + ")",
        "osm_snapshot": snap,
        "processed_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "features_read": n,
        "features_by_group": {k: len(v) for k, v in poi.items()},
        "points": {"anchors": len(anchors), "tier2": sum(p["point_type"] == "tier2" for p in pts)},
        "buffers_m": buffers,
    }
    return rows, checks, meta


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--country", help="ISO code, or several separated by commas, e.g. IN or GB,US (default: all in config/atlas.yaml)")
    ap.add_argument("--keep", action="store_true", help="keep the downloaded extracts in data/raw/osm/ afterwards")
    ap.add_argument("--no-download", action="store_true", help="reuse data/raw/osm/<CC>-latest.osm.pbf")
    args = ap.parse_args()
    if not shutil.which("osmium"):
        print("The osmium command-line tool is missing. Install it with: sudo apt install osmium-tool", file=sys.stderr)
        return 1
    atlas, cats, sites = load_config()
    countries = atlas.get("countries") or {}
    todo = [c.strip().upper() for c in args.country.split(",") if c.strip()] if args.country else list(countries)
    OUT.mkdir(parents=True, exist_ok=True)

    counts_path, check_path, meta_path = OUT / "atlas_counts.csv", OUT / "point_check.csv", OUT / "atlas_meta.json"
    # Keep rows for countries we are not rebuilding this time.
    old_counts, old_checks = [], []
    if counts_path.exists():
        old_counts = [r for r in csv.DictReader(counts_path.open(encoding="utf-8")) if r["country"] not in todo]
    if check_path.exists():
        old_checks = [r for r in csv.DictReader(check_path.open(encoding="utf-8")) if r["point_id"].split("/")[0] not in
                      {s["id"] for s in sites.get("sites", []) if s.get("country") in todo}]
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta["categories"] = {k: v["label"] for k, v in cats.items()}

    # Rows from the last run, by country, to put back if a country fails this time.
    prev_counts, prev_checks = {}, {}
    site_cc = {s["id"]: s.get("country") for s in sites.get("sites", [])}
    if counts_path.exists():
        for r in csv.DictReader(counts_path.open(encoding="utf-8")):
            prev_counts.setdefault(r["country"], []).append(r)
    if check_path.exists():
        for r in csv.DictReader(check_path.open(encoding="utf-8")):
            prev_checks.setdefault(site_cc.get(r["point_id"].split("/")[0]), []).append(r)

    all_rows, all_checks = list(old_counts), list(old_checks)
    failed = []
    for cc in todo:
        if cc not in countries:
            print(f"{cc} is not in config/atlas.yaml", file=sys.stderr)
            return 1
        try:
            rows, checks, m = process_country(cc, countries[cc], atlas, cats, sites, args.no_download)
        except Exception as e:  # noqa: BLE001 - keep the other countries going
            print(f"{cc}: FAILED ({e}); keeping the previous numbers for {cc}", file=sys.stderr)
            failed.append(cc)
            rows, checks, m = prev_counts.get(cc, []), prev_checks.get(cc, []), None
        if not args.keep:
            cleanup(cc, countries[cc]["geofabrik"])
        all_rows += rows
        all_checks += checks
        if m:
            meta.setdefault("osm", {})[cc] = m
        # Write after every country, so a later failure keeps the work done so far.
        write_csv(counts_path, all_rows)
        write_csv(check_path, all_checks)
        meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    write_csv(counts_path, all_rows)
    write_csv(check_path, all_checks)
    meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(all_rows):,} count rows and {len(all_checks)} anchor-check rows")
    if failed:
        print(f"These countries failed and kept their previous numbers: {', '.join(failed)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
