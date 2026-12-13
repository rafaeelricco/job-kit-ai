# Job search — persist set

Input: `status=live` rows that passed `./references/flows/flow-gate.md`.
Every input row proceeds to Match below.

Keep: match level `perfect_fit`, `strong`, or `medium`
(`job-match/references/contracts/contract-match.md` "Fit levels")
after the existing validation and re-scoring below.
Only kept rows enter the ranked list.

Resolve the installed `job-match` skill root and derive CandidateProfile once
per `job-match/references/schemas/schema-state.md`. Use
`job-match/references/flows/flow-score.md` for extraction, the required language
filter, matching, scoring, and review. The search gate already applied the
eligibility filters.

Use the row's complete run-local `posting` body from the extract step, with
its Verified facts beside it. For a row marked `board_api_branch: true`, that
is its complete run-local JD, including the same-posting browser fallback body
when used. That body is what persist writes as
`## Posting`; never trim it for matching. Prepare the
structured facts for matching without compensation fields. Workers receive only supplied
text and facts. They never fetch, open a browser, or open Profile root.

Send a language block to Gaps as `match blocked`. Send a TypeSafe failure to
Gaps as `match unavailable` and drop the affected rows. Review per the
`job-match/references/flows/flow-match.md` review predicate: every
`perfect_fit` and `strong` row, plus every row that carries a
`match_uncertain` list.

A final level `low` goes to Gaps as `match below bar`. A final level
`insufficient_info` goes to Gaps as `match insufficient info`. Both stay
outside the persist set. Review corrects inputs only. The scorer sets the level.

Carry the scorer's final `level` on every scored row through persistence,
including both levels sent to Gaps. The level is run-local and never written to a dossier.
Keep the URL, posting and extract fields unchanged. Do not print the job-match report.

If a job-match reference or scorer is unreadable or no Python 3 launcher is available,
name the missing dependency and end without writing anything.
