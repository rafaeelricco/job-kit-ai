# Match

Main orchestrates and never scores a job itself. Reader law: `job-store/references/flows/flow-read.md`.

## Needs

- For a store source, a readable `scout/jobs/`; absent or unreadable → name the path and end. A pasted posting needs no store.

## Steps

### bind

Load `./references/schemas/schema-state.md` and `./references/contracts/contract-match.md` (the policy; never spawn a criteria agent). Init state: `candidate` null, every list empty.

### profile

Derive `state.candidate` per schema-state CandidateProfile; an unreadable required file → stop and name it. Load `job-profile/references/contracts/contract-geography.md`; missing or unresolved `data/basics.yaml` `country` → stop; run `/job-profile continue fill basics.country`.

### candidates

Run `./scripts/args.py` with `{"tokens", "dossiers", "has_posting"}`: the argument tokens, the `scout/jobs/` filenames, and whether the message already holds a posting body (role text or structured facts, not a lone company/title token). On `error`, print it and stop. `typesafe` with `TYPESAFE_API_KEY` unset or empty → stop and name it.

- `select: "posting"` → the one candidate is that body. Never fetch.
- Otherwise run `job-store/scripts/slice_store.py` once with `{"root", "select", "exclude"}`. A named dossier uses its stored `## Posting`, never a fetch; status and dead-log filters do not apply to it. `all` keeps every parseable dossier except `dropped` and dead-by-log; `new` keeps `status: new`, not dead-by-log; both minus `exclude`.

Keep `filter` and `excerpts` in the run-local workspace, paired by dossier filename. Copy `gaps` to `state.gaps`. Unparseable named dossier → stop and name it. Zero dossiers → `No dossiers to match.` and end.

### eligibility

For store sources, run the stored-`eligibility` filter on the `filter` rows and CandidateProfile first; record a hit in `state.blocked` and drop that excerpt. Then run the remaining MatchingPolicy eligibility filters (place, work model, authorization, hiring route) on each JobProfile after extraction from its `posting`, before the required language filter — the same order as a pasted posting. Record the first hit in `state.blocked`.

### score

The Python 3 launcher and the shared extraction, language filter, matching, scoring, and review steps: `./references/flows/flow-score.md`. Keep the resulting JobProfiles and MatchResults in `state.jobs` and `state.matches`. `typesafe` switches matching to TypeSafe.

Review every `perfect_fit` and `strong` row and any row carrying a `match_uncertain` list. Report a Perfect fit or Strong row only once its review completed (`APPROVED`, or a correction rescored); a failed review sends the row to Gaps, never to a lower level. Send language blocks to `state.blocked`.

For an initial TypeSafe invocation failure, print its `match_error` (or stderr when stdout is not JSON) and end. If every row returned `match_error`, print the first error and end. Otherwise send failed rows to `state.gaps` and continue.

### order

Order valid matches by contract **Fit levels** report order, reading `first_seen` from each store excerpt.

### select

Apply `top` after validation and ordering; without it keep every valid match. Only retained Perfect fit, Strong, and Medium rows proceed to advise; the rest are reported without guidance.

### advise

Run `./scripts/scaffold_guidance.py` with `{"candidate", "jobs"}` for the selected JobProfiles. Build the trusted source inventory from canonical `experiences.yml` `summary[]`, optional `projects.yml` `description[]`, and profile skills, with every achievement's exact text and location. Keep this inventory out of CandidateProfile, scoring, review, and TypeSafe.

Load `./references/contracts/contract-resume-guidance.md`, `./references/contracts/contract-resume-evidence.md`, and `./references/workers/worker-resume-match.md` with the two worker references it uses. Build one trusted evidence case per selected job: requirement IDs R1.. in required-then-preferred order without deduplicating, the job URL or `posting:<ordinal>` as target, `cv_assessed` false. The scaffold keeps the JobProfile's URL, including the empty string for a posting without one.

Dispatch one worker per batch using flow-score's batching rules. The slice holds CandidateProfile and paired JobProfiles, scaffolds, and evidence cases; never MatchResults or posting excerpts. If scaffolding fails, record a guidance gap and still send the evidence cases.

Validate each returned array on its own: `./scripts/validate_guidance.py` with `{"candidate", "jobs", "guidance"}` and `./scripts/resume_evidence.py` with `{"cases", "assessments"}`. A missing or malformed array marks that half unavailable; validate the other. Valid rows go to `state.guidance` or `state.resume_evidence`; invalid or missing rows go to gaps with URL or path and reason. Keep the scored match and any valid peer output.

### report

Use the prompt scaffold when supplied. Otherwise group rows in order under `### Perfect fit`, `### Strong`, `### Medium`, `### Low`, and `### Insufficient info`, omitting empty groups. Per row print title, company, URL, then `Held:`, `Missing:`, `Factors:`, and `Risks:` lines from `reasons`, each item with its posting quote verbatim (an unverified quote prints `not quoted`; a factor prints its name and `printed` text, e.g. `seniority — one step from "Staff"`).

For rows advise covered, add held requirements, requirements not evidenced by the thin match profile, unresolved requirements, and exact priority roles. Add achievement citations and primary next actions per the `contract-resume-evidence.md` citation rule, and check every citation in the final report before sending it.

Thin-profile held/not_evidenced/unknown stays separately labeled, never overridden by narrative evidence. CV visibility stays unassessed. End.

## Rules

- Write-set: none. Direct calls return chat only; worker and state JSON stay in-session or in one run-scoped temp directory outside Profile root, removed after **report**.
- Never print a number for a match: no score, percentage, or hypothetical level change.
- Missing or invalid richer evidence keeps the rest of the report and states `Achievement evidence unavailable`; invalid guidance prints `Resume guidance unavailable`.
- Raw worker and state JSON stay hidden.
