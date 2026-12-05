# Job scout — persist set

Input: `status=live` rows that passed `./references/flows/flow-gate.md`, with Rank `score`.

Every input row proceeds to Match below, including low or unknown Rank `score`.
Rank `score` is diagnostic only; it never filters a row.

Keep: match level `perfect_fit`, `strong`, or `medium`
(`job-match/references/contracts/contract-match.md` "Fit levels")
after the existing validation and re-scoring below.
Drop to Gaps, no dossier, only for the Match failures defined below.

Resolve the installed `job-match` skill root and derive CandidateProfile once
per `job-match/references/schemas/schema-state.md`. Use
`job-match/references/flows/flow-score.md` for extraction, the required language
filter, matching, scoring, and review. The scout gate already applied the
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

A final level `low` goes to Gaps as `match below bar` and is dropped. A final
level `insufficient_info` goes to Gaps as `match insufficient info` and is
dropped. Review corrects inputs only; the level is what the scorer computes.

Carry the scorer's `level` on each kept row for the chat list only; it is run-local and never written to a dossier (`job-store/references/schemas/schema-dossier.md` "Gate keys"). Scout `score` stays the 0–10 skill share, run-local only. Do not print the job-match report.

Output: persist-set rows (url + score + `level` + `posting` + extract fields unchanged). Unreadable
job-match reference or scorer, or no Python 3 launcher → name it and end; write
nothing this run.
