# Job search — rank

Persist set = `./references/flows/flow-match-gate.md`. Chat lists that set by level (`perfect_fit`, `strong`, `medium`, per `job-match/references/contracts/contract-match.md` "Fit levels"), then `eligibility` `confirmed` before `unknown`; retain stable input order for ties. No other sort.

`# Job Search · {YYYY-MM-DD} · {n} live · {n} contacts · {n} defects`

- `live` = persist-set size
- `contacts` = public email or @handle on those rows
- `defects` = pack verdicts `defect: {name}` and `auth_gate`

Then each persist-set row:

`{Level label}  {company} — {title}`

`{Level label}` is the level's display name from "Fit levels" (Perfect fit, Strong, Medium); never print a number.
`   {url}`

Then `{n} dossiers → {abs Profile root}/scout/jobs/`

For selected-profile board API searches, print the board coverage counts
defined in **Board API route** in `./references/flows/flow-search.md`.
Separately report posting-level browser fallbacks attempted, recovered, and
unresolved from extraction. Name failure reasons under Gaps; successful empty
boards and incomplete coverage are distinct outcomes.

`### Gaps` — skipped, tool defects, uncertain, extract invalid, kit drop (one line per row, `./references/flows/flow-gate.md`), match below bar, match insufficient info, match blocked, match unavailable. Omit if empty.
