"""Build data/derived/dashboard.json for the home page.

Counts, the latest radar digest, pages changed recently (from git history) and pages that
still say they need review. Run by the "Build and publish site" Action before `quarto render`;
safe to run locally: python scripts/dashboard.py
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "derived" / "dashboard.json"
SKIP_DIRS = {"_site", "_templates", "data", "config", "scripts", "references", ".github", ".quarto"}


def front_matter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    try:
        return yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        return {}


def pages(folder: str, exclude=("index.qmd",)) -> list[Path]:
    d = ROOT / folder
    return sorted(p for p in d.rglob("*.*") if p.suffix in (".md", ".qmd") and p.name not in exclude
                  and not front_matter(p).get("draft"))


def html_url(rel: str) -> str:
    return re.sub(r"\.(qmd|md)$", ".html", rel)


def csv_count(path: Path, col: str, val: str) -> int:
    if not path.exists():
        return 0
    with path.open(encoding="utf-8") as fh:
        return sum(1 for r in csv.DictReader(fh) if r.get(col) == val)


def latest_radar() -> dict:
    files = sorted((ROOT / "radar").glob("20*.md"))
    if not files:
        return {}
    f = files[-1]
    fm = front_matter(f)
    items, section = [], ""
    for line in f.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        m = re.match(r"- \[(.+?)\]\((\S+?)\)(.*)", line)
        if m and len(items) < 8:
            rest = [x.strip() for x in m.group(3).split("·") if x.strip()]
            year = next((x for x in rest if re.fullmatch(r"\d{4}", x)), "")
            items.append({"title": m.group(1).replace("\\_", "_"), "url": m.group(2), "search": section, "year": year})
    return {"date": str(fm.get("date", f.stem)), "description": fm.get("description", ""),
            "page": html_url(f"radar/{f.name}"), "items": items}


def recent_changes(n: int = 10) -> list[dict]:
    try:
        log = subprocess.run(["git", "log", "-n", "80", "--name-only", "--date=short", "--format=@@%ad"],
                             cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except Exception:
        return []
    seen, out, day = set(), [], ""
    special = {"config/readings.yaml": "literature/readings.qmd", "config/seed_candidates.yaml": "literature/index.qmd",
               "config/sites.yaml": "atlas/index.qmd"}
    for line in log.splitlines():
        if line.startswith("@@"):
            day = line[2:]
            continue
        rel = special.get(line.strip(), line.strip())
        if not rel or rel in seen or not rel.endswith((".qmd", ".md")) or rel in ("README.md", "index.qmd"):
            continue
        if rel.split("/")[0] in SKIP_DIRS or rel.split("/")[0].startswith("."):
            continue
        p = ROOT / rel
        if not p.exists():
            continue
        fm = front_matter(p)
        if fm.get("draft"):
            continue
        seen.add(rel)
        out.append({"title": str(fm.get("title", p.stem)), "url": html_url(rel), "date": day,
                    "section": rel.split("/")[0] if "/" in rel else "home"})
        if len(out) >= n:
            break
    return out


SECTION_NAMES = {"glossary": "Glossary terms", "theory": "Theory map pages", "methods": "Methods kit instruments",
                 "cases": "Case pages", "data-catalogue": "Data catalogue pages", "literature": "Literature pages",
                 "atlas": "Atlas pages", "ideas": "Ideas", "fieldnotes": "Field notes"}


def needs_review() -> list[dict]:
    """Pages that still say they need review, grouped by section."""
    groups: dict[str, dict] = {}
    for p in sorted(ROOT.rglob("*.*")):
        rel = p.relative_to(ROOT).as_posix()
        top = rel.split("/")[0]
        if p.suffix not in (".md", ".qmd") or "/" not in rel or top in SKIP_DIRS or top in ("about", "radar") or top.startswith("."):
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if front_matter(p).get("draft") or not re.search(r"needs (your|my) review|badge-review", text, flags=re.I):
            continue
        g = groups.setdefault(top, {"title": SECTION_NAMES.get(top, top.title()), "url": f"{top}/index.html", "count": 0})
        g["count"] += 1
    return sorted(groups.values(), key=lambda x: -x["count"])


def main() -> int:
    d = ROOT / "data" / "derived"
    readings_cfg = yaml.safe_load((ROOT / "config" / "readings.yaml").read_text(encoding="utf-8"))
    ideas = pages("ideas")
    status = {}
    for p in ideas:
        s = str(front_matter(p).get("status", "open"))
        status[s] = status.get(s, 0) + 1
    with (d / "sites.csv").open(encoding="utf-8") as fh:
        sites = list(csv.DictReader(fh))
    counts = {
        "sites": len(sites),
        "tier1": sum(1 for s in sites if s.get("tier") == "1"),
        "cases": len(pages("cases", ("index.qmd", "compare.qmd"))),
        "datasets": len(pages("data-catalogue")),
        "seed_verified": csv_count(d / "seed_check.csv", "verified", "yes"),
        "readings_added": csv_count(d / "readings_check.csv", "verified", "yes"),
        "documents": len((readings_cfg.get("documents") or {}).get("items", [])),
        "glossary": len(pages("glossary")),
        "methods": len(pages("methods")),
        "fieldnotes": len(pages("fieldnotes")),
        "ideas": len(ideas),
        "ideas_by_status": status,
    }
    data = {"built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "counts": counts,
            "radar": latest_radar(), "recent": recent_changes(), "review": needs_review()}
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    # Glossary cards for the flashcards page (tools/flashcards.qmd).
    cards = []
    for g in pages("glossary"):
        fm = front_matter(g)
        if fm.get("title") and fm.get("plain"):
            cards.append({"term": fm["title"], "plain": fm["plain"],
                          "url": html_url(g.relative_to(ROOT).as_posix()),
                          "review": str(fm.get("review_status", ""))})
    (d / "glossary.json").write_text(json.dumps(cards, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
