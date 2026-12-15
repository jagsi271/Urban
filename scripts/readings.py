#!/usr/bin/env python3
"""Build the Suggested readings page from config/readings.yaml.

Readings come from two places:
  - the seed list (config/seed_candidates.yaml): used only if data/derived/seed_check.csv marks
    the key verified; details come from literature/seed/seed-list.bib (OpenAlex/Crossref data);
  - `extras` in config/readings.yaml: checked here against OpenAlex, then Crossref, with the same
    rules as the seed list. Results are kept in data/derived/readings_check.csv; a work that was
    checked before is not looked up again unless its entry changes or the earlier lookup failed.

Writes
  literature/readings.qmd               the page (do not edit; edit config/readings.yaml)
  literature/seed/readings-extra.ris    the verified extras, for Zotero (File -> Import)
  literature/seed/readings-extra.bib    the same as BibTeX
  data/derived/readings_check.csv       every extra, verified or not, with the reason

Run by the "Literature" GitHub Action when config/readings.yaml changes. Locally:
  python scripts/readings.py            (use --offline to skip lookups and reuse earlier results)
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refcheck  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "readings.yaml"
SEED_CHECK = ROOT / "data" / "derived" / "seed_check.csv"
SEED_BIB = ROOT / "literature" / "seed" / "seed-list.bib"
CHECK = ROOT / "data" / "derived" / "readings_check.csv"
CACHE = ROOT / "data" / "derived" / "readings_records.json"
PAGE = ROOT / "literature" / "readings.qmd"
OUT_DIR = ROOT / "literature" / "seed"


# --- seed list --------------------------------------------------------------------------------

def parse_bib(text: str) -> dict[str, dict]:
    """A small reader for the BibTeX that refcheck.to_bib writes (one field per line)."""
    out: dict[str, dict] = {}
    for m in re.finditer(r"^@(\w+)\{([^,]+),\n(.*?)\n\}", text, flags=re.S | re.M):
        kind, key, body = m.group(1), m.group(2).strip(), m.group(3)
        f = {}
        for line in body.splitlines():
            mm = re.match(r"\s*(\w+)\s*=\s*\{(.*)\},?\s*$", line)
            if mm:
                f[mm.group(1)] = mm.group(2).strip("{}")
        authors = []
        for a in f.get("author", "").split(" and "):
            a = a.replace("{", "").replace("}", "").strip()
            if not a:
                continue
            if "," in a:
                fam, giv = [x.strip() for x in a.split(",", 1)]
                authors.append(f"{giv} {fam}".strip())
            else:
                authors.append(a)
        out[key] = {
            "title": f.get("title", ""), "authors": authors, "year": f.get("year", ""),
            "doi": f.get("doi", ""), "container": f.get("journal", "") or f.get("booktitle", ""),
            "publisher": f.get("publisher", ""), "url": f.get("url", ""),
            "type": "book" if kind == "book" else kind, "seed": True,
        }
    return out


def seed_records() -> dict[str, dict]:
    leads = {}
    cand = ROOT / "config" / "seed_candidates.yaml"
    if cand.exists():
        leads = {w["key"]: w.get("au", "") for w in yaml.safe_load(cand.read_text(encoding="utf-8"))["works"]}
    ok = set()
    if SEED_CHECK.exists():
        ok = {r["key"] for r in csv.DictReader(SEED_CHECK.open(encoding="utf-8")) if r["verified"] == "yes"}
    recs = parse_bib(SEED_BIB.read_text(encoding="utf-8")) if SEED_BIB.exists() else {}
    for k, v in recs.items():
        v["lead"] = leads.get(k, "")
    return {k: v for k, v in recs.items() if k in ok}


# --- extras -----------------------------------------------------------------------------------

def entry_hash(w: dict) -> str:
    return hashlib.sha256(json.dumps(w, sort_keys=True, default=str).encode()).hexdigest()[:12]


def check_extras(extras: list[dict], offline: bool) -> tuple[dict[str, dict], list[dict]]:
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    records, rows, seen_doi = {}, [], set()
    new_cache = {}
    for w in extras:
        h = entry_hash(w)
        old = cache.get(w["key"])
        real = bool(old) and bool(old.get("checked")) and not old.get("reason", "").startswith("lookup failed")
        if old and old.get("hash") == h and (old.get("verified") or real or offline):
            res = old
        elif offline:
            res = {"verified": False, "verified_by": "", "reason": "not checked yet (offline run)", "record": {}}
        else:
            try:
                r = refcheck.verify(w["title"], w.get("au", ""), w.get("year"), str(w.get("doi", "")))
            except Exception as e:  # network trouble: record and move on
                r = {"verified": False, "verified_by": "", "reason": f"lookup failed: {type(e).__name__}", "record": {}}
            res = {"verified": bool(r["verified"]), "verified_by": r["verified_by"], "reason": r["reason"],
                   "record": r["record"] if r["verified"] else {},
                   "checked": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
        res["hash"] = h
        new_cache[w["key"]] = res
        rec = dict(res.get("record") or {})
        dup = bool(rec.get("doi")) and rec["doi"] in seen_doi
        ok = res["verified"] and not dup
        if ok:
            if rec.get("doi"):
                seen_doi.add(rec["doi"])
            rec["verified_by"] = res["verified_by"]
            rec["seed"] = False
            rec["lead"] = w.get("au", "")
            if w.get("kind") == "book":
                rec["type"] = "book"
                rec["container"] = ""
            records[w["key"]] = rec
        rows.append({"key": w["key"], "verified": "yes" if ok else "no", "verified_by": res["verified_by"],
                     "reason": "duplicate of an earlier entry" if dup else res["reason"],
                     "candidate_title": w["title"], "matched_title": rec.get("title", ""),
                     "year": rec.get("year", ""), "doi": rec.get("doi", ""),
                     "openalex_id": rec.get("openalex_id", "")})
        print(f"{'OK ' if ok else 'NO '} {w['key']}: {rows[-1]['reason']}")
    CACHE.write_text(json.dumps(new_cache, indent=1, ensure_ascii=False), encoding="utf-8")
    return records, rows


# --- page -------------------------------------------------------------------------------------

def md(s: str) -> str:
    s = re.sub(r"</?i>", "*", str(s or ""))
    return s.replace("<", "&lt;").replace(">", "&gt;").strip()


def surname(name: str) -> str:
    parts = name.replace(".", ". ").split()
    sn = parts[-1] if parts else name
    return sn.title() if sn.isupper() and len(sn) > 2 else sn  # OpenAlex sometimes gives SURNAME


def lead_first(authors: list[str], lead: str) -> list[str]:
    """Put the first author named in the candidate file first, where the source lists them later."""
    if not lead:
        return authors
    for i, a in enumerate(authors):
        if refcheck.norm(lead) in refcheck.norm(a):
            return [a] + authors[:i] + authors[i + 1:]
    return authors


def cite(rec: dict) -> str:
    lead = rec.get("lead", "")
    au = lead_first(rec.get("authors") or [], lead)
    names = [surname(a) for a in au]
    # Some records swap given and family names; the candidate file's first author wins.
    if names and lead and refcheck.norm(lead) in refcheck.norm(au[0]) and refcheck.norm(names[0]) != refcheck.norm(lead):
        names[0] = lead
    if len(names) > 3:
        who = f"{names[0]} et al."
    elif names:
        who = ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1]
    else:
        who = "Unknown author"
    title = md(rec.get("title", "")).rstrip(". ")
    m = re.match(r"^(.*?): (.+): \2$", title)  # OpenAlex sometimes repeats a subtitle
    if m:
        title = f"{m.group(1)}: {m.group(2)}"
    venue = md(rec.get("container") or "")
    book = (rec.get("type") or "") in ("book", "monograph", "edited-book") or venue.lower() == title.lower()
    if book or not venue:
        venue = md(rec.get("publisher") or venue)
    if venue.lower() == title.lower():
        venue = md(rec.get("publisher") or "")
    t = f"*{title}*" if book else f"“{title}”"
    if not book and venue:
        t += f", *{venue}*"
    elif book and venue:
        t += f". {venue}"
    link = ""
    if rec.get("doi"):
        link = f" [DOI](https://doi.org/{rec['doi']})"
    elif rec.get("openalex_id"):
        link = f" [OpenAlex](https://openalex.org/{rec['openalex_id']})"
    elif rec.get("url"):
        link = f" [Record]({rec['url']})"
    tag = "" if rec.get("seed") else ' <span class="badge-new">added</span>'
    return f"{who} ({rec.get('year') or 'n.d.'}). {t}.{link}{tag}"


def build_page(cfg: dict, recs: dict[str, dict], missing: list[str], stamp: str, n_extra: int, n_extra_ok: int) -> str:
    out = ["---", 'title: "Suggested readings"',
           'description: "Where to start, core books, key papers by theme, Indian and Global South cases, neighbouring fields, and policy, theses and reports."',
           "toc: true", "---", "",
           "<!-- Built by scripts/readings.py from config/readings.yaml. Edit that file, not this one. -->", "",
           "A guided way into the literature, built on the [seed reading list](index.qmd#seed). Every work here "
           "was matched against OpenAlex or Crossref, and its details come from there. Works marked "
           '<span class="badge-new">added</span> are not in the seed list; they are in '
           "[readings-extra.ris](seed/readings-extra.ris) for Zotero ([BibTeX](seed/readings-extra.bib)). "
           "The one-line notes are starting points written for this site, not summaries, and need your review.", ""]

    def items(lst):
        lines = []
        for it in lst:
            r = recs.get(it["key"])
            if not r:
                continue
            why = f" {md(it['why'])}" if it.get("why") else ""
            lines.append((cite(r), why))
        return lines

    s = cfg.get("start_here") or {}
    out += ["## Start here", "", md(s.get("intro", "")), ""]
    for i, (c, why) in enumerate(items(s.get("items", [])), 1):
        out.append(f"{i}. {c}<br>{why.strip()}")
    out.append("")

    b = cfg.get("books") or {}
    out += ["## Core books", "", md(b.get("intro", "")), ""]
    for c, why in items(b.get("items", [])):
        out.append(f"- {c}<br>{why.strip()}")
    out.append("")

    t = cfg.get("themes") or {}
    out += ["## Key papers by theme", "", md(t.get("intro", "")), ""]
    for th in t.get("items", []):
        lines = items([{"key": k} for k in th.get("keys", [])])
        if not lines:
            continue
        out += [f"### {md(th['name'])}", "", md(th.get("why", "")), ""]
        out += [f"- {c}" for c, _ in lines] + [""]

    c = cfg.get("cases") or {}
    if c.get("groups"):
        out += ["## Indian and Global South cases", "", md(c.get("intro", "")), ""]
        for g in c["groups"]:
            lines = items(g.get("items", []))
            if not lines:
                continue
            out += [f"### {md(g['name'])}", "", md(g.get("why", "")), ""]
            out += [f"- {cc}<br>{why.strip()}" for cc, why in lines] + [""]

    f = cfg.get("fields") or {}
    out += ["## Related fields to explore", "", md(f.get("intro", "")), ""]
    for fd in f.get("items", []):
        out += [f"### {md(fd['name'])}", "", md(fd.get("why", "")), ""]
        lines = items([{"key": k} for k in fd.get("keys", [])])
        if lines:
            out += ["Ways in:", ""] + [f"- {c}" for c, _ in lines] + [""]
        if fd.get("journals"):
            out += ["Journals to watch: " + ", ".join(f"*{md(j)}*" for j in fd["journals"]) + ".", ""]

    d = cfg.get("documents") or {}
    if d.get("items"):
        out += ["## Policy, law, theses and reports", "", md(d.get("intro", "")), ""]
        for it in d["items"]:
            yr = f" ({it['year']})" if it.get("year") else ""
            when = datetime.strptime(str(it["checked"]), "%Y-%m-%d").strftime("%-d %b %Y") if it.get("checked") else "not yet"
            out.append(f"- [{md(it['title'])}]({it['url']}){yr}. {md(it.get('by', ''))}. "
                       f"<span class=\"badge-kind\">{md(it.get('kind', 'Document'))}</span> "
                       f"<span class=\"checked-on\">checked on the source page {when}</span>"
                       f"<br>{md(it.get('why', ''))}")
        out.append("")

    out += ["## About this list", "",
            f"Added works last checked: {stamp}. {n_extra_ok} of {n_extra} added works were matched; "
            "the rest are left off and listed with the reason in `data/derived/readings_check.csv`."]
    if missing:
        out.append(f"These keys in `config/readings.yaml` have no checked work, so they are left off: "
                   + ", ".join(f"`{k}`" for k in sorted(set(missing))) + ".")
    out += ["", "To change the list, edit `config/readings.yaml` (the comments there explain how). "
            "The Literature action checks any new work and rebuilds this page.", ""]
    return "\n".join(out)


def main() -> int:
    offline = "--offline" in sys.argv
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    extras = cfg.get("extras") or []
    extra_recs, rows = check_extras(extras, offline)
    recs = seed_records()
    recs.update(extra_recs)

    used = []
    for sec in ("start_here", "books"):
        used += [it["key"] for it in (cfg.get(sec) or {}).get("items", [])]
    for sec in ("themes", "fields"):
        for it in (cfg.get(sec) or {}).get("items", []):
            used += it.get("keys", [])
    for g in (cfg.get("cases") or {}).get("groups", []):
        used += [it["key"] for it in g.get("items", [])]
    missing = [k for k in used if k not in recs]

    # The page's date is the last real lookup, so a daily run with nothing new changes nothing.
    days = [v.get("checked") for v in json.loads(CACHE.read_text(encoding="utf-8")).values() if v.get("checked")]
    last = max(days) if days else ""
    stamp = datetime.strptime(last, "%Y-%m-%d").strftime("%-d %B %Y") if last else "not yet"
    PAGE.write_text(build_page(cfg, recs, missing, stamp, len(extras), len(extra_recs)), encoding="utf-8")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ris = [refcheck.to_ris(r, k, ["suggested-reading"]) for k, r in extra_recs.items()]
    bib = [refcheck.to_bib(r, k, ["suggested-reading"]) for k, r in extra_recs.items()]
    (OUT_DIR / "readings-extra.ris").write_text("".join(x + "\n" for x in ris), encoding="utf-8")
    (OUT_DIR / "readings-extra.bib").write_text(
        f"% Suggested readings not in the seed list: {len(bib)} works checked against OpenAlex/Crossref.\n"
        "% Built by scripts/readings.py from config/readings.yaml. Import into Zotero.\n\n" + "\n".join(bib),
        encoding="utf-8")
    with CHECK.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    print(f"\n{len(extra_recs)} of {len(extras)} extras verified; {len(set(missing))} keys left off: {sorted(set(missing))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
