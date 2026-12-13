---
name: job-inbox
description: "Check Gmail for replies to tracked applications and write lifecycle status onto existing scout/jobs/ dossiers when evidence is strong. Reads mail only. Can also report application outcomes or record an operator-confirmed milestone in history. Use when the user runs /job-inbox, asks if anyone replied, check application email, update status from inbox, or scan for interview / rejection / offer mail."
argument-hint: "[report | all | <company> | <title> | <dossier>…]"
---

# Job inbox

Profile root: read `job-profile/references/flows/flow-resolve-root.md` now; obey it end-to-end. Resolve `scout/` and `data/*` against Profile root
(not CWD, not skill dir). Unreadable required file → stop and say so.

Store law: load the `job-store` skill now; obey it end-to-end.

Skill-local: `./references/**` only.

A dry run never writes. Never guess an application date, outcome or evidence.
For either history request below, load
`job-store/references/contracts/contract-history.md` and finish without opening Gmail.

- For a history report, use `report`. Label rates as recorded invitations.
  State that the report does not verify inbox coverage, even with no gaps.
  Earlier reviews may have kept only the latest stage in a thread. Suggest
  a named inbox review or `/job-inbox all` to check rejected dossiers.
- For an explicit operator confirmation of a dated milestone, use `outcome`.

Otherwise read `./references/flows/flow-inbox.md` now.
Load each additional reference only when that flow names it.
