"""Shared helpers: look works up in OpenAlex and Crossref, and write RIS and BibTeX.

Used by seed_list.py, literature_sync.py and radar.py. Standard library only.

OpenAlex: an API key is optional. Without one, OpenAlex allows a small free daily
budget (lookups by DOI are free; filtered lists cost a little; keyword search costs more).
Set the repository secret OPENALEX_API_KEY to use your own free key's larger budget.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "campus-city-research-workspace (GitHub Actions; +https://github.com/jagsi271/Urban)"
OPENALEX = "https://api.openalex.org"
CROSSREF = "https://api.crossref.org"
SELECT = "id,doi,display_name,publication_year,type,authorships,primary_location,biblio,open_access"

_last_call = [0.0]


def get_json(url: str, params: dict | None = None, headers: dict | None = None, tries: int = 4):
    """GET a JSON document; returns None on 404. Polite: at most ~8 calls a second."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    h = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    h.update(headers or {})
    for attempt in range(tries):
        wait = 0.12 - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40) as r:
                return json.loads(r.read().decode("utf-8")), dict(r.headers)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None, {}
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < tries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise
    return None, {}


def openalex(path: str, params: dict | None = None):
    params = dict(params or {})
    key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if key:
        params["api_key"] = key
    data, _ = get_json(OPENALEX + path, params)
    return data


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"<[^>]+>", " ", s)  # stray HTML in titles
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def similar(a: str, b: str) -> float:
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    # A subtitle dropped on one side still counts as a match if the main title agrees.
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 25 and long_.startswith(short):
        return 0.95
    return difflib.SequenceMatcher(None, a, b).ratio()


def clean_doi(doi: str | None) -> str:
    if not doi:
        return ""
    doi = doi.strip()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi, flags=re.I)
    return doi.lower()


def surname_in(surname: str, names: list[str]) -> bool:
    if not surname:
        return True
    s = norm(surname)
    return any(s and (s in norm(n).split() or norm(n).endswith(s)) for n in names)


def _from_openalex(w: dict) -> dict:
    loc = w.get("primary_location") or {}
    src = (loc.get("source") or {}) if isinstance(loc, dict) else {}
    b = w.get("biblio") or {}
    authors = [((a.get("author") or {}).get("display_name") or "") for a in (w.get("authorships") or [])]
    return {
        "title": w.get("display_name") or "",
        "authors": [a for a in authors if a],
        "year": w.get("publication_year"),
        "doi": clean_doi(w.get("doi")),
        "type": w.get("type") or "",
        "container": src.get("display_name") or "",
        "publisher": src.get("host_organization_name") or "",
        "volume": b.get("volume") or "",
        "issue": b.get("issue") or "",
        "first_page": b.get("first_page") or "",
        "last_page": b.get("last_page") or "",
        "openalex_id": (w.get("id") or "").rsplit("/", 1)[-1],
        "oa_url": ((w.get("open_access") or {}).get("oa_url")) or "",
    }


