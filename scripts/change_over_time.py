#!/usr/bin/env python3
"""Change over time around every site: built-up area (GHSL) and night-time lights.

For each Tier 1 point in config/sites.yaml (and, if config/atlas.yaml says so, every usable
Tier 2 point), this computes summary values inside the same 500 m / 1 km / 2 km rings the
atlas uses:

  built_pct      share of the ring's area covered by buildings, from the JRC Global Human
                 Settlement Layer, GHS-BUILT-S R2023A, 3 arc-second grid (about 90 m),
                 every 5 years from 1975. Epochs from 2025 on are JRC projections.
  light_mean     mean night-time light inside the ring, on the 0-63 scale of the harmonized
                 DMSP-VIIRS series (Li et al. 2020, figshare), 30 arc-second grid (about 1 km),
                 yearly from 1992. 1992-2013 are calibrated DMSP-OLS; 2014 on are VIIRS data
                 converted to the DMSP scale.
  light_lit_pct  share of the ring's cells brighter than the dataset's suggested threshold (DN > 7).

Rasters are downloaded into the git-ignored data/raw/change/ one file at a time and deleted
after use. Only summary values are committed:

  data/derived/change_over_time.csv   point_id, site_id, country, measure, radius_m, year, value
  data/derived/change_meta.json       sources, licences, versions and dates

Run from the repo root (needs internet; the GitHub Action "Change over time" runs it):
  python scripts/change_over_time.py              # both sources
  python scripts/change_over_time.py --only ghsl  # one source
  python scripts/change_over_time.py --keep       # keep the downloaded rasters

A cell counts as inside a ring when its centre is inside it. Shares are relative to the
ring's full area (pi r^2), so water inside a ring counts as unbuilt.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
import shutil
import struct
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window, from_bounds
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "change"
OUT = ROOT / "data" / "derived"
USER_AGENT = "CampusCityResearchWorkspace/1.0 (academic research; GitHub Actions)"
M_PER_DEG_LAT = 110_574.0
EARTH_R = 6_371_008.8

GHSL_BASE = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_BUILT_S_GLOBE_R2023A"
GHSL_SCHEMA = "https://ghsl.jrc.ec.europa.eu/download/GHSL_data_4326_shapefile.zip"
GHSL_DOI = "10.2905/9F06F36F-4B11-47EC-ABB0-4F8B7B1D72EA"
FIGSHARE_API = "https://api.figshare.com/v2/articles/{}"
NTL_DOI = "10.1038/s41597-020-0510-y"


# ---------------------------------------------------------------- config and points

def load_config() -> dict:
    atlas = yaml.safe_load((ROOT / "config" / "atlas.yaml").read_text(encoding="utf-8"))
    c = atlas.get("change_over_time") or {}
    ghsl = c.get("ghsl") or {}
    ntl = c.get("night_lights") or {}
    return {
        "points": c.get("points", "tier1"),
        "ghsl_epochs": [int(e) for e in ghsl.get("epochs", list(range(1975, 2025, 5)))],
        "ghsl_projected_from": int(ghsl.get("projected_from", 2025)),
        "ghsl_radii": [int(r) for r in ghsl.get("radii_m", atlas.get("buffers_m", [500, 1000, 2000]))],
        "ntl_article": int(ntl.get("figshare_article", 9828827)),
        "ntl_radii": [int(r) for r in ntl.get("radii_m", [1000, 2000])],
        "ntl_threshold": float(ntl.get("lit_threshold_dn", 7)),
        "ntl_years": ntl.get("years", "all"),
    }


def load_points(mode: str) -> list[dict]:
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8"))
    pts = []
    for s in sites.get("sites") or []:
        if s.get("tier", 1) != 1:
            continue
        for a in s.get("anchors") or []:
            pts.append({"point_id": f"{s['id']}/{a['id']}", "site_id": s["id"], "country": s.get("country", ""),
                        "lat": float(a["lat"]), "lon": float(a["lon"])})
    if mode == "tier1_and_tier2":
        for f in sorted(OUT.glob("tier2_*.csv")):
            with f.open(encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    if r.get("usable") == "yes":
                        pts.append({"point_id": r["id"], "site_id": "", "country": r.get("country", ""),
                                    "lat": float(r["lat"]), "lon": float(r["lon"])})
    return pts


# ---------------------------------------------------------------- downloads

def fetch(url: str, dest: Path, tries: int = 4) -> bool:
    """Download url to dest. Returns False on 404 (e.g. a GHSL tile over the sea)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as fh:
                shutil.copyfileobj(r, fh, length=1 << 20)
            tmp.replace(dest)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            err = e
        except Exception as e:  # noqa: BLE001 - retry network errors
            err = e
        print(f"  download failed ({err}); retrying", flush=True)
        time.sleep(15 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


# ---------------------------------------------------------------- ring statistics

def ring_bbox(lat: float, lon: float, r: float) -> tuple[float, float, float, float]:
    dlat = r / M_PER_DEG_LAT * 1.02
    dlon = dlat / max(math.cos(math.radians(lat)), 0.05)
    return lon - dlon, lat - dlat, lon + dlon, lat + dlat


def window_cells(ds, bbox):
    """Values and cell-centre coordinates of the part of `ds` inside bbox, or None."""
    left, bottom, right, top = bbox
    b = ds.bounds
    left, right = max(left, b.left), min(right, b.right)
    bottom, top = max(bottom, b.bottom), min(top, b.top)
    if left >= right or bottom >= top:
        return None
    win = from_bounds(left, bottom, right, top, ds.transform).round_offsets().round_lengths()
    win = win.intersection(Window(0, 0, ds.width, ds.height))
    if win.width <= 0 or win.height <= 0:
        return None
    vals = ds.read(1, window=win).astype("float64")
    t = ds.window_transform(win)
    cols = np.arange(win.width) + 0.5
    rows = np.arange(win.height) + 0.5
    lons = t.c + cols * t.a
    lats = t.f + rows * t.e
    nd = ds.nodata
    if nd is not None:
        vals[vals == nd] = np.nan
    return vals, lats, lons


def distances(lat0, lon0, lats, lons):
    la, lo = np.meshgrid(lats, lons, indexing="ij")
    p = math.pi / 180
    a = np.sin((la - lat0) * p / 2) ** 2 + math.cos(lat0 * p) * np.cos(la * p) * np.sin((lo - lon0) * p / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(a))


# ---------------------------------------------------------------- GHSL

def read_dbf(path: Path) -> list[dict]:
    """Tiny reader for the tile-schema .dbf (avoids an extra package)."""
    data = path.read_bytes()
    n, hlen, rlen = struct.unpack("<IHH", data[4:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        name = data[pos:pos + 11].split(b"\0")[0].decode()
        fields.append((name, data[pos + 16]))
        pos += 32
    out = []
    for i in range(n):
        rec = data[hlen + i * rlen: hlen + (i + 1) * rlen]
        if rec[:1] == b"*":
            continue
        off, row = 1, {}
        for name, size in fields:
            row[name] = rec[off:off + size].decode("latin-1").strip()
            off += size
        out.append(row)
    return out


def ghsl_tiles() -> list[dict]:
    z = RAW / "ghsl_schema.zip"
    if not z.exists():
        fetch(GHSL_SCHEMA, z)
    with zipfile.ZipFile(z) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".dbf"))
        zf.extract(name, RAW)
    tiles = []
    for r in read_dbf(RAW / name):
        tiles.append({"id": r["tile_id"], "left": float(r["left"]), "top": float(r["top"]),
                      "right": float(r["right"]), "bottom": float(r["bottom"])})
    return tiles


def run_ghsl(cfg: dict, pts: list[dict], keep: bool) -> tuple[list[dict], dict]:
    radii = sorted(cfg["ghsl_radii"])
    rmax = max(radii)
    tiles = ghsl_tiles()
    # Which tiles each point's largest ring touches.
    need: dict[str, list[int]] = {}
    for i, p in enumerate(pts):
        l, b, r, t = ring_bbox(p["lat"], p["lon"], rmax)
        for tl in tiles:
            if l < tl["right"] and r > tl["left"] and b < tl["top"] and t > tl["bottom"]:
                need.setdefault(tl["id"], []).append(i)
    print(f"GHSL: {len(pts)} points in {len(need)} tiles, epochs {cfg['ghsl_epochs']}", flush=True)
    rows = []
    for e in cfg["ghsl_epochs"]:
        built = np.zeros((len(pts), len(radii)))
        for tid, idx in sorted(need.items()):
            name = f"GHS_BUILT_S_E{e}_GLOBE_R2023A_4326_3ss_V1_0_{tid}"
            url = f"{GHSL_BASE}/GHS_BUILT_S_E{e}_GLOBE_R2023A_4326_3ss/V1-0/tiles/{name}.zip"
            z = RAW / f"{name}.zip"
            if not z.exists() and not fetch(url, z):
                print(f"  {e} {tid}: no tile (sea)", flush=True)
                continue
            with zipfile.ZipFile(z) as zf:
                member = next(n for n in zf.namelist() if n.lower().endswith(".tif"))
                zf.extract(member, RAW)
            tif = RAW / member
            with rasterio.open(tif) as ds:
                for i in idx:
                    p = pts[i]
                    got = window_cells(ds, ring_bbox(p["lat"], p["lon"], rmax))
                    if got is None:
                        continue
                    vals, lats, lons = got
                    d = distances(p["lat"], p["lon"], lats, lons)
                    for k, r in enumerate(radii):
                        built[i, k] += np.nansum(vals[d <= r])   # square metres of buildings
            if not keep:
                tif.unlink(missing_ok=True)
                z.unlink(missing_ok=True)
        for i, p in enumerate(pts):
            for k, r in enumerate(radii):
                rows.append({"point_id": p["point_id"], "site_id": p["site_id"], "country": p["country"],
                             "measure": "built_pct", "radius_m": r, "year": e,
                             "value": round(100 * built[i, k] / (math.pi * r * r), 2)})
        print(f"  epoch {e} done", flush=True)
    meta = {
        "name": "GHS-BUILT-S R2023A, built-up surface, 3 arc-second grid (EPSG:4326)",
        "publisher": "European Commission, Joint Research Centre",
        "doi": GHSL_DOI,
        "licence": "Free reuse with acknowledgement (European Commission reuse notice)",
        "source_url": GHSL_BASE + "/",
        "epochs": cfg["ghsl_epochs"],
        "projected_from": cfg["ghsl_projected_from"],
        "radii_m": radii,
        "tiles": sorted(need),
        "measure": "built_pct = 100 x built-up square metres in cells whose centre is inside the ring / ring area",
    }
    return rows, meta


# ---------------------------------------------------------------- night lights

def run_ntl(cfg: dict, pts: list[dict], keep: bool) -> tuple[list[dict], dict]:
    radii = sorted(cfg["ntl_radii"])
    rmax = max(radii)
    art = get_json(FIGSHARE_API.format(cfg["ntl_article"]))
    files = {}
    for f in art.get("files", []):
        m = re.match(r"^Harmonized_DN_NTL_(\d{4})_(calDMSP|simVIIRS)\.tif$", f["name"])
        if m:
            files[int(m[1])] = (f["name"], f["download_url"], m[2])
    years = sorted(files)
    if cfg["ntl_years"] != "all":
        want = {int(y) for y in cfg["ntl_years"]}
        years = [y for y in years if y in want]
    print(f"Night lights: {len(pts)} points, years {years[0]}-{years[-1]} ({len(years)} files)", flush=True)
    thr = cfg["ntl_threshold"]
    rows = []
    for y in years:
        name, url, kind = files[y]
        tif = RAW / name
        if not tif.exists():
            fetch(url, tif)
        with rasterio.open(tif) as ds:
            for p in pts:
                got = window_cells(ds, ring_bbox(p["lat"], p["lon"], rmax))
                for r in radii:
                    mean = lit = ""
                    if got is not None:
                        vals, lats, lons = got
                        v = vals[distances(p["lat"], p["lon"], lats, lons) <= r]
                        v = v[~np.isnan(v)]
                        if v.size:
                            mean = round(float(v.mean()), 2)
                            lit = round(100 * float((v > thr).mean()), 1)
                    for measure, value in (("light_mean", mean), ("light_lit_pct", lit)):
                        rows.append({"point_id": p["point_id"], "site_id": p["site_id"], "country": p["country"],
                                     "measure": measure, "radius_m": r, "year": y, "value": value})
        if not keep:
            tif.unlink(missing_ok=True)
        print(f"  {y} ({kind}) done", flush=True)
    lic = art.get("license") or {}
    meta = {
        "name": art.get("title", ""),
        "authors": "Li, X., Zhou, Y., Zhao, M. and Zhao, X.",
        "paper_doi": NTL_DOI,
        "data_doi": art.get("doi", ""),
        "data_version": art.get("version", ""),
        "licence": lic.get("name", "") if isinstance(lic, dict) else str(lic),
        "source_url": art.get("figshare_url", ""),
        "years": years,
        "sensor_by_year": {y: files[y][2] for y in years},
        "radii_m": radii,
        "lit_threshold_dn": thr,
        "measure": "light_mean = mean DN (0-63) of cells whose centre is inside the ring; "
                   "light_lit_pct = share of those cells with DN above the threshold",
    }
    return rows, meta


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", choices=["ghsl", "lights"], help="run one source and keep the other's rows")
    ap.add_argument("--keep", action="store_true", help="keep downloaded rasters in data/raw/change/")
    args = ap.parse_args()
    cfg = load_config()
    pts = load_points(cfg["points"])
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    out_csv, meta_path = OUT / "change_over_time.csv", OUT / "change_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    old = list(csv.DictReader(out_csv.open(encoding="utf-8"))) if out_csv.exists() else []
    rows = []
    if args.only != "lights":
        r, m = run_ghsl(cfg, pts, args.keep)
        rows += r
        meta["ghsl"] = m
    else:
        rows += [x for x in old if x["measure"] == "built_pct"]
    if args.only != "ghsl":
        r, m = run_ntl(cfg, pts, args.keep)
        rows += r
        meta["night_lights"] = m
    else:
        rows += [x for x in old if x["measure"].startswith("light_")]
    meta["computed_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    meta["points"] = len(pts)
    meta["point_set"] = cfg["points"]
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["point_id", "site_id", "country", "measure", "radius_m", "year", "value"])
        w.writeheader()
        w.writerows(rows)
    meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(rows):,} rows to {out_csv.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
