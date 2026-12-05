# Match state

Orchestrator holds this object (storage: flow-match write-set). Nodes write only their keys.
Pipe its JSON files to the scripts; never retype their JSON.

```json
{
  "candidate": null,
  "jobs": [],
  "blocked": [],
  "matches": [],
  "guidance": [],
  "evidence_sources": [],
  "resume_evidence": [],
  "gaps": []
}
```

`blocked[]`: `{ "company", "title", "url", "reason" }`.
`guidance[]`: valid ResumeGuidance rows from `./references/contracts/contract-resume-guidance.md`.
`evidence_sources[]` and `resume_evidence[]`: separate state inventories/validated rows defined by `./references/contracts/contract-resume-evidence.md`; they do not change CandidateProfile.
`gaps[]`: `{ "url" | "path", "reason" }`.

## CandidateProfile

`state.candidate`. Derive once from disk. Workers never re-read Profile root.

| Field                            | Source                                                                                                                                                                                                                                                                    |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `roles`                          | `job_search.yaml` `positions[]`                                                                                                                                                                                                                                           |
| `skills`                         | `job-profile/references/schemas/schema-profile-card.md` `top_skills`                                                                                                                                                                                                      |
| `domains`                        | same file, `industries`                                                                                                                                                                                                                                                   |
| `languages`                      | same file, `languages` as `{name: level}`                                                                                                                                                                                                                                 |
| `experience`                     | `experiences.yml` `date` · `position` · `company` per role; no `summary`                                                                                                                                                                                                  |
| `years_experience`               | Run `./scripts/years.py` (launcher as **score** in `./references/flows/flow-match.md`) with `{"dates": [...]}` from `experience[].date`; take its `years` (`null` stays `null`, not 0). This script is the one years rule: every skill that states a years figure runs it |
| `preferences.remote`             | `job_search.yaml` `work_model.remote` or `work_model.hybrid` true → `Yes`, else `No`; no `work_model` flag true → `""`                                                                                                                                                    |
| `preferences.in_person`          | `work_model.onsite` or `work_model.hybrid` true → `Yes`, else `No`; no `work_model` flag true → `""`                                                                                                                                                                      |
| `preferences.relocation`         | `job_search.yaml` `availability.open_to_relocation`                                                                                                                                                                                                                       |
| `constraints.work_model`         | `job_search.yaml` `work_model`                                                                                                                                                                                                                                            |
| `constraints.location`           | `job_search.yaml` `location` (`search_in`, `exclude_hire_from`)                                                                                                                                                                                                           |
| `constraints.residence`          | Run `job-profile/scripts/geography.py` with `data/basics.yaml` `country` per `job-profile/references/contracts/contract-geography.md`; copy only `country` and `regions`. Missing or unresolved residence stops matching.                                                 |
| `constraints.exclude_companies`  | `job_search.yaml` `exclude_companies`                                                                                                                                                                                                                                     |
| `constraints.work_authorization` | `{ "citizenships": basics.yaml citizenships, "permits": basics.yaml permits }`, each verbatim; never merged, since screening treats them differently                                                                                                                      |

```json
{
  "roles": [],
  "skills": [],
  "domains": [],
  "languages": {},
  "experience": [{ "date": "", "position": "", "company": "" }],
  "years_experience": null,
  "preferences": { "remote": "", "in_person": "", "relocation": "" },
  "constraints": {
    "work_model": {},
    "location": { "search_in": [], "exclude_hire_from": [] },
    "residence": { "country": null, "regions": [] },
    "exclude_companies": [],
    "work_authorization": { "citizenships": [], "permits": [] }
  }
}
```

Empty stays `""` / `[]` / `null`. Never fill to look complete. No `seniority` key — matchers read `experience[].position`.

## JobProfile

Extractor output. Unknown → `null` or `[]`. Copy printed tokens only.

```json
{
  "url": "",
  "company": "",
  "title": "",
  "scout_score": null,
  "seniority": null,
  "work_model": null,
  "location": null,
  "years_experience": null,
  "work_auth": null,
  "hiring_route": null,
  "eligibility": null,
  "eligibility_evidence": null,
  "required_skills": [],
  "preferred_skills": [],
  "languages_required": [],
  "languages_preferred": [],
  "domain": null,
  "quotes": {}
}
```

Store excerpts arrive with `first_seen`, `posting` (the dossier's `## Posting` text), `incomplete`, and a `job` holding `url` / `company` / `title`, `eligibility` / `eligibility_evidence`, and `scout_score: null`, copied by `job-store/scripts/slice_store.py` (`—` → `null`). Every other key is extracted from `posting`. Human-language names printed as required → `languages_required` as `{name, level}` (`level` null when unprinted); "advantage" / nice-to-have → `languages_preferred` the same way. Programming languages stay in `required_skills`. Other `preferred_skills` / `domain` only when printed. `quotes` maps each `required_skills` / `preferred_skills` term to its posting sentence per `./references/workers/worker-extract.md`. `first_seen` stays on the excerpt for **order**; it is not a JobProfile key.

## MatchResult

Matcher output. `level` and `reasons` stay `null` until `scripts/score.py` fills
them per `./references/contracts/contract-match.md` **Fit levels**; `risks` items
are `{text, quote}`; the matcher emits `[]` and only a review `match` correction
adds them.

```json
{
  "url": "",
  "level": null,
  "reasons": null,
  "risks": [],
  "score_breakdown": {
    "primary_stack": null,
    "experience": null,
    "seniority": null,
    "role_type": null,
    "location": null,
    "domain": null,
    "language": null,
    "preferences": null
  }
}
```
