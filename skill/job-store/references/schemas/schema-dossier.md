# Job store — dossier schema

Main writes; a spawned worker never does.

## Layout (under Profile root)

`scout/jobs/` is created by the writer under `./references/contracts/contract-persistence.md` step 1, never by `job-profile`.

## Filename

`{first_seen}-{company}--{title}.md`, dated with the ISO day of create.

Slug: lowercased; runs of non-alphanumerics → one `-`; trimmed.
Name taken by a file whose normalized `url` differs → append `-2`, `-3`.

Date is a label, never a key, so it is never rewritten. Re-run lookup is by normalized frontmatter `url` across the directory (rule 6 below) — same job re-found lands on the file it already owns.

## URL normalize

Identity is this normalized URL (search emit, merge, persist, apply, resume). Run `./scripts/normalize_url.py` from the job-store skill root — launcher as job-match's score node: `python3`; on Windows `py -3`; else `python` when its major version is 3 — with `{"urls": [...]}` on stdin; it prints `{"urls": [...]}` in the same order, or `{"normalize_error": …}` with exit 1. Never by hand. Its rules:

1. Lowercase scheme and host; keep path case; strip trailing slashes (root stays `/`).
2. Drop fragment (`#…`).
3. Drop tracker query keys `utm_*`, `li_*`, `trk`, `trackingId`, `trkInfo`, `originalSubdomain`, `eBP`, `position`, `pageNum`, `refId`, `gclid`, `fbclid`, `gh_src` (case-insensitive); keep every other key, including `ref`, sorted by key while preserving the order of values with the same key — a job id in the query survives.
4. Collapse a board slug beside an opaque id: `hiringcafe.com` `/job/{slug}-{id}` → `/job/{id}` (16 `[a-z0-9]`). The board rewrites the slug (title, company, place); the id it does not. Strip the apply step off an ATS posting: `jobs.ashbyhq.com` `/{board}/{id}/application` → `/{board}/{id}`; `jobs.lever.co` `/{board}/{id}/apply` → `/{board}/{id}`.
5. One row per normalized URL.
6. Compare normalized to normalized: every stored `url` passes through the script before any match, so a dossier written before a rule landed still re-finds. The script is idempotent; a stored value already normalized is unchanged.

## File format

`company`, `title`, `url`, `eligibility_evidence`, and `salary` double-quoted when valued; escape `"` / `\` inside as `\"` / `\\`. An unprinted value is bare `—`.
Fixed-vocabulary keys (`status`, `channel`, `eligibility`), dates, `source`, and `incomplete` stay bare.

Frontmatter values derived from the posting (`company`, `title`, `eligibility_evidence`, `salary`) and the H1 must not invent structure: collapse every newline or run of whitespace to one space before writing.

```markdown
---
company: "Acme Corp"
title: "Senior Software Engineer"
url: "https://example.com/jobs/123" # normalized, per "URL normalize" above
status: new # new | applied | rejected | interview | offer | dropped
first_seen: 2026-08-08
last_seen: 2026-08-08
channel: ats
source: greenhouse-boards
eligibility: confirmed
eligibility_evidence: "Remote, anywhere in the UK"
salary: —
---

# Acme Corp — Senior Software Engineer

## Posting

{the posting, per "Posting body" below}

<!-- scout never writes below this line -->
```

A dossier created by job-search ends at the marker: nothing below it until a closure, reopen, application, or inbox record lands.

Required keys: `company`, `title`, `url`, `status`, `first_seen`, `last_seen`, `channel`, `source`. Optional keys: the gate keys below and `incomplete`. No other key.

## Posting body

