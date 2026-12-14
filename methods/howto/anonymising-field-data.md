---
title: "How-to: anonymising field data"
kind: howto
audience: researcher
form_language: en
draft: false
---

## The rule

No identifiable field data in this repository: no names, phone numbers, emails or addresses of
respondents. Field notes use anonymised IDs. The quality check fails a push that puts something
that looks like a phone number or email address into `fieldnotes/`.

## IDs

Use `SITE-GROUP-NUMBER`, for example `MN-S-014` (Mukherjee Nagar, student, 14th) or `KO-L-003`
(Kota, landlord, 3rd). Group letters: S student, L landlord or PG owner, K shopkeeper,
R long-term resident, C coaching staff, O official.

## The key file

Keep one file that links IDs to contact details, encrypted, outside the repository (and outside any
folder that syncs to it). Destroy it when your ethics approval says.

## Before committing a field note

- Replace names of people with IDs or roles ("a PG owner on the main road").
- Remove house numbers, exact lanes for private homes, and anything that would identify a small
  business owner (a unique shop name plus its street is enough to identify someone).
- Blur faces and number plates in photos; crop out phone numbers on signs.
- Quotes: remove details that would let neighbours recognise the speaker.
- Public figures and officials speaking in their role can be named only if they agreed to it.

## If something slips through

Remove it in a new commit and tell your supervisor. Note that git history keeps old versions: for
real personal data, the history has to be rewritten and the repository's cached copies cleared.
