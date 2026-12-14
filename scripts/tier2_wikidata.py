#!/usr/bin/env python3
"""Tier 2 atlas points: higher-education institutions with coordinates on Wikidata.

For each country in config/atlas.yaml, `tier2_wikidata` says which institutions to take:
  aishe       (India) institutions that carry an AISHE code (property P6392) and a coordinate (P625)
  near_tier1  higher-education institutions (Q38723 and subclasses) with a coordinate, within
              tier2.near_tier1_radius_km of any Tier 1 point of that country in config/sites.yaml
and writes

  data/derived/tier2_<CC>.csv      one row per institution, with a `usable` flag

A point is `usable` for ring counts only if its coordinate is precise enough and is not
shared by several institutions (both limits are in config/atlas.yaml). Unusable points stay
in the file with the reason, so coverage gaps are visible.

Wikidata content is CC0. Run from the repo root:  python scripts/tier2_wikidata.py
Needs internet access to query.wikidata.org (the GitHub Action has it).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived"
ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "CampusCityResearchWorkspace/1.0 (academic research; GitHub Actions)"

# Wikidata item ids of the countries we can query by AISHE code. AISHE is Indian, so only
# India uses it; other countries use the near_tier1 query below.
COUNTRY_QIDS = {"IN": "Q668"}

QUERY_NEAR = """
SELECT ?item ?itemLabel ?aishe ?lat ?lon ?prec ?inception ?typeLabel ?adminLabel WHERE {
  SERVICE wikibase:around {
    ?item wdt:P625 ?loc .
    bd:serviceParam wikibase:center "Point(%(lon)f %(lat)f)"^^geo:wktLiteral ;
                    wikibase:radius "%(km)s" .
  }
  ?item wdt:P31/wdt:P279* wd:Q38723 .
  ?item p:P625/psv:P625 ?cv .
  ?cv wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon .
  OPTIONAL { ?cv wikibase:geoPrecision ?prec . }
  OPTIONAL { ?item wdt:P571 ?inception . }
  OPTIONAL { ?item wdt:P31 ?type . }
  OPTIONAL { ?item wdt:P131 ?admin . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul,zh,ko,ar".  }
}
"""

QUERY_AISHE = """
SELECT ?item ?itemLabel ?aishe ?lat ?lon ?prec ?inception ?typeLabel ?adminLabel WHERE {
  ?item wdt:P6392 ?aishe ;
        p:P625/psv:P625 ?cv .
  ?cv wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon .
  OPTIONAL { ?cv wikibase:geoPrecision ?prec . }
  OPTIONAL { ?item wdt:P571 ?inception . }
  OPTIONAL { ?item wdt:P31 ?type . }
  OPTIONAL { ?item wdt:P131 ?admin . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

QUERY_ALL = """
SELECT ?item ?itemLabel ?aishe ?lat ?lon ?prec ?inception ?typeLabel ?adminLabel WHERE {
  ?item wdt:P31/wdt:P279* wd:Q38723 ;
        wdt:P17 wd:%(country)s ;
        p:P625/psv:P625 ?cv .
  ?cv wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon .
  OPTIONAL { ?cv wikibase:geoPrecision ?prec . }
  OPTIONAL { ?item wdt:P6392 ?aishe . }
  OPTIONAL { ?item wdt:P571 ?inception . }
  OPTIONAL { ?item wdt:P31 ?type . }
  OPTIONAL { ?item wdt:P131 ?admin . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

AISHE_PREFIX = {"U": "university", "C": "college", "S": "standalone institution"}


_LAST_CALL = [0.0]
# The Wikidata Query Service sometimes limits clients to one request a minute (for example
# after an outage). Space queries out and honour Retry-After so a run never gets cut off.
MIN_GAP_S = float(__import__("os").environ.get("WDQS_MIN_GAP_S", "61"))


def sparql(query: str) -> list[dict]:
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
    for attempt in range(7):
        wait = _LAST_CALL[0] + MIN_GAP_S - time.time()
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:  # noqa: BLE001 - retry any network error
            if attempt == 6:
                raise
            delay = 20 * (attempt + 1)
            if isinstance(e, urllib.error.HTTPError) and e.code == 429:
                try:
                    delay = max(delay, int(e.headers.get("Retry-After", "70")))
                except ValueError:
                    delay = max(delay, 70)
            print(f"  Wikidata query failed ({e}); retrying in {delay} s", file=sys.stderr)
            time.sleep(delay)
    return []


def val(b: dict, k: str) -> str:
    return b.get(k, {}).get("value", "")


def main() -> int:
    cfg = yaml.safe_load((ROOT / "config" / "atlas.yaml").read_text(encoding="utf-8"))
    t2 = cfg.get("tier2", {}) or {}
    max_prec = float(t2.get("max_coordinate_precision_deg", 0.001))
    max_share = int(t2.get("max_institutions_per_point", 3))
    need_aishe = bool(t2.get("require_aishe_code", True))
    OUT.mkdir(parents=True, exist_ok=True)

    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", help="ISO code, or several separated by commas (default: all)")
    args = ap.parse_args()
    only = {c.strip().upper() for c in args.country.split(",")} if args.country else None
    near_km = float(t2.get("near_tier1_radius_km", 15))
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8")).get("sites") or []

    for cc, c in (cfg.get("countries") or {}).items():
        mode = c.get("tier2_wikidata")
        if mode is True:
            mode = "aishe" if cc == "IN" else "near_tier1"
        if not mode or (only and cc not in only):
            continue
        if mode == "aishe":
            if cc != "IN":
                print(f"{cc}: AISHE codes are India-only; use near_tier1 for this country")
                continue
            print(f"{cc}: querying Wikidata ...")
            rows = sparql(QUERY_AISHE if need_aishe else QUERY_ALL % {"country": COUNTRY_QIDS[cc]})
            selection = "items with an AISHE code (P6392) and a coordinate (P625)" if need_aishe else "higher-education institutions (Q38723 and subclasses) with a coordinate"
        else:
            rows = []
            centres = [(float(a["lat"]), float(a["lon"])) for s_ in sites
                       if s_.get("country") == cc and s_.get("tier") == 1 for a in (s_.get("anchors") or [])]
            failed = False
            for lat0, lon0 in centres:
                print(f"{cc}: querying Wikidata within {near_km:g} km of {lat0:.3f}, {lon0:.3f} ...")
                try:
                    rows += sparql(QUERY_NEAR % {"lat": lat0, "lon": lon0, "km": f"{near_km:g}"})
                except Exception as e:  # noqa: BLE001 - keep going with the other countries
                    print(f"{cc}: Wikidata query failed ({e}); skipping this country, the old file stays")
                    failed = True
                    break
            if failed:
                continue
            selection = f"higher-education institutions (Q38723 and subclasses) with a coordinate, within {near_km:g} km of a Tier 1 point"
        items: dict[str, dict] = {}
        for b in rows:
            qid = val(b, "item").rsplit("/", 1)[-1]
            it = items.setdefault(qid, {
                "wikidata": qid, "name": val(b, "itemLabel"), "aishe": set(), "coords": set(),
                "types": set(), "admin": set(), "inception": set(),
            })
            if val(b, "aishe"):
                it["aishe"].add(val(b, "aishe").strip())
            prec = val(b, "prec")
            it["coords"].add((round(float(val(b, "lat")), 6), round(float(val(b, "lon")), 6), float(prec) if prec else None))
            if val(b, "typeLabel"):
                it["types"].add(val(b, "typeLabel"))
            if val(b, "adminLabel"):
                it["admin"].add(val(b, "adminLabel"))
            if val(b, "inception")[:4].isdigit():
                it["inception"].add(int(val(b, "inception")[:4]))
        if not items:
            print(f"{cc}: no institutions found")
            continue

        # Count how many institutions sit on exactly the same point.
        share = Counter()
        for it in items.values():
            for lat, lon, _ in it["coords"]:
                share[(round(lat, 4), round(lon, 4))] += 1

        out = []
        for it in items.values():
            # If an item has several coordinates, prefer the most precise one.
            lat, lon, prec = sorted(it["coords"], key=lambda c: (c[2] is None, c[2] or 9))[0]
            reasons = []
            if len(it["coords"]) > 1:
                reasons.append("several coordinates on Wikidata")
            if prec is None or prec > max_prec:
                reasons.append(f"coordinate precision {prec if prec is not None else 'unknown'} deg")
            if share[(round(lat, 4), round(lon, 4))] >= max_share:
                reasons.append(f"point shared by {share[(round(lat, 4), round(lon, 4))]} institutions")
            usable = not any(r.startswith(("coordinate precision", "point shared")) for r in reasons)
            codes = sorted(it["aishe"])
            kind = ""
            if codes:
                kinds = {AISHE_PREFIX.get(code[:1].upper(), "") for code in codes}
                kind = "; ".join(sorted(k for k in kinds if k))
            out.append({
                "id": it["wikidata"],
                "name": it["name"],
                "aishe_code": "; ".join(codes),
                "aishe_kind": kind,
                "wikidata_types": "; ".join(sorted(it["types"]))[:200],
                "admin_area": "; ".join(sorted(it["admin"]))[:120],
                "inception": min(it["inception"]) if it["inception"] else "",
                "lat": lat,
                "lon": lon,
                "precision_deg": prec if prec is not None else "",
                "usable": "yes" if usable else "no",
                "note": "; ".join(reasons),
                "country": cc,
            })
        out.sort(key=lambda r: r["name"])
        path = OUT / f"tier2_{cc}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
            w.writeheader()
            w.writerows(out)
        n_use = sum(r["usable"] == "yes" for r in out)
        print(f"{cc}: {len(out)} institutions, {n_use} usable for ring counts -> {path.relative_to(ROOT)}")
        meta_path = OUT / "atlas_meta.json"
        meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
        meta.setdefault("tier2", {})[cc] = {
            "source": "Wikidata Query Service (CC0)",
            "selection": selection,
            "pulled_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "institutions": len(out),
            "usable_for_counts": n_use,
            "by_aishe_kind": dict(Counter(r["aishe_kind"] or "unknown" for r in out)),
        }
        meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
