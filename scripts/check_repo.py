#!/usr/bin/env python3
"""Quality checks run on every push (see .github/workflows/checks.yml).

FAIL (stops the check run):
  - any committed file over 5 MB
  - any PDF in the repo (papers are linked by DOI, never stored)
  - anything that looks like a phone number or email address in fieldnotes/

WARN (shown in the run log, does not stop it):
  - fact lines on case-study pages without a citation
  - literature entries flagged as unverified (from phase 3)
  - pages whose front-matter is missing fields their template requires

Run locally from the repo root:  python scripts/check_repo.py
Exit code 1 means at least one FAIL.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 5 * 1024 * 1024
FIELDNOTE_DIRS = ["fieldnotes"]

# Phone numbers: Indian mobiles (+91 optional, 10 digits starting 6-9) and generic
# international numbers (+ then 8-15 digits, spaces/dashes allowed).
PHONE_RES = [
    re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    re.compile(r"(?<![\w])\+\d[\d\s().-]{7,17}\d"),
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
CITATION_RE = re.compile(r"\[@[^\]]+\]|@[A-Za-z0-9_:-]+|\[\^[^\]]+\]|\]\(https?://|<https?://|doi\.org/")
PLACEHOLDER_RE = re.compile(r"TODO|TBD|to be (filled|added|checked)|placeholder|_\(.*\)_|^\s*[-*]\s*$|\{\{|<!--", re.I)

# Sections on case pages where every bullet or table row must carry a source.
FACT_SECTIONS = re.compile(r"^#{2,3}\s+(institutions|timeline|governance|history|founding)", re.I)

fails: list[str] = []
warns: list[str] = []


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
        names = [n for n in out.stdout.decode("utf-8", "replace").split("\0") if n]
        if names:
            return [ROOT / n for n in names]
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    skip = {".git", "_site", ".quarto", "data/raw"}
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel = Path(dirpath).relative_to(ROOT).as_posix()
        dirnames[:] = [d for d in dirnames if f"{rel}/{d}".lstrip("./") not in skip and d not in skip]
        files += [Path(dirpath) / f for f in filenames]
    return files


def front_matter(text: str) -> dict:
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            try:
                return yaml.safe_load(text[3:end]) or {}
            except yaml.YAMLError:
                return {}
    return {}


def check_sizes_and_pdfs(files: list[Path]) -> None:
    for f in files:
        if not f.is_file():
            continue
        rel = f.relative_to(ROOT).as_posix()
        if f.stat().st_size > MAX_BYTES:
            fails.append(f"{rel}: {f.stat().st_size / 1e6:.1f} MB is over the 5 MB limit; keep it in data/raw and regenerate it with a script")
        if f.suffix.lower() == ".pdf":
            fails.append(f"{rel}: PDFs are not stored in the repo; link the paper by DOI or publisher page instead")


def check_fieldnotes(files: list[Path]) -> None:
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if not any(rel.startswith(d + "/") for d in FIELDNOTE_DIRS) or not f.is_file():
            continue
        if f.suffix.lower() not in {".md", ".qmd", ".txt", ".csv", ".yaml", ".yml", ".json"}:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if EMAIL_RE.search(line):
                fails.append(f"{rel}:{n}: looks like an email address; field notes must not hold contact details")
            if any(r.search(line) for r in PHONE_RES):
                fails.append(f"{rel}:{n}: looks like a phone number; field notes must not hold contact details")


def check_case_citations(files: list[Path]) -> None:
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if not rel.startswith("cases/") or f.suffix not in {".qmd", ".md"} or f.name == "index.qmd":
            continue
        in_facts = False
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("#"):
                in_facts = bool(FACT_SECTIONS.match(line))
                continue
            if not in_facts:
                continue
            is_fact_line = re.match(r"^\s*([-*]|\d+\.)\s+\S", line) or (line.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line))
            if not is_fact_line or PLACEHOLDER_RE.search(line):
                continue
            if line.strip().startswith("|") and re.search(r"\|\s*(year|event|institution|rule|source)\s*\|", line, re.I):
                continue  # table header row
            if not CITATION_RE.search(line):
                warns.append(f"{rel}:{n}: fact without a citation: {line.strip()[:90]}")


def check_literature() -> None:
    lib = ROOT / "data" / "derived" / "literature.json"
    if not lib.exists():
        return
    import json
    try:
        items = json.loads(lib.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        warns.append("data/derived/literature.json could not be read")
        return
    bad = [i for i in items if not i.get("verified")]
    if bad:
        warns.append(f"{len(bad)} literature entries are not verified against OpenAlex or Crossref (see Library page)")


def check_seed_and_citations(files: list[Path]) -> None:
    """Seed candidates that failed the reference check, and [@key] citations with no entry."""
    import csv
    import re
    seed = ROOT / "data" / "derived" / "seed_check.csv"
    if seed.exists():
        with seed.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        bad = [r["key"] for r in rows if r.get("verified") != "yes"]
        if bad:
            warns.append(f"{len(bad)} seed candidates could not be verified and are left out of the seed list: "
                         + ", ".join(bad[:15]) + (" ..." if len(bad) > 15 else ""))
    bib = ROOT / "references" / "references.bib"
    keys = set(re.findall(r"@\w+\{([^,\s]+),", bib.read_text(encoding="utf-8"))) if bib.exists() else set()
    cite = re.compile(r"(?<![\w.])-?@([A-Za-z][\w:.#$%&+?<>~/-]*\w)")
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if f.suffix not in {".qmd", ".md"} or not rel.startswith(("theory/", "cases/", "glossary/", "atlas/", "about/")):
            continue
        text = f.read_text(encoding="utf-8")
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        text = re.sub(r"`[^`]*`", "", text)
        text = re.sub(r"\S+@\S+\.\w+", "", text)  # e-mail-like strings are not citations
        found = {k for k in cite.findall(text) if "[" in text}
        missing = sorted(k for k in found if k not in keys and not k.startswith(("fig-", "tbl-", "sec-", "eq-")))
        if missing:
            warns.append(f"{rel}: cites {', '.join(missing)}, which is not in references/references.bib")


def check_front_matter(files: list[Path]) -> None:
    needs = {
        "ideas/": ["title", "status"],
        "fieldnotes/": ["title", "site_id", "date"],
        "literature/notes/": ["zotero_key"],
        "data-catalogue/": ["title", "access"],
        "theory/": ["title", "review_status"],
        "glossary/": ["title", "review_status"],
        "cases/": ["title", "site_id"],
    }
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if f.suffix not in {".qmd", ".md"} or f.name in {"index.qmd", "README.md"} or rel == "cases/compare.qmd":
            continue
        for prefix, fields in needs.items():
            if rel.startswith(prefix):
                fm = front_matter(f.read_text(encoding="utf-8"))
                missing = [k for k in fields if not fm.get(k)]
                if missing:
                    warns.append(f"{rel}: front-matter is missing {', '.join(missing)}")
                if prefix == "ideas/" and fm.get("status") not in (None, "open", "exploring", "parked", "dropped"):
                    warns.append(f"{rel}: status should be open, exploring, parked or dropped")


def main() -> int:
    files = tracked_files()
    check_sizes_and_pdfs(files)
    check_fieldnotes(files)
    check_case_citations(files)
    check_literature()
    check_seed_and_citations(files)
    check_front_matter(files)
    gh = os.environ.get("GITHUB_ACTIONS") == "true"
    for w in warns:
        print(f"::warning::{w}" if gh else f"WARN  {w}")
    for e in fails:
        print(f"::error::{e}" if gh else f"FAIL  {e}")
    print(f"\n{len(fails)} failure(s), {len(warns)} warning(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
