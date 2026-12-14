"""Create a case-study page for every Tier 1 site that does not have one yet.

    python3 scripts/new_case_pages.py

Existing pages are never touched, so your own text is safe: the script only adds
cases/<site-id>.qmd for a Tier 1 site in config/sites.yaml that has no page.
Atlas numbers and founding years on the pages are filled in by assets/case.js from
data/derived/case_data.json each time the site is built, so they stay current.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# Cited facts found and checked by hand on 2026-12-14. Each line carries its own source.
MOE_2024 = (
    "- January 2024: the Ministry of Education sent the states and union territories the "
    "*Guidelines for Registration and Regulation of Coaching Center 2024*, asking them to regulate "
    "coaching centres through their own legal framework. The guidelines ask for prior registration, "
    "no enrolment below 16 years of age (or only after the secondary school examination), tutors who "
    "are at least graduates, no promises of rank or marks, at least one square metre per student in a "
    "class, no more than five hours of coaching a day and pro-rata refunds within 10 days; the fines "
    "are Rs 25,000 for a first offence and Rs 1,00,000 for a second, then the registration is revoked. "
    "Whether and how this state has adopted them: TODO. "
    "([Ministry of Education, guidelines and covering letter of 16 January 2024]"
    "(https://education.gov.in/sites/upload_files/mhrd/files/document-reports/Guideliens_Coaching_Centres_en.pdf))"
)
RAJASTHAN_2025 = (
    "- 23 September 2025: the *Rajasthan Coaching Centres (Control and Regulation) Act, 2025* "
    "(Act No. 16 of 2025) received the Governor's assent. It covers centres coaching more than "
    "100 students in a study programme and sets fines of Rs 50,000 for a first violation and "
    "Rs 2,00,000 for a second ([Act text, via PRS Legislative Research]"
    "(https://prsindia.org/files/bills_acts/acts_states/rajasthan/2025/Act16of2025RJ.pdf)). "
    "PRS's brief on the Bill as introduced in March 2025 describes registration by a district "
    "committee chaired by the District Magistrate and a required counselling system; the Bill went "
    "to a select committee, so check these points against the Act "
    "([PRS legislative brief](https://prsindia.org/files/bills_acts/bills_states/rajasthan/2025/"
    "Legislative_Brief_Rajasthan_Coaching_Centres_(Control_and_Regulation)_Bill_2025.pdf))."
)
ORN_GOV = [
    "- 27 July 2024: at least three UPSC aspirants drowned when the basement of a coaching centre, "
    "Rau's IAS Study Circle, flooded. Police registered an FIR against the owner and coordinator, and "
    "Delhi's mayor called for action against coaching centres running commercial activity in "
    "basements in violation of building bye-laws "
    "([Scroll, 28 July 2024](https://scroll.in/latest/1071295/scroll_in)).",
    "- 2 August 2024: the Delhi High Court moved the investigation to the CBI. The Municipal "
    "Corporation of Delhi told the court that the area's stormwater drain was dysfunctional and "
    "encroached upon by shopkeepers and residents "
    "([Scroll, 2 August 2024](https://scroll.in/latest/1071575/delhi-high-court-orders-cbi-probe-into-drowning-of-three-upsc-aspirants-at-coaching-centre)).",
    "- What changed afterwards (basement sealing, drain work, any new Delhi rules): TODO.",
]
ORN_TIMELINE = [
    "- 27 July 2024: basement flooding deaths at a coaching centre; see Governance and regulation "
    "below ([Scroll, 28 July 2024](https://scroll.in/latest/1071295/scroll_in)).",
]

LIT_BY_KIND = {
    "coaching-hub": ["bhorkar2018expansion", "sujatha2014private", "bray2017schooling", "jeffrey2010timepassbook"],
    "exam-prep-district": ["kim2010private", "dawson2010private", "bray2017schooling"],
    "university-district": ["goddard2013university", "perry2005university", "bromley2006campus"],
    "college-town": ["gumprecht2008american", "goddard2013university", "smith2009student"],
    "education-city": ["kleibert2021transnational", "knight2014international", "yigitcanlar2008rising"],
    "knowledge-park": ["yigitcanlar2008rising", "knight1995knowledge", "kleibert2021transnational"],
    "branch-campus-zone": ["kleibert2021transnational", "wilkins2012international", "knight2011education"],
    "student-housing-market": ["reynolds2020geographies", "kinton2018frontiers", "hubbard2009geographies"],
}
LIT_BY_SITE = {
    "leeds-headingley": ["smith2005gentrification", "smith2007studentification"],
    "philadelphia-university-city": ["ehlenz2016neighborhood", "ehlenz2018defining", "birch2013universities"],
    "guangzhou-hemc": ["he2015consuming"],
    "shanghai-songjiang": ["wu2016state"],
    "doha-education-city": ["vora2018teach"],
    "dubai-knowledge-park": ["ewers2013knowledge"],
    "melbourne-pbsa": ["fincher2009unintended", "fincher2011enacting"],
    "bengaluru": ["goldman2011speculative"],
}
LIT_DELHI = ["ghertner2015rule", "bhan2016public", "dupont2011dream"]
LIT_INDIA = ["agarwal2009indian"]
COACHING_KINDS = {"coaching-hub"}


def bib_keys() -> set[str]:
    import re
    text = (ROOT / "references" / "references.bib").read_text(encoding="utf-8")
    return set(re.findall(r"^@\w+\{([^,]+),", text, flags=re.M))


def literature(site: dict, keys: set[str]) -> list[str]:
    out: list[str] = []
    for k in LIT_BY_SITE.get(site["id"], []) + LIT_BY_KIND.get(site.get("kind", ""), []):
        if k not in out:
            out.append(k)
    if site.get("country") == "IN":
        extra = LIT_DELHI if site.get("city") == "Delhi" else LIT_INDIA
        out += [k for k in extra if k not in out]
    if site.get("country") != "US":
        out = [k for k in out if k != "gumprecht2008american"]
    return [k for k in out if k in keys]


def page(site: dict, keys: set[str]) -> str:
    sid = site["id"]
    india_coaching = site.get("country") == "IN" and (
        site.get("kind") in COACHING_KINDS
        or any(i.get("type") == "coaching" for i in site.get("institutions") or [])
    )
    gov: list[str] = []
    timeline: list[str] = []
    if india_coaching:
        gov.append(MOE_2024)
    if sid == "delhi-old-rajinder-nagar":
        gov += ORN_GOV
        timeline += ORN_TIMELINE
    if sid == "kota-coaching":
        gov.append(RAJASTHAN_2025)
    gov.append("- Zoning and land use: TODO")
    gov.append("- PG and hostel rules: TODO")
    timeline.append("- TODO")
    lit = literature(site, keys)
    lit_lines = [f"- [@{k}]" for k in lit] or ["- TODO"]
    fm = {
        "title": site["name"],
        "site_id": sid,
        "tier": 1,
        "city": site.get("city", ""),
        "country": site.get("country", ""),
        "kind": site.get("kind", ""),
        "themes": [],
        "regions": [site["world_region"]] if site.get("world_region") else [],
        "last_updated": dt.date.today().isoformat(),
        "draft": False,
    }
    head = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
    return f"""---
{head}
---

