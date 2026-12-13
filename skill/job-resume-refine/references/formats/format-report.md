# Refine report

Write `{dir}/match-report.md` and print it. `job-apply` reads `verdict:` and
the delivery fields. Keep the following header fields flush left, one per line.

    # Refine · {company} · {title} · {YYYY-MM-DD}

    verdict: **PASS**

    source: {dossier filename} | live URL, no dossier | pasted ad text
    target_sha256: {target_sha256}
    guidance: consumed | inline | fallback · {reason}
    baseline: {compiled source page count}p · source sha256 {hash} · compiled pdf sha256 {hash}
    preservation: roles {recovered}/{expected} · selected bullets {recovered}/{expected} · identity (name and contacts, not the Headline) {PASS|FAIL} · education {PASS|FAIL} · employers {PASS|FAIL} · locations {PASS|FAIL}
    bullets: {expected} total · {n} byte-for-byte · {m} approved variants · {a} approved additions · {o} omitted · roles: {expected} preserved in order
    summary: recomposed | base block kept | base has none
    cv: v3 · headline {printed posting spelling | base} · variants {n} · order {base | reordered}
    skills: {count} visible tokens · {in} in · {out} out · ad terms {hit}/{total}
    page: {final pages}/{compiled baseline pages} · base PDF stale: {yes|no}
    parse: default {blocks recovered}/{blocks total} blocks, {terms matched}/{terms total} terms · layout {blocks recovered}/{blocks total} blocks, {terms matched}/{terms total} terms
    extraction: {PASS|FAIL|ERROR} · sha256 {final PDF hash} · report extraction-report.json
    eligibility: {supported|conflicting|unknown|not stated} · informational only · {reason}
    diagnostics: {path or —} · warnings: {count or none}
    miss: {required or preferred exact term, …} | _(none)_

`terms total = 0` is printed as `n/a`, never as an ATS score. Keep the
existing `verdict:` and `miss:` fields even when a stop or evaluator error
prevents a complete report. A base factual or `never_say` issue is a `FAIL`
and names the preserved source text.

## Changes

List the source ID and reason for every change. Account for all original IDs,
approved additions and omissions, including fit decisions. Never move a role.
Record the top tasks in priority order, their supporting employer or project
and what the first two bullets and Summary actually demonstrate. Name gaps
and proposed alternatives requiring approval separately from edits.

| change                 | what                                   | why                                                                                                                         |
| ---------------------- | -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Headline               | `{before}` → `{after}`                 | posting title matches `positions` slug `{entry}`                                                                            |
| Approved addition      | role · ID                              | task and profile citation                                                                                                   |
| Omitted bullet         | role · ID                              | budget and coverage impact                                                                                                  |
| Bullet variant         | `{company}` · `{replaces}`             | priority evidence gained                                                                                                    |
| Bullet variant skipped | `{company}` · `{replaces}`             | matched {0\|n} bullets / role unmapped / `never_say` / process count / unverified number / no gain / outranked / fit revert |
| Bullet order           | `{company}` · `{moved bullet opening}` | prints required term `{term}`                                                                                               |
| Skills                 | `{term}` in/out/exact spelling         | supported requirement / ad-silent fit removal / supported alias                                                             |
| Summary                | changed sentence                       | supported requirement, career duration, or recent Fact proof                                                                |
| Technologies           | `{company}` · `{term}`                 | role-specific `skills-by-company` or matching Fact evidence                                                                 |
| title/date display     | `{company}` · `{before}` → `{after}`   | truthful source-grounded expansion preserving seniority, progression, endpoints, and precision                              |
| extraction repair      | `{surface}` · `{diagnostic code}`      | demonstrated final-PDF extraction failure; source and visual checks rerun                                                   |
| baseline issue         | `{source block}`                       | preserved base conflict; cannot be edited under this contract                                                               |

Empty Changes → `_(none)_`.

## Requirement evidence

One row per atomic requirement with original parent wording, ID, priority,
support, exact Fact citations and CV block locations, visibility, validator
action and resolving question. Separate wording (`exact`, `alias-only`,
`missing`) from evidence. List duration scope, verified count or unknown,
minimum and verdict. Include every unsupported part, alias and omitted
priority proof in the explanation. Keep `miss:` meaningful even if a Skills
token matches. Record the final reading and any coverage lost during fit.

## Extraction diagnostics

The adjacent `extraction-report.json` is the evaluator output from
`contract-extraction.md`. This report summarizes its default and layout counts
and keeps the diagnostics path, warnings, page, and excerpt information when
available. Source byte comparison and visual review are separate checks and
must be named here:

    source comparison: PASS | FAIL · {immutable block or reason}
    visual review: PASS | FAIL · {page or reason}
