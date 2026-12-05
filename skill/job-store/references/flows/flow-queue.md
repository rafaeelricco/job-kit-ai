# Job store — apply-eligible

The one queue predicate. job-prep, job-apply, the prep digest, and the
dashboard implement this file; none adds a clause of its own. Reader law is
`./flow-read.md`; identity is `../schemas/schema-dossier.md` "URL normalize".

A dossier is apply-eligible when every clause holds, first failure named:

| #   | Clause                                                                                                                                                                                                                                                                                                                                                                | Printed line on failure                                          |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| 1   | Frontmatter `status:` is `new`                                                                                                                                                                                                                                                                                                                                        | `Already {status} per scout/jobs/{filename}`                     |
| 2   | Not dead-by-log (`./flow-read.md` "A dead job never says dead in frontmatter")                                                                                                                                                                                                                                                                                        | `Posting dead per scout/jobs/{filename}`                         |
| 3   | No top-level `submit unconfirmed` line from `job-apply` with no later `applied via` line (pending)                                                                                                                                                                                                                                                                    | `Unconfirmed submit per scout/jobs/{filename}`                   |
| 4   | No other readable dossier whose stored `url` normalizes equal (same-URL twin)                                                                                                                                                                                                                                                                                         | `Duplicate url: scout/jobs/{filename} and scout/jobs/{other}`    |
| 5   | No other readable dossier with a different normalized `url` and the same `company` and `title` slug (schema-dossier "Filename" slug rule on the frontmatter values) whose `status:` is `applied`, `interview`, or `offer`, or pending per clause 3, or `new` and not dead-by-log                                                                                      | `Possible duplicate of scout/jobs/{other}`                       |
| 6   | Frontmatter `eligibility` is not `incompatible` (`unknown` passes)                                                                                                                                                                                                                                                                                                    | `Incompatible per scout/jobs/{filename}: {eligibility_evidence}` |
| 7   | Run `job-store/scripts/pay.py` (launcher as `job-store/references/schemas/schema-dossier.md` "URL normalize") with the current `job_search.yaml` `salary_expectations.min` and this row's raw `salary` (frontmatter). Fail only when the result's `below_min` is true. Use that result's `pay_usd_year` in the message. Ignore any legacy dossier `pay_usd_year` row. | `Pay below min per scout/jobs/{filename}: {pay_usd_year}`        |

Before checking any row, a valued `salary_expectations.salary_range_usd`, a
`min` / `target` with `amount` or `period`, or a `pay.py` exit 1 stops the
queue: name the key or the `pay_error`, and migrate via `/job-profile`. No row
passes clause 7 on a stop.

Clause 5 is the only company+title comparison in the kit; identity stays the
normalized `url`. A caller may state a retry exception for clause 3 or a
proceed exception for clause 5 that covers only a `new` sibling; a sibling that
is `applied`, `interview`, `offer`, or pending per clause 3 fails clause 5 under
every invocation; clauses 1, 2, 4, 6, and 7 have none. `unknown`
eligibility is printed, never a drop: the consumer names it in its package.
