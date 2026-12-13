---
name: job-match
description: "Deep-rank saved job dossiers, score one named dossier, or score one posting already in the conversation against MatchingPolicy. Returns a read-only fit report plus source-grounded resume guidance for displayed jobs. Also lists saved dossiers without scoring."
argument-hint: "list [all | status-board | <dossier>] | [all | <dossier>] [--exclude <status>[,…]] [--top <n>] [--typesafe]"
---

# Job match

Resolve Profile root per `job-profile/references/flows/flow-resolve-root.md`, then load the `job-store` skill.
`scout/` and every `data/*` path resolve against Profile root, not CWD or the skill dir.
Skill-local files: `./references/**` and `./scripts/*.py` only, resolved against this `SKILL.md`'s directory, never the caller's CWD.

First argument exactly `list` → read `./references/flows/flow-job-list.md` with the remaining arguments.
That route is read-only: it never scores or refreshes a posting, and never enters the scoring flow.

Read `./references/flows/flow-match.md` now.
Load each additional reference only when that flow names it.
