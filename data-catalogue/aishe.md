---
title: 'AISHE: All India Survey on Higher Education'
dataset_id: aishe
publisher: Department of Higher Education, Ministry of Education
measures: 'Every higher-education institution in India: universities, colleges and standalone institutions, with enrolment, teachers and infrastructure'
geography: India; institution, district, state
years: Annual since 2010–11
licence: Open Government Licence – India (for the AIKosh copies)
access: open
access_method: AISHE portal and directory; institution lists on AIKosh
url: https://aishe.gov.in/
used_by_scripts:
- scripts/tier2_wikidata.py (through Wikidata's AISHE code)
last_checked: '2026-12-14'
draft: false
---

## What it measures

The government's yearly census of higher education. Each institution has an **AISHE code**:
`U-` for universities, `C-` for colleges and `S-` for standalone institutions. The survey
collects enrolment, teachers, infrastructure, scholarships and accreditation
([Wikipedia summary](https://en.wikipedia.org/wiki/All_India_Survey_on_Higher_Education)).

## Coverage

All India, every year since 2010–11. The institution directory lists the AISHE code, name,
state, district, year of establishment and an urban/rural location field. AIKosh carries
copies of the [university list](https://aikosh.indiaai.gov.in/home/datasets/details/all_universities_as_per_aishe_dashboard.html)
and the [college list](https://aikosh.indiaai.gov.in/home/datasets/details/all_colleges_as_per_aishe_dashboard_3.html)
from the AISHE directory, under the Open Government Licence – India.

## Licence and access

- AISHE reports and the online directory are free to view.
- The AIKosh copies are listed as Open Government Licence – India. Downloading them may need
  an AIKosh sign-in. I haven't checked that.

## Known problems

- **No coordinates.** The directory gives state and district, not a location, so institutions
  can't be mapped from AISHE alone.
- **Scripted downloads fail.** The AISHE directory's web server sent an incomplete security
  certificate when the workspace's GitHub Action tried it (14 Dec 2026), so it can't be fetched
  automatically. The workspace doesn't switch off certificate checks to get round that.
- Self-reported by institutions; reports note non-response by some colleges each year.

## How this workspace uses it

The Tier 2 atlas uses Wikidata items that carry an AISHE code (Wikidata property
[P6392](https://www.wikidata.org/wiki/Property:P6392)) and a coordinate. That gives every Tier 2
point a link back to the AISHE list. Institutions with no Wikidata entry, or no precise
coordinate there, are not on the map yet. To measure that gap, put the AISHE directory download
in `data/raw/aishe/` (see `data/raw/README.md`).
