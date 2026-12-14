#!/usr/bin/env python3
"""Weekly radar: new OpenAlex works for the searches in config/radar.yaml.

Writes radar/<YYYY-MM-DD>.md (one digest per run) and keeps data/derived/radar_seen.json so a
work is listed only once. Works already in your Zotero library (data/derived/literature.json)
or in the seed list are left out. Run by the "Weekly radar" GitHub Action every Monday.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import urllib.error
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refcheck  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "config" / "radar.yaml"
SEEN = ROOT / "data" / "derived" / "radar_seen.json"
LIB = ROOT / "data" / "derived" / "literature.json"
SEED = ROOT / "data" / "derived" / "seed_check.csv"
OUT = ROOT / "radar"


def md_text(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "").replace("\n", " ").strip()
    return re.sub(r"([\\`*_\[\]<>|#{}])", r"\\\1", s)


def known() -> tuple[set[str], set[str]]:
    ids, titles = set(), set()
    if SEEN.exists():
        ids |= set(json.loads(SEEN.read_text()).get("seen", []))
    if LIB.exists():
        for it in json.loads(LIB.read_text(encoding="utf-8")):
            for k in ("doi", "doi_found", "openalex_id"):
                if it.get(k):
                    ids.add(it[k].lower())
            titles.add(refcheck.norm(it.get("title", "")))
    if SEED.exists():
        for r in csv.DictReader(SEED.open(encoding="utf-8")):
            for k in ("doi", "openalex_id"):
                if r.get(k):
                    ids.add(r[k].lower())
    return ids, titles


def on_topic(kw: str, title: str, inverted: dict | None) -> bool:
    """OpenAlex's search also matches full text, which brings in many off-topic works.
    Keep a work only if its title or abstract holds the search terms: any OR branch whose
    AND parts (quoted phrases or words) all appear."""
    words = []
    for w, pos in (inverted or {}).items():
        for p in pos:
            words.append((p, w))
    text = " " + refcheck.norm(title + " " + " ".join(w for _, w in sorted(words))) + " "
    for branch in re.split(r"\s+OR\s+", kw):
        parts = [p for p in re.split(r"\s+AND\s+", branch) if p.strip()]
        if parts and all(" " + refcheck.norm(p.strip().strip('"')) in text for p in parts):
            return True
    return False


def main() -> int:
    cfg = yaml.safe_load(CFG.read_text())
    lookback = int(cfg.get("lookback_days", 30))
    per_kw = int(cfg.get("max_per_keyword", 25))
    today = date.today()
    since = today - timedelta(days=lookback)
    ids, titles = known()
    new_ids: list[str] = []
    sections = []
    total = 0
    failed = 0
    for kw in cfg["keywords"]:
        try:
            data = refcheck.openalex("/works", {
            "search": kw,
            "filter": f"from_publication_date:{since},to_publication_date:{today}",
            "sort": "publication_date:desc",
            "per_page": 100,
            "select": refcheck.SELECT + ",abstract_inverted_index",
            })
        except urllib.error.HTTPError as e:
            failed += 1
            print(f"::warning::OpenAlex search failed for {kw!r}: HTTP {e.code}")
            sections.append(f"## {md_text(kw.replace(chr(34), ''))}\n\nThis search failed today (OpenAlex HTTP {e.code}); the next digest searches again.\n")
            continue
        entries = []
        for w in (data or {}).get("results", []):
            if len(entries) >= per_kw:
                break
            rec = refcheck._from_openalex(w)
            if not on_topic(kw, rec["title"], w.get("abstract_inverted_index")):
                continue
            keys = {k.lower() for k in (rec["doi"], rec["openalex_id"]) if k}
            nt = refcheck.norm(rec["title"])
            if not rec["title"] or keys & ids or nt in titles:
                continue
            ids |= keys
            titles.add(nt)
            new_ids.extend(keys)
            link = f"https://doi.org/{rec['doi']}" if rec["doi"] else f"https://openalex.org/{rec['openalex_id']}"
            au = rec["authors"][:3]
            who = ", ".join(md_text(a) for a in au) + (" et al." if len(rec["authors"]) > 3 else "")
            line = f"- [{md_text(rec['title'])}]({link})"
            meta = [x for x in [who, str(rec["year"] or ""), f"*{md_text(rec['container'])}*" if rec["container"] else ""] if x]
            if meta:
                line += " · " + " · ".join(meta)
            if rec["oa_url"] and rec["oa_url"].startswith("https://"):
                line += f" · [open access]({rec['oa_url']})"
            entries.append(line)
        total += len(entries)
        sections.append(f"## {md_text(kw.replace(chr(34), ''))}\n\n" + ("\n".join(entries) if entries else "Nothing new.") + "\n")

    if failed == len(cfg["keywords"]):
        print("::error::Every OpenAlex search failed, so no digest was written. Try again later.")
        return 1
    OUT.mkdir(exist_ok=True)
    page = OUT / f"{today.isoformat()}.md"
    nice = today.strftime("%d %b %Y").lstrip("0")
    page.write_text(
        "---\n"
        f'title: "Radar, {nice}"\n'
        f"date: {today.isoformat()}\n"
        f'description: "{total} new works across {len(cfg["keywords"])} searches"\n'
        "---\n\n"
        f"New in OpenAlex with a publication date from {since.strftime('%d %b %Y').lstrip('0')} to {nice}, "
        "leaving out works already in your Zotero library, the seed list or an earlier radar. "
        "Titles are shown as OpenAlex has them; nothing here has been read or checked yet.\n\n"
        + "\n".join(sections), encoding="utf-8")
    seen = json.loads(SEEN.read_text()).get("seen", []) if SEEN.exists() else []
    seen = sorted(set(seen) | set(new_ids))[-20000:]
    SEEN.write_text(json.dumps({"seen": seen}, indent=0), encoding="utf-8")
    print(f"Wrote {page.relative_to(ROOT)} with {total} works.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