::: {{.callout-note appearance="simple"}}
Every fact on this page needs a source: a citation like `[@smith2019]` (key from the
bibliography), a footnote, or a link. The quality check warns about fact lines without one.
Leave a line as `- TODO` until you have a source. The map, the counts and the founding
years below are filled in automatically; everything else on this page is yours to edit.
:::

## Location and atlas metrics

<div id="case-atlas" data-site="{sid}" data-base="../data/derived/"></div>

## Institutions and founding dates

<div id="case-institutions"></div>

Years marked *unchecked* come from Wikidata and have not been checked. To record a checked
year, add `founded:` and `founded_source:` to the institution in `config/sites.yaml`.

## Timeline of urban change

<div id="case-change"></div>

{chr(10).join(timeline)}

## Governance and regulation

Zoning, PG and hostel rules, coaching regulations, enforcement.

{chr(10).join(gov)}

## Key literature

Works to start with, from the checked seed list. They were picked by topic; unless a
title names this place, they do not study it.

{chr(10).join(lit_lines)}

## Open questions

- 

## My notes


## References

::: {{#refs}}
:::
"""


def main() -> None:
    sites = yaml.safe_load((ROOT / "config" / "sites.yaml").read_text(encoding="utf-8"))["sites"]
    keys = bib_keys()
    made = 0
    for s in sites:
        if s.get("tier") != 1:
            continue
        path = ROOT / "cases" / f"{s['id']}.qmd"
        if path.exists():
            continue
        path.write_text(page(s, keys), encoding="utf-8")
        made += 1
        print("created", path.relative_to(ROOT))
    print(f"{made} new page(s)")


if __name__ == "__main__":
    main()
