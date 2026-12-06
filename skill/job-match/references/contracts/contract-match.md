# MatchingPolicy

Workers do not invent criteria.

## Hard filters (pass / fail)

First match wins → blocked.

**Eligibility filters.** Block on any of these conditions: dossier frontmatter `eligibility` reads `incompatible`; onsite or hybrid-without-remote place that matches no `location.search_in` entry (never under `worldwide` or an empty `search_in`); printed work_model that does not intersect kit-true flags (unknown → not a drop; no kit-true flag → not a drop), or named onsite place with no shared work_model flag (no kit-true flag → not a drop); remote permitted candidate locations incompatible with residence, or a known unmet explicit authorization requirement per `job-profile/references/contracts/contract-geography.md`; hire-from only in `location.exclude_hire_from`; company slug in `exclude_companies`. Never infer authorization from a company or country name. Hire-from is printed location, `work_auth`, `hiring_route`, `eligibility_evidence`, or a title country tag — never the company's country. Against `state.candidate.constraints` + JobProfile, whose `work_model` worker-extract reads from the dossier's `## Posting`.

Evaluate pasted-posting and dossier-posting geography against `constraints.residence` through the contract-geography helper; keep missing or unresolved geography and authorization unknown. Existing dossier `eligibility` is read as stored; this read-only flow does not rewrite dossiers or reinterpret stored incompatibility from a new residence fact.

**Required language filter.** Block when `state.candidate.languages` cannot
meet an explicit must-have language. A blank requirement passes. Compare levels
only when the posting and profile use the same scheme. Incomparable levels are unknown.

## Evidence cells

Each cell is an integer evidence code, or `—` (JSON `null`) for a factor with no
evidence; never `0` for unknown. Nothing sums or averages the cells: `scripts/score.py`
reads them only through the **Fit levels** rules.

| Criterion                            | Codes                                                                                                                                                                                                                                                |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Primary stack, Experience, Role type | Derived by `scripts/score.py` `derive` from CandidateProfile and JobProfile; workers leave them `null`                                                                                                                                               |
| Seniority                            | Same printed token as JobProfile `seniority` in `experience[].position` → 15; one step on intern–junior–mid–senior–staff–principal → 8; posting token not on that ladder, or no candidate position prints a ladder token → —; else 0. Job `null` → — |
| Location / remote                    | Shared `work_model` and (remote or named-location match) → 10; shared `work_model` only → 5; else 0. Both unknown → —                                                                                                                                |
| Domain                               | Printed domain cue holds in `candidate.domains` → 5; cue present, no hold → 0; no cue → —                                                                                                                                                            |
| Language                             | Soft extra met → 5; printed extra unmet → 0; none → —                                                                                                                                                                                                |
| Preferences                          | `candidate.preferences` agree with JobProfile `work_model` / `location` → 5; conflict → 0; all blank → —                                                                                                                                             |

**Verified quote.** A JobProfile `quotes[term]` that contains the term
(case-insensitive) and appears verbatim, whitespace-folded only, in the JobProfile
`title` or the posting text `scripts/score.py` receives for that URL. No posting text → nothing is
verified.

**Risks.** A concern the posting states that no cell captures, as `{text, quote}`
with `quote` a verbatim posting sentence. Only review adds risks, through a `match`
correction (`./references/workers/worker-validate.md`); the matcher emits none.
`scripts/score.py` keeps a risk only when its quote is verified against the posting
and moves the rest to `evidence_dropped`.

**Misses.** Required skills not held per **Skill hold**, plus one when the
Experience cell is 10 (short).

## Fit levels

A blocked posting gets no level. Rules are checked top-down; the first match wins.
A level is whatever `scripts/score.py` computes from the (possibly review-corrected)
inputs; review corrects inputs and never sets a level, and nothing edits one by hand.

| Level             | Meaning                                                                                        |
| ----------------- | ---------------------------------------------------------------------------------------------- |
| Insufficient info | The posting does not state enough to judge                                                     |
| Low               | Several must-haves missing, or a core mismatch (stack, seniority)                              |
| Medium            | One must-have missing or weakly supported, a title outside the target roles, or a notable risk |
| Perfect fit       | Every must-have held with evidence, no risk                                                    |
| Strong            | Must-haves held; minor nice-to-have gaps at most                                               |

Rules: `scripts/score.py` `classify`, pinned by `scripts/test_score.py`.

Report order, best first: Perfect fit, Strong, Medium, Low, Insufficient info.
Within a level, newest `first_seen` first (a pasted posting counts as newest), then
dossier filename.

**Reasons.** `scripts/score.py` `reasons` writes, beside `level`: `held`
`[{term, quote, profile}]`, `missing` `[{term, quote}]` (`quote` null when
unverified), `factors` `[{factor, code, printed}]`, and the kept `risks`
`[{text, quote}]`. Every level below Strong traces to a `missing`, `factors`, or
`risks` entry, or an unquoted `held` term. No number is computed for a match.

## Skill hold

Direct only: `React.js` covers `React`; Vue does not. Never adjacent transfer here.
