# Job scout — preflight

Print `Profile root:`, `Deck:` (`data/search_packs.yaml`), `Runtime: workers` if spawn works, else `inline`.

`job_search.yaml` keys: `work_model`, `job_types`, `date_posted`, `positions`, `seniority`, `location` (`search_in`, `exclude_hire_from`), `exclude_companies`, `prune_score_max` (job-prune's threshold; scout ignores it), and the job-apply fact keys `employment_routes`, `salary_expectations`, `salary_history`, `availability`, `consents`. Ignore the contents of the salary fields. Any other valued key, top-level or under `location` → stop; migrate via `/job-profile`.
A `positions` entry that is not a role slug (`job-store/scripts/roles.py` `is_slug`: lowercase words joined by `-`, no level word), or a `seniority` value outside `intern | junior | mid | senior | staff | principal` → stop; migrate via `/job-profile`. Absent `seniority` reads as `[]` (any level).
`data/candidate.yaml` present → stop; migrate via `/job-profile`.
Presence of `location.also_eligible_from` or `direct_regions`, including empty values, → stop; migrate via `/job-profile`.
Load `job-profile/references/contracts/contract-geography.md`; resolve `data/basics.yaml` `country` through its helper before matching. Missing or unresolved country → stop; run `/job-profile continue fill basics.country`.
`location.search_in` is `worldwide` or a nonempty list of places; empty → stop. Below, `worldwide` and "a `search_in` list" name these two cases.

Enabled packs empty and no URL token → stop; enable via `/job-profile`. `enabled: false` is unlisted.
Tokens after `/job-scout` bind the run set (enabled deck `id:`). A token that
is an http(s) URL or bare domain binds an ad-hoc pack instead: `source` = its
host, `id` = its host (`-2`, `-3` on collision), `entry` = the URL (`https://`
assumed when bare), formulations = `[role]` — under every deck law (ATS-root,
filters, defect log).
Empty → list as `N. {id}`; last line `{N+1}. Search in all`. Wait.
Any token → no wait. Run set: `all` → every enabled pack, else the named ids
(file order, unique by `id`), then each ad-hoc pack in token order (unique by
`entry` among ad-hoc packs). Two deck packs may share an `entry`.
`--typesafe` takes no value, is legal with any run set and with `refresh`, and switches the match gate to TypeSafe; repeated, or with `TYPESAFE_API_KEY` unset or empty → stop and name it.
Unknown `--` flag, leftover non-URL token, `all` plus a non-URL token, unknown id, or named disabled id → stop.
`refresh` is the one command, read before any pack `id`, and takes no other token except `--typesafe` (any other beside it → stop). It binds no pack and skips search: the refresh set is every dossier in `scout/jobs/` whose frontmatter `status:` is `new` and whose latest posting-state line is not a closure (`job-store/references/flows/flow-read.md`), oldest `last_seen` first. Print `Refresh: {n}` and enter extract with every one of those rows, each carrying its stored frontmatter (`source` included) as its search columns. Fold each row's stored `source` through `job-store/scripts/normalize_source.py` before it becomes a search column. Host-shaped stored tokens (contain `.`) go in `ids` as well as `sources`, so a legal ad-hoc host outranks `ALIASES`; otherwise `ids` is `[]` and a drifted non-host spelling still folds. A refresh must not revive a retired non-host spelling.
Skip-wait → print `Packs: {id}, …` in run order.

Print `### Profile card` (role · skills · industries · languages) and `### Constraints` (the search keys above, through `exclude_companies`, plus citizenships, residence country, accepted employment_routes, relocation) — values per `job-profile` flow-show Blocks; scout adds no fields and prints no Packs/CV blocks. Pass both into every search, with the normalized residence country and derived regions from the geography helper. Keep citizenships and `basics.yaml` `permits` available to evaluate explicit posting authorization requirements.

Auth: existing session. Never create an account. Password/OTP/2FA are operator-only. Signed-out limited page → ask once only if the redirect stays on the target registrable domain or a known IdP (Google, Microsoft, Apple, LinkedIn, GitHub, Okta); any other host → stop before asking. Still blocked → `auth_gate` (search) or `status=uncertain` (extract).
