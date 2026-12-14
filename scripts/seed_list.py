#!/usr/bin/env python3
"""Build the seed reading list from config/seed_candidates.yaml.

Each candidate is checked against OpenAlex, then Crossref. Only matched works are written to
  literature/seed/seed-list.ris   (import into Zotero: File -> Import)
  literature/seed/seed-list.bib   (same works as BibTeX)
Every candidate, matched or not, is listed in data/derived/seed_check.csv with the reason.
Metadata in the output files comes from OpenAlex or Crossref, not from the candidate file.

Run by the "Literature" GitHub Action. Locally: python scripts/seed_list.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refcheck  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "config" / "seed_candidates.yaml"
OUT_DIR = ROOT / "literature" / "seed"
CHECK = ROOT / "data" / "derived" / "seed_check.csv"
META = ROOT / "data" / "derived" / "seed_meta.json"


def main() -> int:
    raw = CANDIDATES.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()[:16]
    if "--if-changed" in sys.argv and META.exists():
        if json.loads(META.read_text()).get("candidates_hash") == digest:
            print("Seed candidates unchanged; nothing to do.")
            return 0
    works = yaml.safe_load(raw)["works"]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ris, bib, rows, seen_doi = [], [], [], set()
    for w in works:
        try:
            res = refcheck.verify(w["title"], w.get("au", ""), w.get("year"), w.get("doi", ""))
        except Exception as e:  # network trouble: record and move on
            res = {"verified": False, "verified_by": "", "reason": f"lookup failed: {type(e).__name__}", "record": {}}
        rec = res["record"]
        dup = bool(rec.get("doi")) and rec["doi"] in seen_doi
        ok = res["verified"] and not dup
        rows.append({
            "key": w["key"], "verified": "yes" if ok else "no",
            "verified_by": res["verified_by"], "reason": "duplicate of an earlier entry" if dup else res["reason"],
            "candidate_title": w["title"], "matched_title": rec.get("title", ""), "year": rec.get("year", ""),
            "doi": rec.get("doi", ""), "openalex_id": rec.get("openalex_id", ""),
            "themes": ";".join(w.get("themes", [])),
        })
        if ok:
            if rec.get("doi"):
                seen_doi.add(rec["doi"])
            rec["verified_by"] = res["verified_by"]
            kws = list(w.get("themes", [])) + list(w.get("regions", [])) + ["seed-list"]
            ris.append(refcheck.to_ris(rec, w["key"], kws))
            bib.append(refcheck.to_bib(rec, w["key"], kws))
        print(f"{'OK ' if ok else 'NO '} {w['key']}: {rows[-1]['reason']}")

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    (OUT_DIR / "seed-list.ris").write_text("".join(r + "\n" for r in ris), encoding="utf-8")
    (OUT_DIR / "seed-list.bib").write_text(
        f"% Seed reading list, {len(bib)} works checked against OpenAlex/Crossref on {stamp}.\n"
        "% Built by scripts/seed_list.py from config/seed_candidates.yaml. Import into Zotero.\n\n"
        + "\n".join(bib), encoding="utf-8")
    CHECK.parent.mkdir(parents=True, exist_ok=True)
    with CHECK.open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    META.write_text(json.dumps({"candidates_hash": digest, "checked": stamp, "candidates": len(rows),
                                "verified": len(bib)}, indent=1), encoding="utf-8")
    print(f"\n{len(bib)} of {len(rows)} candidates verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
