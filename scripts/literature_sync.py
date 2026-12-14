#!/usr/bin/env python3
"""Sync your Zotero library into the site and check every entry.

Needs two repository secrets (Settings -> Secrets and variables -> Actions):
  ZOTERO_API_KEY   a read-only key from zotero.org/settings/keys
  ZOTERO_USER_ID   the number shown on the same page ("Your userID for use in API calls")
Without them the script writes nothing from Zotero and says so; the site shows how to connect.

What it writes:
  data/derived/literature.json       one record per top-level item, with verified yes/no
  data/derived/literature_meta.json  when it last ran and what it found
  references/references.bib          checked seed-list works + checked Zotero items, for [@key] citations

Verification: DOI lookup in OpenAlex, then Crossref; without a DOI, a title + first author + year
match. Anything without a close match is kept but flagged "unverified" on the Library page.

Options:
  --notes-only   no network: just mark which items have a note in literature/notes/ (used at build)
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refcheck  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "literature.yaml"
LIB = ROOT / "data" / "derived" / "literature.json"
META = ROOT / "data" / "derived" / "literature_meta.json"
CACHE = ROOT / "data" / "derived" / "verify_cache.json"
NOTES = ROOT / "literature" / "notes"
SEED_BIB = ROOT / "literature" / "seed" / "seed-list.bib"
REFS = ROOT / "references" / "references.bib"
SKIP_TYPES = {"attachment", "note", "annotation"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def note_keys() -> set[str]:
    return {p.stem.upper() for p in NOTES.glob("*.md")} if NOTES.exists() else set()


def mark_notes(items: list[dict]) -> None:
    keys = note_keys()
    for it in items:
        it["has_note"] = it["key"].upper() in keys


def fetch_zotero(user_id: str, api_key: str, cfg: dict) -> list[dict]:
    base = f"https://api.zotero.org/users/{user_id}"
    path = f"/collections/{cfg['collection']}/items/top" if cfg.get("collection") else "/items/top"
    headers = {"Zotero-API-Key": api_key, "Zotero-API-Version": "3"}
    out, start = [], 0
    while True:
        data, h = refcheck.get_json(base + path, {"format": "json", "limit": 100, "start": start}, headers)
        if not data:
            break
        out.extend(data)
        total = int(h.get("Total-Results", h.get("total-results", len(out))))
        start += 100
        if start >= total or start >= int(cfg.get("max_items", 5000)):
            break
    return out


def year_of(date: str):
    m = re.search(r"(1[5-9]\d\d|20\d\d)", date or "")
    return int(m.group(1)) if m else None


def doi_of(d: dict) -> str:
    if d.get("DOI"):
        return refcheck.clean_doi(d["DOI"])
    m = re.search(r"\b(10\.\d{4,9}/\S+)", d.get("extra", "") or "")
    return refcheck.clean_doi(m.group(1)) if m else ""


def to_record(z: dict) -> dict | None:
    d = z.get("data", {})
    if d.get("itemType") in SKIP_TYPES or d.get("deleted"):
        return None
    authors = []
    for c in d.get("creators", []):
        if c.get("creatorType") not in (None, "author", "editor", "bookAuthor"):
            continue
        authors.append(c.get("name") or " ".join(x for x in [c.get("firstName"), c.get("lastName")] if x))
    surname = ""
    if d.get("creators"):
        c0 = d["creators"][0]
        surname = c0.get("lastName") or (c0.get("name") or "").split(" ")[-1]
    return {
        "key": d.get("key", ""),
        "version": d.get("version", 0),
        "item_type": d.get("itemType", ""),
        "title": d.get("title", ""),
        "authors": authors,
        "first_author_surname": surname,
        "year": year_of(d.get("date", "")),
        "container": d.get("publicationTitle") or d.get("bookTitle") or d.get("proceedingsTitle") or d.get("publisher") or "",
        "doi": doi_of(d),
        "url": d.get("url", ""),
        "tags": sorted({t.get("tag", "") for t in d.get("tags", []) if t.get("tag")}),
        "citation_key": d.get("citationKey", ""),
    }


def verify_all(items: list[dict]) -> None:
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    fresh = {}
    for it in items:
        ck = f"{it['key']}:{it['version']}"
        res = cache.get(ck)
        if res is None or not res.get("verified"):
            try:
                v = refcheck.verify(it["title"], it["first_author_surname"], it["year"], it["doi"])
                rec = v["record"]
                res = {"verified": v["verified"], "verified_by": v["verified_by"], "reason": v["reason"],
                       "doi": rec.get("doi", ""), "openalex_id": rec.get("openalex_id", ""),
                       "matched_title": rec.get("title", ""), "record": rec if v["verified"] else {}}
            except Exception as e:
                res = {"verified": False, "verified_by": "", "reason": f"lookup failed: {type(e).__name__}"}
        fresh[ck] = res
        it["verified"] = bool(res.get("verified"))
        it["verified_by"] = res.get("verified_by", "")
        it["verify_note"] = res.get("reason", "")
        if res.get("doi") and not it["doi"]:
            it["doi_found"] = res["doi"]
        if res.get("openalex_id"):
            it["openalex_id"] = res["openalex_id"]
        it["_record"] = res.get("record") or {}
    CACHE.write_text(json.dumps(fresh, indent=0, ensure_ascii=False), encoding="utf-8")


def bib_key(it: dict, used: set[str]) -> str:
    k = re.sub(r"[^A-Za-z0-9_:-]", "", it.get("citation_key") or "")
    if not k:
        first = refcheck.norm(it.get("first_author_surname") or "anon").replace(" ", "")
        word = next((w for w in refcheck.norm(it["title"]).split() if len(w) > 3), "item")
        k = f"{first}{it.get('year') or 'nd'}{word}"
    base, n = k, 2
    while k in used:
        k = f"{base}{chr(ord('a') + n - 2)}"
        n += 1
    used.add(k)
    return k


def write_references(items: list[dict]) -> int:
    seed = SEED_BIB.read_text(encoding="utf-8") if SEED_BIB.exists() else ""
    seed_body = "\n".join(l for l in seed.splitlines() if not l.startswith("%"))
    used = set(re.findall(r"^@\w+\{([^,]+),", seed_body, flags=re.M))
    seed_dois = set(re.findall(r"doi = \{([^}]+)\}", seed_body))
    out = []
    for it in items:
        rec = it.get("_record") or {}
        if not it.get("verified") or not rec:
            continue
        if rec.get("doi") and rec["doi"] in seed_dois:
            it["bib_key"] = ""
            continue
        rec = dict(rec, verified_by=it["verified_by"])
        it["bib_key"] = bib_key(it, used)
        out.append(refcheck.to_bib(rec, it["bib_key"]))
    REFS.write_text(
        "% Bibliography for [@key] citations on site pages. Built by scripts/literature_sync.py.\n"
        "% Do not edit by hand: it is rebuilt from the checked seed list and your Zotero library.\n"
        "% Only works matched in OpenAlex or Crossref are included.\n\n"
        + seed_body.strip() + "\n\n" + "\n".join(out), encoding="utf-8")
    return len(out)


def main() -> int:
    cfg = yaml.safe_load(CONFIG.read_text()) if CONFIG.exists() else {}
    cfg = cfg or {}
    if "--notes-only" in sys.argv:
        if LIB.exists():
            items = json.loads(LIB.read_text(encoding="utf-8"))
            mark_notes(items)
            LIB.write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
        return 0

    user_id = os.environ.get("ZOTERO_USER_ID", "").strip()
    api_key = os.environ.get("ZOTERO_API_KEY", "").strip()
    meta = {"last_run": now()}
    items: list[dict] = []
    if not (user_id and api_key):
        print("::notice::Zotero is not connected yet: add the ZOTERO_API_KEY and ZOTERO_USER_ID "
              "repository secrets. Rebuilding references.bib from the seed list only.")
        meta["status"] = "not connected"
        if LIB.exists():
            items = json.loads(LIB.read_text(encoding="utf-8"))
    else:
        raw = fetch_zotero(user_id, api_key, cfg)
        exclude = {t.lower() for t in cfg.get("exclude_tags", [])}
        for z in raw:
            r = to_record(z)
            if r and not ({t.lower() for t in r["tags"]} & exclude):
                items.append(r)
        verify_all(items)
        meta["status"] = "synced"
    n_bib = write_references(items)
    for it in items:
        it.pop("_record", None)
    mark_notes(items)
    items.sort(key=lambda i: (-(i.get("year") or 0), i.get("title", "").lower()))
    if meta["status"] == "synced":
        LIB.write_text(json.dumps(items, indent=1, ensure_ascii=False), encoding="utf-8")
    meta.update({"items": len(items), "verified": sum(1 for i in items if i.get("verified")),
                 "in_references_bib": n_bib})
    META.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
