# Job scout — run

List only. Never apply, message, or connect.
Write-set: `scout/jobs/*.md` + lock furniture per job-store `contract-persistence.md`,
plus `scout/runtime/{pack id}.json` collector state for `kind: companies` packs,
plus job-match's run-scoped temp directory outside Profile root during the match gate,
removed before this run ends.

Read each in order; obey it end-to-end:

1. `./references/flows/flow-preflight.md`
2. `./references/flows/flow-search.md`, including merge. Skip under `refresh`.
3. `./references/flows/flow-extract.md`, including its row validation.
4. `./references/flows/flow-gate.md`
5. `./references/flows/flow-rank.md`, which takes its persist set from `./references/flows/flow-match-gate.md`.
6. Persist, below.

## Persist

Write the persist set per job-store schema + persistence. One dossier per
persist-set row. After the write, if another readable dossier has a different
normalized `url` and the same `company` and `title` slug (schema-dossier
"Filename"), name the pair under Gaps as `equivalent of scout/jobs/{other}`.
Write no log line for it: `job-store/references/flows/flow-queue.md` clause 5
finds the pair from the store. Do not merge. Do not change `url`. A new
dossier ends at the ownership marker; scout writes no creation line.
No dossier for kit drop or uncertain. Existing dead dossier → closure log only.
Each dossier's body is the row's `posting` under `## Posting`, formatted and
neutralized per schema-dossier "Posting body"; frontmatter carries the gate keys
per "Gate keys" and `source` from the row's provenance. A rewrite of a dossier
still in the legacy shape (`## Verdict`, `## Posting facts`, `## The role`) or
flagged `incomplete: true` replaces the whole scout-owned body and drops the flag.

Under `refresh` every row already owns a dossier: a row that leaves the persist
set keeps its body and `status:` untouched beyond the schema's re-run rules for
dead and `incompatible`, but every re-extracted row that is not `dead` still
bumps `last_seen` so the next sweep moves past it, and Gaps names it.
