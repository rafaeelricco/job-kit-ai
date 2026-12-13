# Job search — extract

For every candidate, retain the complete JD in run-local context: Match reads
it, and persist writes it as the dossier's `## Posting`
(`job-store/references/schemas/schema-dossier.md` "Posting body"). When `api_facts`
is present, the collector already extracted the API's facts
(`./scripts/api_posting.py` `facts`): run no script per candidate and never look
for a raw job object. `posting` is the complete text of the file at
`posting_file`; read that file. Take its `jd_date`, `apply_url`, `work_model`, and `places`
as given. `places` is every location the API prints, in API order: join the
labels with `; ` for the `location` cell. `compensation` is the
printed pay for the `salary` cell. `places`, `workplace_type`, `is_remote`,
and `employment_type` are run-local, like `posting`; they never enter the
Verified schema. The gate takes `places` as given and reads the other three
beside the JD's stated work arrangement.

If `posting_file` is `null`, the API marks the body
truncated, or the body is visibly clipped, open only that candidate's
posting URL in the browser and expand/read the complete posting. This is a
posting-only fallback, not another search. For a candidate found through the
board-listing browser fallback with no `api_facts`, its posting page supplies
the full JD. The body never enters the Verified schema; it travels beside the
row as `posting` and is persisted only as `## Posting`. If the browser body is
absent or still truncated, use
`status=uncertain` and copy no partial facts.

Missing optional API date, pay, or geography fields remains `—` and does not
trigger browser fallback.

Batches of 5, one URL at a time, same host serialized. Listed URLs only. No browser page means no browser-derived field; complete board API evidence can supply its structured facts.

For rows outside the selected-profile board API branch, or branch rows without a
complete API JD, open the full posting before copying:
expand every collapsed or truncated block ("read more" / "show more" /
accordions) and scroll to the end.
This includes rows discovered through the board-listing browser fallback.
Keep the complete source body for every row, branch or not.
A JD still truncated after expansion → `status=uncertain`, never partial facts.

A posting that redirects to another posting → replace the row's URL with the
landed canonical URL (`location.href`, else `link[rel=canonical]`), re-normalize
per `job-store/references/schemas/schema-dossier.md`, and fold it into an
existing row for that URL before persisting. A redirect that lands on a board
index or listing rather than one posting is `dead` below and is never
canonicalized: the row keeps its pre-redirect URL, so a closure log can land on
the dossier that URL owns. A posting folded to another URL on an earlier run
owns no dossier under its pre-fold URL; that closure waits for the refresh read
of the folded URL.

`apply_url` is the normalized href of the posting's apply control (`—` when
none). When its host is an ATS family per
`job-store/references/schemas/schema-dossier.md` "ATS family", its path names
one posting — Ashby and Lever `/{board}/{id}`, Greenhouse `/{board}/jobs/{id}` —
and the row's URL host is not, replace the row's URL with the normalized
`apply_url` and fold as above; persist follows the schema's re-run row for a
folded URL so the dossier the aggregator URL owns keeps its filename and log.
A family host with any other path (a board root or listing) stays in
`apply_url` only; the row's URL is unchanged.

`### Verified`: search columns plus `status`, `status_reason`, and the `job-store/scripts/validate_extract.py` keys (`seniority`, `work_model`, `location`, `years_experience`, `work_auth`, `hiring_route`, `eligibility_evidence`, `salary`, `equity`, `required_skills`, `jd_date`, `apply_url`). These are run-local inputs to gate, rank, and match; persist writes only the schema-dossier frontmatter and `## Posting`. `eligibility_evidence` is the one printed sentence that says where the hire may live or be employed from (`Remote, anywhere in Canada`, `must reside in South America`); `—` when none is printed. Never compose it from two places.

Before gate, run `job-store/scripts/validate_extract.py` from the job-store skill root with `{"rows": [<one object per Verified row, url plus every Verified key above>]}` on stdin. It prints `{"rows": [{"url", "errors": [...]}]}` in the same order, or `{"validate_error": …}` with exit 1. A row with a non-empty `errors` list → Gaps `extract invalid: {first error}`, drop; the remaining rows continue. A `validate_error` or unreadable script → name it and end; write nothing this run.

`status` ∈ `live` | `dead` | `uncertain`. Copy printed names. `required_skills` from the requirements section; never a closed bag; never intersect the profile.

`dead` is decided at the first page read, on the same signals `job-apply` closes
on: an HTTP 404, a page that prints not found, expired, filled, withdrawn, or
no longer accepting applications under any HTTP status (a 200 with a short
not-found body counts), a redirect to or a landing on a board index or listing
rather than one posting, or an ATS API that returns no payload for the id.
Record `status_reason` as the printed line cut at 80 characters, else
`http 404` / `redirect to board index` / `empty api payload`, and read nothing
further on that page — no expansion, no field copy; keep search columns (at
minimum `url`) with `status` and `status_reason`; every other Verified cell
is `—`. A dead row still passes through validate and gate as a row; it never
persists except as a closure log on an existing dossier.
