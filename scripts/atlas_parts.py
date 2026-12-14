"""Split and merge atlas results so each country can be counted on its own runner.

The Atlas data Action counts every country in parallel. Each runner exports just its own
country's rows ("export"); a last step puts them back together into data/derived/ ("merge").
A country whose runner failed keeps its previous numbers.

  python scripts/atlas_parts.py export IN parts/IN
  python scripts/atlas_parts.py merge parts/
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived"
FILES = ("atlas_counts.csv", "point_check.csv")


def site_countries() -> dict[str, str]:
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8")).get("sites") or []
    return {s["id"]: s.get("country", "") for s in sites}


def row_country(name: str, row: dict, sc: dict[str, str]) -> str:
    if name == "atlas_counts.csv":
        return row.get("country", "")
    return sc.get(row.get("point_id", "").split("/")[0], "")


def read(path: Path) -> tuple[list[str], list[dict]]:
    if not path.exists():
        return [], []
    with path.open(encoding="utf-8") as fh:
        r = csv.DictReader(fh)
        return list(r.fieldnames or []), list(r)


def write(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def export(cc: str, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    sc = site_countries()
    for name in FILES:
        fields, rows = read(OUT / name)
        write(dest / name, fields, [r for r in rows if row_country(name, r, sc) == cc])
    meta = json.loads((OUT / "atlas_meta.json").read_text()) if (OUT / "atlas_meta.json").exists() else {}
    part = {"country": cc, "osm": (meta.get("osm") or {}).get(cc), "categories": meta.get("categories")}
    (dest / "part.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
    print(f"{cc}: exported to {dest}")


def merge(parts_dir: Path) -> None:
    sc = site_countries()
    parts = sorted(p for p in parts_dir.glob("*/part.json"))
    meta_path = OUT / "atlas_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    done = []
    for name in FILES:
        fields, rows = read(OUT / name)
        for pj in parts:
            part = json.loads(pj.read_text())
            cc = part["country"]
            if not part.get("osm"):
                continue  # that runner failed: keep the old rows
            pf, prow = read(pj.parent / name)
            rows = [r for r in rows if row_country(name, r, sc) != cc] + prow
            for f in pf:
                if f not in fields:
                    fields.append(f)
        if fields:
            write(OUT / name, fields, rows)
    for pj in parts:
        part = json.loads(pj.read_text())
        if part.get("osm"):
            meta.setdefault("osm", {})[part["country"]] = part["osm"]
            if part.get("categories"):
                meta["categories"] = part["categories"]
            done.append(part["country"])
    # Tier 2 lists come from their own runner.
    t2 = parts_dir / "tier2"
    if (t2 / "tier2_meta.json").exists():
        for f in t2.glob("tier2_*.csv"):
            (OUT / f.name).write_bytes(f.read_bytes())
        meta.setdefault("tier2", {}).update(json.loads((t2 / "tier2_meta.json").read_text()))
    meta_path.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Merged countries:", ", ".join(done) or "none")


def export_tier2(dest: Path, only: str = "") -> None:
    """Export Tier 2 lists. With `only` (comma list of country codes), export just those,
    so a run for a few countries never overwrites the others with older copies."""
    dest.mkdir(parents=True, exist_ok=True)
    keep = {c.strip().upper() for c in only.split(",") if c.strip()}
    for f in OUT.glob("tier2_*.csv"):
        if not keep or f.stem.split("_", 1)[1].upper() in keep:
            (dest / f.name).write_bytes(f.read_bytes())
    meta = json.loads((OUT / "atlas_meta.json").read_text()) if (OUT / "atlas_meta.json").exists() else {}
    t2 = meta.get("tier2") or {}
    if keep:
        t2 = {k: v for k, v in t2.items() if k.upper() in keep}
    (dest / "tier2_meta.json").write_text(json.dumps(t2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "export":
        export(sys.argv[2].upper(), Path(sys.argv[3]))
    elif len(sys.argv) >= 3 and sys.argv[1] == "export-tier2":
        export_tier2(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) >= 4 else "")
    elif len(sys.argv) >= 3 and sys.argv[1] == "merge":
        merge(Path(sys.argv[2]))
    else:
        print(__doc__)
        sys.exit(1)
