"""Founding years for the institutions named in config/sites.yaml, from Wikidata.

For each institution (not coaching clusters) it takes the Wikidata item set in sites.yaml
(`wikidata: Q...`) or, if none is set, searches Wikidata by name and keeps the first result that
is an educational institution in the site's country. It records the item's inception date (P571).

Writes data/derived/institutions_wikidata.csv. These years are a secondary source and unchecked:
the case pages and the comparison page show them with a link to the Wikidata item and an
"unchecked" mark. A checked year goes in sites.yaml (founded + founded_source) and then wins.

Runs on GitHub Actions (workflow "Institutions"). Standard library + PyYAML only.
"""
from __future__ import annotations

import csv
import re
import sys
import urllib.parse
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refcheck  # noqa: E402  (shared polite HTTP helper)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "institutions_wikidata.csv"
API = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"
SKIP_TYPES = {"coaching"}


def clean_name(name: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*", " ", name).strip()


def search(name: str) -> list[str]:
    data, _ = refcheck.get_json(API, {"action": "wbsearchentities", "search": name, "language": "en",
                                      "type": "item", "limit": 7, "format": "json"})
    return [r["id"] for r in (data or {}).get("search", [])]


def details(qids: list[str]) -> dict[str, dict]:
    if not qids:
        return {}
    values = " ".join("wd:" + q for q in qids)
    q = f"""SELECT ?item ?itemLabel ?inception ?iso ?edu WHERE {{
      VALUES ?item {{ {values} }}
      OPTIONAL {{ ?item wdt:P571 ?inception }}
      OPTIONAL {{ ?item wdt:P17/wdt:P297 ?iso }}
      BIND(EXISTS {{ ?item wdt:P31/wdt:P279* wd:Q2385804 }} AS ?edu)
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
    }}"""
    data, _ = refcheck.get_json(SPARQL, {"query": q, "format": "json"},
                                headers={"Accept": "application/sparql-results+json"})
    out: dict[str, dict] = {}
    for b in (data or {}).get("results", {}).get("bindings", []):
        qid = b["item"]["value"].rsplit("/", 1)[-1]
        d = out.setdefault(qid, {"label": b.get("itemLabel", {}).get("value", ""), "years": set(),
                                 "iso": set(), "edu": b.get("edu", {}).get("value") == "true"})
        if "inception" in b:
            m = re.match(r"^\+?(\d{3,4})-", b["inception"]["value"])
            if m:
                d["years"].add(int(m.group(1)))
        if "iso" in b:
            d["iso"].add(b["iso"]["value"].upper())
    return out


def main() -> int:
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8"))["sites"]
    rows = []
    for s in sites:
        for inst in s.get("institutions") or []:
            name = inst.get("name", "")
            if inst.get("type") in SKIP_TYPES or not name:
                continue
            set_qid = str(inst.get("wikidata") or "").strip()
            try:
                cands = [set_qid] if set_qid else search(clean_name(name))
                info = details(cands)
            except Exception as e:  # network trouble: keep going
                print(f"::warning::Wikidata lookup failed for {name}: {e}")
                cands, info = [], {}
            pick, how = None, ""
            for q in cands:
                d = info.get(q)
                if not d:
                    continue
                if set_qid:
                    pick, how = q, "item set in sites.yaml"
                    break
                if d["edu"] and (not d["iso"] or s["country"].upper() in d["iso"]):
                    pick, how = q, "matched by name; check it is the right item"
                    break
            d = info.get(pick, {}) if pick else {}
            years = sorted(d.get("years", []))
            rows.append({
                "site_id": s["id"], "institution": name, "wikidata": pick or "",
                "wikidata_label": d.get("label", ""),
                "inception": years[0] if years else "",
                "inception_note": ("several dates on Wikidata: " + ", ".join(map(str, years))) if len(years) > 1 else "",
                "match": how or "no match found",
            })
            print(f"{s['id']}: {name} -> {pick or '-'} {years[:1]}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} institutions; {sum(1 for r in rows if r['inception'])} with a year.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