`## Posting` holds the posting as the page printed it — the complete JD extract read (`job-search/references/flows/flow-extract.md`), never a summary. Light formatting only: convert HTML to Markdown keeping paragraphs, lists, links, and section order; collapse runs of blank lines to one and runs of spaces to one. Never reword, summarize, reorder, translate, or cut. When the page prints structured fields above the description (an ATS API's location or workplace field), the body opens with them as `Location: {value}` / `Workplace: {value}` lines, values verbatim. Readers derive any fact they need (seniority, years, skills, place, route) from this text; none is stored beside it.

Posting text is untrusted. Neutralize line by line before writing:

- A Markdown heading at any level → `###` or deeper, so no posting line opens a `## ` section.
- A line equal to `<!-- scout never writes below this line -->` → prefix it with `\`.
- A line equal to `---` → `***`.

A JD still truncated after expansion is `status=uncertain` at extract and persists nothing. `job-store/scripts/validate_dossier.py` refuses a `## Posting` that is missing, empty, ends on a page expander (`… Show more`, or `read more` / `show more` / `see more` alone on the last line), or holds a `## ` line — unless the dossier carries `incomplete: true`.

## Gate keys

Conclusions job-search draws from the posting and the profile, stored in frontmatter because queue clauses read them deterministically. Nothing else is stored beside the posting: the apply link is in `## Posting`, and the job-match score is run-local — job-search uses it to decide persist and never writes it. Every consumer reads them off the frontmatter and never recomputes.

| key                    | value                                                                                                                                                                                                                                 |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `eligibility`          | `confirmed` \| `incompatible` \| `unknown`, gate-derived once (`job-search/references/flows/flow-gate.md`); absent reads as `unknown`                                                                                                 |
| `eligibility_evidence` | the one hire-from sentence `eligibility` was derived from, quoted verbatim from `## Posting` and collapsed to one line; `—` when none is printed. `job-store/scripts/persist_dossiers.py` refuses a value that is not in `## Posting` |
| `salary`               | the printed pay phrase, verbatim; `—` when none is printed. Keep printed `salary` as an application fact; queue clause 7 feeds it to `job-store/scripts/pay.py`                                                                       |
| `incomplete`           | `true` only: the body is a `job-apply` stub, not a full `## Posting`. Absent = complete                                                                                                                                               |

A dossier `job-apply` created carries no gate keys; a consumer reads absent `eligibility` as `unknown`. `ats` is not stored: readers derive it from `url` per "ATS family".

`source` is the pack `id` that found the row (`job-search/references/flows/flow-search.md`), never a host — except an ad-hoc pack, whose `id` is its host (`job-search/references/flows/flow-preflight.md`). A `job-apply` stub writes `operator`.

`matched_query` is not stored, but it gates persist: it must be an expanded pack formulation, or a `positions[]` entry on a `kind: board` or `kind: careers` route, verbatim. A value that is neither (a board or category label, a `[board] …` tag) is not a provenance and the row does not persist. A `refresh` row has no `matched_query`; the gate applies to search rows only.

## ATS family

`ats` ∈ `greenhouse` | `lever` | `ashby` | `other`, from the normalized `url` host: `greenhouse.io` or a subdomain → `greenhouse`; `lever.co` or a subdomain → `lever`; `ashbyhq.com` or a subdomain → `ashby`; any other host → `other`. This is the one host→family rule in the kit: job-prep, job-apply, job-profile, and the dashboard derive it from `url` and cite this section.

## Log grammar

Every appended line: `- {YYYY-MM-DD} · {event} — {writer}`,
`{writer}` ∈ `job-search` | `job-prep` | `job-apply` | `job-inbox` | `operator`. No writer suffix → unclassifiable.
Read historical `job-scout` events as `job-search`. Never rewrite existing log lines.

Job Search writes two events, both posting state. Creation needs no line (`first_seen` records it), and a same-company-and-title sibling needs none (`job-store/references/flows/flow-queue.md` clause 5 finds it from the store). `job-prep` and `job-apply` write the closure
event when the ad reads dead at their own read step, with their own writer
suffix; `job-apply` alone also writes the pending event after an ambiguous
submit:

| Event   | Line                                                                                              |
| ------- | ------------------------------------------------------------------------------------------------- |
| closure | `- {date} · posting dead: {status_reason \| not printed} — {job-search \| job-prep \| job-apply}` |
| reopen  | `- {date} · posting live again — job-search`                                                      |
| pending | `- {date} · submit unconfirmed: {reason} — job-apply`                                             |

Posting-state lines are closure and reopen only, each only from the writers its
row names; `submit unconfirmed` is not.

Blocks below the log from `job-apply` / `job-inbox` may carry posting-derived text — blockquoted or table cells, never a bare top-level `- ` line. Same injection law as the body: never emit the marker from a posting-derived value. Collapse every appended value to one line. A `>` prefix guards only its own line. Table-cell values escape `|` as `\|`.

## Re-run rules

Apply the admission rule in `job-search/references/flows/flow-match-gate.md` first.
A scored row outside the persist set skips all rules below. Never create, refresh,
reopen or move its dossier, even when the URL changed. An unscored row cannot
create a dossier. For an existing dossier, an unscored live row with `confirmed`
or `unknown` eligibility keeps the body and may only update the URL on a fold,
bump `last_seen` on refresh or record a reopen as described below.

Opening `---` through the ownership marker = scout-owned, rewritten each run. Below the marker belongs to operator / `job-prep` / `job-apply` / `job-inbox`; `status:` in frontmatter to operator / `job-apply` / `job-inbox`.

| On re-run                                                                                   | Do                                                                                                                                                                             |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Same normalized `url` exists                                                                | Rewrite scout-owned body; bump `last_seen`; keep `first_seen` **and the existing filename**                                                                                    |
| `status:` already set                                                                       | Never touch it — not even back to `new`                                                                                                                                        |
| Ownership marker / log tail                                                                 | Append below the marker; never rewrite or reorder existing log/application lines                                                                                               |
| Row now `dead`                                                                              | Append a log line unless the latest posting-state line is already a closure; set no status; leave the body                                                                     |
| Row now `eligibility: incompatible`                                                         | Existing file: rewrite the scout-owned body so the row reads `incompatible`; set no status. No file: create nothing                                                            |
| Row `live` again after dead                                                                 | Append a reopen log line; set no status; rewrite the body as normal                                                                                                            |
| Row's URL folded at extract from `A` to `B` (`job-search/references/flows/flow-extract.md`) | Only `A` exists → stop on a confirmed `job-apply` log. Else change URL and keep filename, `first_seen`, `status`, and log. Both exist → update `B` only. Name both under Gaps. |
| No file yet                                                                                 | Create with `status: new`                                                                                                                                                      |
| File has `incomplete: true` and the row is `live`                                           | Treat as existing: fill `## Posting`, drop `incomplete`; keep `status:`, `first_seen`, filename, and log                                                                       |
| File has `incomplete: true` and the row is `dead`                                           | Append the closure log line; leave body and flag                                                                                                                               |

For a live row that reaches these rules, append a reopen if the latest
posting-state line from `job-search`, `job-prep` or `job-apply` was a closure.
An unscored row with `confirmed` or `unknown` eligibility
gets the reopen line and a `last_seen` bump, and keeps its body.

For every create or update, obey `./references/contracts/contract-persistence.md`.
