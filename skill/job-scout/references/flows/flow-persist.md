# Job scout — persist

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
