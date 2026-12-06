# Refine report

Write `{dir}/match-report.md` and print it. `job-apply` reads `verdict:` and
the `miss:` line; the remaining fields are for the operator.

    # Refine · {company} · {title} · {YYYY-MM-DD}

    verdict: **PASS**

    source: {dossier filename} | live URL, no dossier | pasted ad text
    guidance: job-match/v1 · consumed | fallback · {reason}
    baseline: {compiled source page count}p · source sha256 {hash} · compiled pdf sha256 {hash}
    preservation: roles {recovered}/{expected} · raw bullets {recovered}/{expected} · identity (name and contacts, not the Headline) {PASS|FAIL} · education {PASS|FAIL} · employers {PASS|FAIL} · locations {PASS|FAIL}
    bullets: {expected} total · {n} byte-for-byte · {m} approved variants · roles: {expected} preserved in order
    summary: recomposed sentences 1+3 | recomposed sentence 1 | base block kept | base has none
    cv: v2 · headline {printed posting spelling | base} · variants {n} · order {base | reordered}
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

List only permitted surfaces and verification repairs. A variant swap or an
in-role move is reported under its own row; a dropped, reworded, or added
bullet, or a moved role, is forbidden and never appears.

| change                 | what                                   | why                                                                                                                         |
| ---------------------- | -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Headline               | `{before}` → `{after}`                 | posting title matches `positions` slug `{entry}`                                                                            |
| Bullet variant         | `{company}` · `{replaces}`             | variant prints `{required terms}`                                                                                           |
| Bullet variant skipped | `{company}` · `{replaces}`             | matched {0\|n} bullets / role unmapped / `never_say` / process count / unverified number / no gain / outranked / fit revert |
| Bullet order           | `{company}` · `{moved bullet opening}` | prints required term `{term}`                                                                                               |
| Skills                 | `{term}` in/out/exact spelling         | supported requirement / ad-silent fit removal / supported alias                                                             |
| Summary                | sentence `1` or `3`                    | supported requirement, career duration, or recent Fact proof                                                                |
| Technologies           | `{company}` · `{term}`                 | role-specific `skills-by-company` or matching Fact evidence                                                                 |
| title/date display     | `{company}` · `{before}` → `{after}`   | truthful source-grounded expansion preserving seniority, progression, endpoints, and precision                              |
| extraction repair      | `{surface}` · `{diagnostic code}`      | demonstrated final-PDF extraction failure; source and visual checks rerun                                                   |
| baseline issue         | `{source block}`                       | preserved base conflict; cannot be edited under this contract                                                               |

Empty Changes → `_(none)_`.

## Requirement evidence

One row per printed required or preferred posting requirement. Include every
missing supported term and every unsupported or ambiguous requirement as a
diagnostic. `coverage` has one value: `exact`, `alias-only`, or `missing`.
Visible wording/location may point to Headline, Summary, Skills,
Technologies, or an existing role bullet or approved variant; preserved
bullet evidence counts. A missing
Fact or ambiguous employer association is stated rather than guessed.

| requirement         | priority             | Fact evidence        | role evidence    | visible wording/location                                        | coverage                     | reason                                          |
| ------------------- | -------------------- | -------------------- | ---------------- | --------------------------------------------------------------- | ---------------------------- | ----------------------------------------------- |
| `{posting wording}` | required / preferred | `{source path or —}` | `{company or —}` | `{wording · Summary / Skills / Technologies / existing bullet}` | exact / alias-only / missing | `{covered, unsupported, ambiguous, or missing}` |

## Extraction diagnostics

The adjacent `extraction-report.json` is the evaluator output from
`contract-extraction.md`. This report summarizes its default and layout counts
and keeps the diagnostics path, warnings, page, and excerpt information when
available. Source byte comparison and visual review are separate checks and
must be named here:

    source comparison: PASS | FAIL · {immutable block or reason}
    visual review: PASS | FAIL · {page or reason}
