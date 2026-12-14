#!/usr/bin/env python3
"""Turn config/sites.yaml into small files the site can load.

Writes
  data/derived/sites.geojson   one point per anchor, with the site's fields
  data/derived/sites.csv       one row per site (for the comparison table)

Run from the repo root:  python scripts/build_sites.py
It fails with a clear message if sites.yaml has a mistake (missing field, duplicate id,
coordinates out of range, unknown world_region).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SITES = ROOT / "config" / "sites.yaml"
TAXONOMY = ROOT / "config" / "taxonomy.yaml"
OUT = ROOT / "data" / "derived"

REQUIRED = ["id", "name", "tier", "kind", "city", "country", "world_region", "anchors"]


def load() -> tuple[list[dict], dict]:
    cfg = yaml.safe_load(SITES.read_text(encoding="utf-8")) or {}
    defaults = cfg.get("defaults", {}) or {}
    tax = yaml.safe_load(TAXONOMY.read_text(encoding="utf-8")) or {}
    sites = []
    for s in cfg.get("sites", []) or []:
        merged = {**defaults, **s}
        sites.append(merged)
    return sites, tax


def validate(sites: list[dict], tax: dict) -> list[str]:
    errors = []
    seen = set()
    regions = set(tax.get("regions", []))
    for i, s in enumerate(sites):
        label = s.get("id") or f"site #{i + 1}"
        for f in REQUIRED:
            if s.get(f) in (None, "", []):
                errors.append(f"{label}: missing '{f}'")
        if s.get("id") in seen:
            errors.append(f"{label}: duplicate id")
        seen.add(s.get("id"))
        if s.get("world_region") and s["world_region"] not in regions:
            errors.append(f"{label}: world_region '{s['world_region']}' is not in config/taxonomy.yaml")
        aseen = set()
        for a in s.get("anchors") or []:
            aid = a.get("id")
            if not aid or aid in aseen:
                errors.append(f"{label}: anchor without id or duplicate anchor id '{aid}'")
            aseen.add(aid)
            try:
                lat, lon = float(a["lat"]), float(a["lon"])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{label}/{aid}: lat/lon missing or not a number")
                continue
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                errors.append(f"{label}/{aid}: lat/lon out of range")
    return errors


def write_institutions(sites: list[dict]) -> None:
    """data/derived/institutions.csv: one row per institution, with the checked founding year
    from sites.yaml (founded + founded_source) and the unchecked Wikidata year beside it."""
    wd = {}
    wd_file = OUT / "institutions_wikidata.csv"
    if wd_file.exists():
        with wd_file.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                wd[(r["site_id"], r["institution"])] = r
    rows = []
    for s in sites:
        for i in s.get("institutions") or []:
            w = wd.get((s["id"], i.get("name", "")), {})
            rows.append({
                "site_id": s["id"], "institution": i.get("name", ""), "type": i.get("type", ""),
                "founded": i.get("founded") or "", "founded_source": i.get("founded_source") or "",
                "wikidata": w.get("wikidata") or i.get("wikidata") or "",
                "wikidata_inception": w.get("inception", ""), "wikidata_note": w.get("inception_note", ""),
                "wikidata_match": w.get("match", ""),
            })
    with (OUT / "institutions.csv").open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=["site_id", "institution", "type", "founded", "founded_source",
                                            "wikidata", "wikidata_inception", "wikidata_note", "wikidata_match"])
        wr.writeheader()
        wr.writerows(rows)
    return rows


COUNT_FIELDS = ["student_housing", "eateries", "stationery_photocopy", "libraries_reading_rooms", "coaching",
                "transit_stops", "landuse_residential_pct", "landuse_commercial_pct"]


def write_case_data(sites: list[dict], site_rows: list[dict], inst_rows: list[dict]) -> None:
    """data/derived/case_data.json: everything the case pages and the comparison page show,
    in one small file (anchors, their atlas counts, institutions, data dates)."""
    counts: dict[str, dict] = {}
    cfile = OUT / "atlas_counts.csv"
    if cfile.exists():
        with cfile.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("point_type") != "anchor":
                    continue
                vals = {}
                for k in COUNT_FIELDS:
                    try:
                        vals[k] = float(r[k]) if "pct" in k else int(float(r[k]))
                    except (KeyError, ValueError):
                        vals[k] = None
                counts.setdefault(r["point_id"], {})[r["radius_m"]] = vals
    meta = {}
    mfile = OUT / "atlas_meta.json"
    if mfile.exists():
        m = json.loads(mfile.read_text(encoding="utf-8"))
        meta = {c: {"osm_snapshot": v.get("osm_snapshot", ""), "processed_at": v.get("processed_at", "")}
                for c, v in (m.get("osm") or {}).items()}
    # Change over time (scripts/change_over_time.py): change[point_id][measure][radius][year]
    change: dict[str, dict] = {}
    chfile = OUT / "change_over_time.csv"
    if chfile.exists():
        with chfile.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["measure"] not in ("built_pct", "light_mean") or r["value"] == "":
                    continue
                (change.setdefault(r["point_id"], {}).setdefault(r["measure"], {})
                 .setdefault(r["radius_m"], {}))[r["year"]] = float(r["value"])
    change_meta = {}
    cmfile = OUT / "change_meta.json"
    if cmfile.exists():
        cm = json.loads(cmfile.read_text(encoding="utf-8"))
        g, n = cm.get("ghsl") or {}, cm.get("night_lights") or {}
        change_meta = {
            "computed_at": cm.get("computed_at", ""),
            "ghsl_projected_from": g.get("projected_from"),
            "ghsl_doi": g.get("doi", ""),
            "lights_doi": n.get("paper_doi", ""),
            "lights_viirs_from": min([int(y) for y, k in (n.get("sensor_by_year") or {}).items() if k == "simVIIRS"] or [0]) or None,
        }
    by_site = {r["site_id"]: r for r in site_rows}
    out = {"osm": meta, "change_meta": change_meta, "fields": COUNT_FIELDS, "sites": []}
    for s in sites:
        if s.get("tier") != 1:
            continue
        r = by_site[s["id"]]
        out["sites"].append({
            "id": s["id"], "name": s["name"], "kind": s["kind"], "city": s["city"], "country": s["country"],
            "world_region": s["world_region"], "case_page": r["case_page"],
            "anchors": [{
                "id": a["id"], "name": a.get("name", a["id"]), "lat": float(a["lat"]), "lon": float(a["lon"]),
                "checked": bool(a.get("coords_checked", s.get("coords_checked"))),
                "source": a.get("coords_source", ""),
                "counts": counts.get(f"{s['id']}/{a['id']}", {}),
                "change": change.get(f"{s['id']}/{a['id']}", {}),
            } for a in s["anchors"]],
            "institutions": [i for i in inst_rows if i["site_id"] == s["id"]],
        })
    (OUT / "case_data.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main() -> int:
    sites, tax = load()
    errors = validate(sites, tax)
    if errors:
        print("config/sites.yaml has problems:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    features = []
    rows = []
    for s in sites:
        inst = s.get("institutions") or []
        inst_names = "; ".join(i.get("name", "") for i in inst)
        inst_types = sorted({i.get("type", "") for i in inst if i.get("type")})
        founded = [str(i.get("founded")) for i in inst if i.get("founded")]
        case_page = ROOT / "cases" / f"{s['id']}.qmd"
        base = {
            "site_id": s["id"],
            "site_name": s["name"],
            "tier": s["tier"],
            "kind": s["kind"],
            "city": s["city"],
            "region": s.get("region", ""),
            "country": s["country"],
            "world_region": s["world_region"],
            "institutions": inst_names,
            "institution_types": ", ".join(inst_types),
            "earliest_founded": min(founded) if founded else "",
            "coords_checked": all(bool(a.get("coords_checked", s.get("coords_checked"))) for a in s["anchors"]),
            "case_page": f"cases/{s['id']}.html" if case_page.exists() else "",
        }
        rows.append({**base, "anchors": len(s["anchors"])})
        for a in s["anchors"]:
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(float(a["lon"]), 5), round(float(a["lat"]), 5)]},
                "properties": {**base, "anchor_id": a["id"], "anchor_name": a.get("name", a["id"]),
                               "coords_checked": bool(a.get("coords_checked", s.get("coords_checked"))),
                               "coords_source": a.get("coords_source", "")},
            })

    (OUT / "sites.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    with (OUT / "sites.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    inst_rows = write_institutions(sites)
    write_case_data(sites, rows, inst_rows)
    print(f"Wrote {len(rows)} sites and {len(features)} anchor points to data/derived/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
