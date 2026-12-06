# Job scout — preflight

Print `Profile root:`, `Deck:` (`data/search_packs.yaml`), `Runtime: workers` if spawn works, else `inline`.

`job_search.yaml` keys: `work_model`, `job_types`, `date_posted`, `positions`, `seniority`, `location` (`search_in`, `exclude_hire_from`), `exclude_companies`, and the job-apply fact keys `employment_routes`, `salary_expectations`, `salary_history`, `availability`, `consents`. Ignore the contents of the salary fields. Any other valued key, top-level or under `location` → stop; migrate via `/job-profile`.
A `positions` entry that is not a role slug (`job-store/scripts/roles.py` `is_slug`: lowercase words joined by `-`, no level word), or a `seniority` value outside `intern | junior | mid | senior | staff | principal` → stop; migrate via `/job-profile`. Absent `seniority` reads as `[]` (any level).
`data/candidate.yaml` present → stop; migrate via `/job-profile`.
Presence of `location.also_eligible_from` or `direct_regions`, including empty values, → stop; migrate via `/job-profile`.
Load `job-profile/references/contracts/contract-geography.md`; resolve `data/basics.yaml` `country` through its helper before matching. Missing or unresolved country → stop; run `/job-profile continue fill basics.country`.
`location.search_in` is `worldwide` or a nonempty list of places; empty → stop. Below, `worldwide` and "a `search_in` list" name these two cases.

Bind the tokens after `/job-scout`: run `./scripts/run_args.py` with `{"tokens", "deck": <data/search_packs.yaml packs, file order>}`. A `stop` → print its reason and stop (a missing pack or disabled id is fixed via `/job-profile`). `typesafe: true` switches the match gate to TypeSafe. An ad-hoc pack (a URL or bare-domain token) runs under every deck law (ATS-root, filters, defect log).

- `list` → print `N. {id}` per pack, last line `{N+1}. Search in all`, and wait.
- `packs` → print `Packs: {id}, …` in run order.
- `refresh` → binds no pack and skips search. The refresh set is every dossier in `scout/jobs/` whose frontmatter `status:` is `new` and whose latest posting-state line is not a closure (`job-store/references/flows/flow-read.md`), oldest `last_seen` first. Print `Refresh: {n}` and enter extract with every one of those rows, each carrying its stored frontmatter (`source` included) as its search columns. Fold each row's stored `source` through `job-store/scripts/normalize_source.py` before it becomes a search column. Host-shaped stored tokens (contain `.`) go in `ids` as well as `sources`, so a legal ad-hoc host outranks `ALIASES`; otherwise `ids` is `[]` and a drifted non-host spelling still folds. A refresh must not revive a retired non-host spelling.

Print `### Profile card` (role · skills · industries · languages) and `### Constraints` (the search keys above, through `exclude_companies`, plus citizenships, residence country, accepted employment_routes, relocation) — values per `job-profile` flow-show Blocks; scout adds no fields and prints no Packs/CV blocks. Pass both into every search, with the normalized residence country and derived regions from the geography helper. Keep citizenships and `basics.yaml` `permits` available to evaluate explicit posting authorization requirements.

Auth: existing session. Never create an account. Password/OTP/2FA are operator-only. Signed-out limited page → ask once only if the redirect stays on the target registrable domain or a known IdP (Google, Microsoft, Apple, LinkedIn, GitHub, Okta); any other host → stop before asking. Still blocked → `auth_gate` (search) or `status=uncertain` (extract).
