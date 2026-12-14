---
title: VIIRS night-time lights (annual VNL)
dataset_id: viirs
publisher: Earth Observation Group, Payne Institute, Colorado School of Mines
measures: Yearly average night-time light from the VIIRS satellite sensor
geography: Global; 15 arc-second grid (about 500 m)
years: 2012 onwards, yearly (versions 2.1 and 2.2)
licence: CC BY 4.0 for many VNL products (check the EOG licence for each file)
access: registration
access_method: Download from EOG (free account may be needed); also in Google Earth Engine
url: https://eogdata.mines.edu/products/vnl/
used_by_scripts: []
last_checked: '2026-12-14'
draft: false
---

## What it measures

How bright the ground is at night, averaged over a year with clouds, fires and other
short-lived lights removed. It's a rough proxy for activity and built-up growth.

## Coverage

Global, 15 arc-second cells. Yearly from 2012 ([EOG VNL page](https://eogdata.mines.edu/products/vnl/)).

## Licence and access

EOG lists CC BY 4.0 for many VNL products. Downloading from EOG needs a free account: on
14 December 2026 its download links sent a script to a sign-in page. NASA's Black Marble
version (LAADS) also needs a free Earthdata account. Cite it as: Elvidge et
al. (2021), "Annual time series of global VIIRS nighttime lights derived from monthly
averages: 2012 to 2019", *Remote Sensing* 13(5), 922, doi:[10.3390/rs13050922](https://doi.org/10.3390/rs13050922).

## Known problems

- About 500 m cells, so the 500 m ring holds only a few cells. Use the 2 km ring.
- Starts in 2012, after most Tier 1 institutions opened. It can show change around newer
  campuses (Sonipat, Greater Noida, Gachibowli), not older ones.
- Bright sources like highways and malls can dominate a ring.

## How this workspace uses it

Not used directly yet, because the download needs an account. The workspace uses the open
[harmonized DMSP and VIIRS series](night-lights-harmonized.md) instead, which converts VIIRS to
the older DMSP scale and reaches back to 1992. To add this 500 m series, create a free account,
store its token as a repository secret, and extend `scripts/change_over_time.py` (see the README).
