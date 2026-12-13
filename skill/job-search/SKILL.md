---
name: job-search
description: "Find and rank live job openings from operator-selected search packs or ad-hoc site URLs, report results, and persist job dossiers. List-only. Use when the user runs /job-search or asks to find, search, or scout openings."
argument-hint: "[all | <pack-id>…] [<url>…] | refresh [--typesafe]"
disable-model-invocation: true
---

# Job search

Find, rank, and persist live openings from search packs or ad-hoc site URLs.

Profile: load `job-profile`'s edit path; a resolver stop means no
profile, so stop here. The profile skill owns the read set and card derivation
(`job-profile/references/flows/flow-show.md`,
`job-profile/references/schemas/schema-profile-card.md`). Never enter its
mutation flow. Resolve `data/*` against Profile root.

Store law: load the `job-store` skill now; obey it end-to-end.

Skill-local files: `./references/**` and `./scripts/*.py` only. Resolve both
against the directory containing this loaded `SKILL.md`, never the caller's CWD.
Read `./references/flows/flow-run.md` now.
Load each additional reference only when that flow names it.