def _from_crossref(m: dict) -> dict:
    authors = []
    for a in m.get("author") or []:
        authors.append(" ".join(x for x in [a.get("given"), a.get("family")] if x) or a.get("name", ""))
    year = None
    for k in ("published-print", "published-online", "issued", "created"):
        parts = (m.get(k) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            year = parts[0][0]
            break
    pages = (m.get("page") or "").split("-")
    return {
        "title": (m.get("title") or [""])[0],
        "authors": [a for a in authors if a],
        "year": year,
        "doi": clean_doi(m.get("DOI")),
        "type": m.get("type") or "",
        "container": (m.get("container-title") or [""])[0],
        "publisher": m.get("publisher") or "",
        "volume": m.get("volume") or "",
        "issue": m.get("issue") or "",
        "first_page": pages[0] if pages else "",
        "last_page": pages[1] if len(pages) > 1 else "",
        "openalex_id": "",
        "oa_url": "",
    }


REVIEW_VENUES = {"choice reviews online", "contemporary sociology", "the journal of asian studies"}


def _ok(rec: dict, title: str, surname: str, year) -> tuple[bool, float]:
    sim = similar(title, rec["title"])
    year_ok = (not year) or (not rec["year"]) or abs(int(rec["year"]) - int(year)) <= 2
    # A record with no authors can't confirm who wrote it, and book-review venues copy a book's
    # title exactly, so neither counts as a match.
    auth_ok = surname_in(surname, rec["authors"]) if rec["authors"] else not surname
    # A journal review of a book lists the reviewer first and the book's author later, so for
    # articles the expected author has to be the first one.
    if auth_ok and rec["authors"] and rec.get("type") in ("journal-article", "article", "review"):
        auth_ok = surname_in(surname, rec["authors"][:1])
    review = norm(rec.get("container", "")) in REVIEW_VENUES
    return sim >= 0.88 and year_ok and auth_ok and not review, sim


def verify(title: str, surname: str = "", year=None, doi: str = "") -> dict:
    """Return {'verified': bool, 'verified_by': 'OpenAlex'|'Crossref'|'', 'reason': str, 'record': {...}}."""
    doi = clean_doi(doi)
    # 1. DOI lookups (free in OpenAlex).
    if doi:
        try:
            w = openalex("/works/doi:" + urllib.parse.quote(doi, safe="/"), {"select": SELECT})
        except urllib.error.HTTPError:
            w = None
        if w:
            rec = _from_openalex(w)
            ok, sim = _ok(rec, title or rec["title"], surname, year)
            if ok or not title:
                return {"verified": True, "verified_by": "OpenAlex", "reason": "DOI found in OpenAlex", "record": rec}
        cr, _ = get_json(CROSSREF + "/works/" + urllib.parse.quote(doi, safe="/"))
        if cr and cr.get("message"):
            rec = _from_crossref(cr["message"])
            ok, sim = _ok(rec, title or rec["title"], surname, year)
            if ok or not title:
                return {"verified": True, "verified_by": "Crossref", "reason": "DOI found in Crossref", "record": rec}
    if not title:
        return {"verified": False, "verified_by": "", "reason": "no DOI and no title to search", "record": {}}
    # 2. Crossref bibliographic search first: free, so it spares the OpenAlex daily allowance.
    best, best_sim, errors = None, 0.0, []
    try:
        cr, _ = get_json(CROSSREF + "/works", {"query.bibliographic": f"{title} {surname} {year or ''}".strip(), "rows": 8})
        for m in ((cr or {}).get("message") or {}).get("items", []):
            rec = _from_crossref(m)
            ok, sim = _ok(rec, title, surname, year)
            if ok and sim > best_sim:
                best, best_sim = rec, sim
    except urllib.error.HTTPError as e:
        errors.append(f"Crossref HTTP {e.code}")
    if best:
        # Add the OpenAlex ID through a free DOI lookup, when there is a DOI.
        if best.get("doi"):
            try:
                w = openalex("/works/doi:" + urllib.parse.quote(best["doi"], safe="/"), {"select": "id"})
                if w and w.get("id"):
                    best["openalex_id"] = w["id"].rsplit("/", 1)[-1]
            except urllib.error.HTTPError:
                pass
        return {"verified": True, "verified_by": "Crossref", "reason": f"title match {best_sim:.2f}", "record": best}
    # 3. OpenAlex title search (also finds books and reports with no DOI).
    words = norm(title).split()
    flt = "title.search:" + " ".join(words[:12])
    if year:
        flt += f",publication_year:{int(year) - 2}-{int(year) + 2}"
    try:
        data = openalex("/works", {"filter": flt, "per_page": 10, "select": SELECT})
        for w in (data or {}).get("results", []):
            rec = _from_openalex(w)
            ok, sim = _ok(rec, title, surname, year)
            if ok and sim > best_sim:
                best, best_sim = rec, sim
    except urllib.error.HTTPError as e:
        errors.append(f"OpenAlex HTTP {e.code}")
    if best:
        return {"verified": True, "verified_by": "OpenAlex", "reason": f"title match {best_sim:.2f}", "record": best}
    if errors:
        return {"verified": False, "verified_by": "", "reason": "lookup failed (" + ", ".join(errors) + "); try again later", "record": {}}
    return {"verified": False, "verified_by": "", "reason": "no close match in OpenAlex or Crossref", "record": {}}


# ---------- writing RIS and BibTeX ----------

RIS_TYPES = {"article": "JOUR", "journal-article": "JOUR", "review": "JOUR", "book": "BOOK",
             "book-chapter": "CHAP", "report": "RPRT", "dissertation": "THES", "preprint": "JOUR",
             "posted-content": "JOUR", "monograph": "BOOK", "edited-book": "EDBOOK"}
BIB_TYPES = {"article": "article", "journal-article": "article", "review": "article", "book": "book",
             "book-chapter": "incollection", "report": "techreport", "dissertation": "phdthesis",
             "monograph": "book", "edited-book": "book"}


def split_name(name: str) -> tuple[str, str]:
    parts = name.strip().split()
    if len(parts) <= 1:
        return name.strip(), ""
    particles = {"van", "von", "de", "der", "den", "da", "di", "du", "la", "le"}
    i = len(parts) - 1
    while i > 1 and parts[i - 1].lower() in particles:
        i -= 1
    return " ".join(parts[i:]), " ".join(parts[:i])


def to_ris(rec: dict, key: str, keywords: list[str]) -> str:
    lines = [f"TY  - {RIS_TYPES.get(rec.get('type', ''), 'GEN')}"]
    for a in rec.get("authors", []):
        fam, giv = split_name(a)
        lines.append(f"AU  - {fam}, {giv}".rstrip(", "))
    lines.append(f"TI  - {rec.get('title', '')}")
    if rec.get("year"):
        lines.append(f"PY  - {rec['year']}")
    if rec.get("container"):
        lines.append(("T2" if rec.get("type") == "book-chapter" else "JO") + f"  - {rec['container']}")
    for tag, f in (("VL", "volume"), ("IS", "issue"), ("SP", "first_page"), ("EP", "last_page"), ("PB", "publisher")):
        if rec.get(f):
            lines.append(f"{tag}  - {rec[f]}")
    if rec.get("doi"):
        lines.append(f"DO  - {rec['doi']}")
        lines.append(f"UR  - https://doi.org/{rec['doi']}")
    elif rec.get("openalex_id"):
        lines.append(f"UR  - https://openalex.org/{rec['openalex_id']}")
    for k in keywords:
        lines.append(f"KW  - {k}")
    lines.append(f"N1  - Citation key: {key}. Checked against {rec.get('verified_by', 'OpenAlex/Crossref')}.")
    lines.append("ER  - ")
    return "\n".join(lines) + "\n"


def _bib_escape(s: str) -> str:
    s = str(s).replace("\\", " ").replace("{", "(").replace("}", ")")
    for ch in "&%$#_":
        s = s.replace(ch, "\\" + ch)
    return s


def to_bib(rec: dict, key: str, keywords: list[str] | None = None) -> str:
    t = BIB_TYPES.get(rec.get("type", ""), "misc")
    fields = []
    if rec.get("authors"):
        names = []
        for a in rec["authors"]:
            fam, giv = split_name(a)
            names.append(f"{{{_bib_escape(fam)}}}, {_bib_escape(giv)}".rstrip(", "))
        fields.append(("author", " and ".join(names)))
    fields.append(("title", "{" + _bib_escape(rec.get("title", "")) + "}"))
    if rec.get("year"):
        fields.append(("year", str(rec["year"])))
    if rec.get("container"):
        fields.append(("booktitle" if t == "incollection" else "journal", _bib_escape(rec["container"])))
    for f, name in (("volume", "volume"), ("issue", "number"), ("publisher", "publisher")):
        if rec.get(f):
            fields.append((name, _bib_escape(rec[f])))
    if rec.get("first_page"):
        fields.append(("pages", rec["first_page"] + (f"--{rec['last_page']}" if rec.get("last_page") else "")))
    if rec.get("doi"):
        fields.append(("doi", rec["doi"]))
    elif rec.get("openalex_id"):
        fields.append(("url", f"https://openalex.org/{rec['openalex_id']}"))
    if keywords:
        fields.append(("keywords", ", ".join(keywords)))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields)
    return f"@{t}{{{key},\n{body}\n}}\n"
