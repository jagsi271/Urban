---
title: SHRUG (Socioeconomic High-resolution Rural-Urban Geographic Platform for India)
dataset_id: shrug
publisher: Development Data Lab
measures: Census, economic census, election, night-light and forest-cover variables linked at town, village and constituency level
geography: India; about 5,000 towns, 500,000 villages and 4,000 assembly constituencies
years: Varies by module, roughly 1990–2013 in the first release; use version 2.0 or newer
licence: CC BY-NC-SA 4.0 (non-commercial, share-alike)
access: open
access_method: Free download from the Development Data Lab SHRUG site
url: https://www.devdatalab.org/shrug
used_by_scripts: []
last_checked: '2026-12-15'
draft: false
---

## What it measures

A set of Indian datasets joined on common town, village and constituency codes. According to
the [authors' introduction on Ideas for India](https://www.ideasforindia.in/topics/miscellany/the-shrug-a-new-high-resolution-data-platform-for-research-on-india2.html)
(13 March 2020), it covers population and public goods for towns and villages (1991–2011),
firm employment and location (1990–2013), state assembly results (1980–2018), night lights
(1994–2013), forest cover (2000–2014) and consumption estimates from the 2012 Socio Economic and
Caste Census.

## Coverage

All of India, at a finer level than the district. Towns are Census towns, so a campus inside a
large city falls in the city's single town record; for big cities it works better for the
corridor and peri-urban cases (Greater Noida, Sonipat, Kota's outskirts) than for a single ward.

## Licence and access

Open and free under CC BY-NC-SA 4.0, per the [SHRUG page](https://www.devdatalab.org/shrug)
(checked 15 Dec 2026): non-commercial use with attribution, and adapted data shared under the
same terms. Version 1.5 IDs do not match version 2.0, so use 2.0 or newer. Users are asked to
cite each module they use and to share data they link to SHRUG once their work is published. The main citation
is Asher, Lunt, Matsuura and Novosad (2021), "Development research at high geographic
resolution", *World Bank Economic Review* 35(4): 845–871.

## Known problems

- Census town boundaries change between rounds, so a town can split, merge or become part of a
  city; the SHRUG keys handle this, but the matching needs checking for each case.
- Several modules stop around 2013 and miss the coaching boom of the last decade.

## How this workspace uses it

Not used by a script yet. It is the natural source for population, firm and public-goods change
around Tier 1 cases outside the big metros, alongside the [Census of India](census-india.md).

*Note added by Claude, 15 Dec 2026; needs your review.*
