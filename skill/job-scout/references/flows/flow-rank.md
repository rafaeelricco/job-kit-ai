# Job scout — rank

`score` 0–10 is the share of a row's `required_skills` that `data/skills.yaml` `skills[].items` hold directly. Run the installed `job-match/scripts/stack.py` (launcher per `job-match/references/flows/flow-match.md` **score**) once with `{"skills": <every skills[].items entry>, "jobs": [{"url", "required_skills"}, …]}` on stdin, each row's `required_skills` as extracted, and take each row's `score`; never compute it by hand. Either list empty → unscored (`—`), returned as `null`; keep that diagnostic value and continue to Job Match. Exit 1, an unreadable script, or no Python 3 launcher → name the `stack_error` or the dependency and end; write nothing this run. Never invent requirements from the profile to score it. `score` is run-local: it is never written to a dossier.

Persist set = `./references/flows/flow-match-gate.md`. Chat lists that set by level (`perfect_fit`, `strong`, `medium`, per `job-match/references/contracts/contract-match.md` "Fit levels"), then `eligibility` `confirmed` before `unknown`; retain stable input order for ties. No other sort.

`# Job Scout · {YYYY-MM-DD} · {n} live · {n} contacts · {n} defects`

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

`### Gaps` — skipped, tool defects, uncertain, extract invalid, kit drop, match below bar, match insufficient info, match blocked, match unavailable. Omit if empty.
