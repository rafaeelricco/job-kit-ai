# Job resume refine — flow

Load `./references/contracts/contract-refine.md` now. It owns the immutable
surfaces, Fact provenance, the six ATS steps, fit order, and failure behavior.
An operation outside it and `./references/contracts/contract-extraction.md` is
refused.

## Needs

- One posting: a `scout/jobs/` filename, a URL, or pasted ad text. Two
  arguments, or a form none of these match → say which and stop without writing.
- `data/cvs.yaml` `adapt_per_vacancy` not `false`. `false` → say refinement is
  off and stop; any prepared package and the profile stay untouched.
- `data/cvs.yaml` `base`, resolved under `cv/`, with a `.tex` of the same stem
  beside the base PDF. Another source
  (`.docx`, `.md`, `.odt`, `.rtf`, …) → stop and name the format and path. No
  source → stop: a PDF is not a source.

CV selection belongs to the caller: `job-apply` keeps its prepared-plan,
refinement, prior-PASS, and base rules, and `job-prep` its own prepared
workflow. `status:` is not read here; `job-apply` gates its chain on
`status: new`.

## Steps

### 1. Read the posting

| argument               | posting is                                     | `{slug}`                    |
| ---------------------- | ---------------------------------------------- | --------------------------- |
| `scout/jobs/` filename | that dossier, tailored from its live `url`     | filename minus `.md`        |
| a URL                  | the matching dossier, else the live page alone | that dossier's, else ad-hoc |
| pasted ad text         | the text itself; nothing to open               | ad-hoc                      |

Lookup obeys `job-store/references/schemas/schema-dossier.md` "URL normalize"
and its Slug rule, never company+title: one company posts many roles. An
ad-hoc slug is `adhoc-{company}--{title}`; a dossier slug starts with an ISO
date, so the two never collide.

Tailor from the live page when there is one, because a dossier's `## Posting`
may be stale. Page dead (404, expired, filled, withdrawn, or not accepting
applications) → stop. Record the company, title, required and preferred
requirements, and every printed domain, seniority, product, stack alias, and
supported exact term.

### 2. Freeze the baseline

Read `data/experiences.yml`, `data/skills.yaml`, `data/skills-by-company.yml`
when present, `data/languages.yaml`, `data/basics.yaml`, `data/job_search.yaml`
`positions`, and `data/stories/*.md` frontmatter. Story bodies stay closed; an
empty story deck is normal. `job-profile` edits these files; this run never
opens a write prompt.

Report the base PDF's page count and whether it is older than its `.tex`;
neither replaces the compiled baseline.

Load `./references/contracts/contract-extraction.md` now: it defines the
expected manifest this step freezes. Before any package change, build the baseline `contract-refine.md` "Base
preservation" requires, in run-scoped temp storage: copy the untouched source,
freeze the ordered role/bullet inventory with stable block IDs and immutable
manifest entries, and compile the copy with step 6's `TEXINPUTS` and
`pdflatex` command, the temp directory standing in for `{dir}`. Record
source/PDF hashes, page count, and log result.

### 3. Get guidance

Resolve the installed `job-match` root and load its CandidateProfile and
JobProfile schemas, extractor, `ResumeGuidance` contract,
`job-match/references/workers/worker-resume-guidance.md`, and validator. Derive
the thin CandidateProfile from step 2's Facts. Extract one JobProfile from the
step 1 posting; never fetch it again. Scaffold one `ResumeGuidance` with
`job-match/scripts/scaffold_guidance.py`, have the guidance worker classify it,
and validate it, with no hard filters, scoring, ranking, or apply decision.

Resolve every non-held requirement against the full Fact set before using it.
Missing or invalid guidance → `guidance: fallback` and continue; it is never
a stop or `FAIL` on its own.

### 4. Draft

`{stem}` = `python3 ./scripts/headline.py stem "{basics.yaml name}" "{title}"`;
`_Resume` marks a tailored package. `{dir}` = `scout/applications/{slug}`.

Create `{dir}` only after the baseline. Move any existing `*.pdf`, `*.tex`,
`match-report.md`, and `extraction-report.json` there to a `.prev` suffix: they
are this run's rollback, restored on any stop or `FAIL` (Rules, Failure).

Copy the base `.tex` to `{dir}/{stem}.tex` and apply `contract-refine.md` to
the copy, running `headline.py decide`, `variants.py`, and `skills_order.py`
where its surfaces table names them. Block IDs frozen in step 2 never change:
a variant swap replaces its block's expected text, a move reorders block IDs
inside one role, and a Headline swap replaces the `headline` block's text.
After every edit (draft, humanization, fit, or repair), refresh the editable
manifest entries and re-sequence block IDs after any move, from source and
Facts, never from PDF extraction.

Load `./references/formats/format-summary.md` before drafting the Summary.

### 5. Humanize the Summary

No Summary in the base → skip. Else load `job-humanize` and obey it once, with
`Surface: summary`, `CONTRACT` = `contract-refine.md` verbatim, and `DRAFT` =
sentence 1, plus sentence 3 when the base has three. Selected exact terms and
acronyms must survive the rewrite. Sentence 2, role fields, bullets, Skills,
headings, and Technologies lines stay out. Bullets come verbatim from
`experiences.yml`, so they get no humanization pass.

### 6. Compile, fit, verify

Set `TEXINPUTS` to the `kpsewhich` directory for each preamble `\input{...}`
not already in `{dir}` or `cv/`, then `{dir}`, then `cv/`, then a trailing `:`.
Compile with `pdflatex -interaction=nonstopmode -halt-on-error
-output-directory={dir} {tex}`, then run `pdfinfo` and review every page
visually. Missing binaries → stop and name them.

Apply `contract-refine.md` "Fit" against the compiled baseline; a targeted
extraction repair follows its surfaces table. After the final fit, run the
evaluator `contract-extraction.md` defines:

```text
python3 ./scripts/evaluate_pdf.py /abs/{stem}.pdf < /run-temp/expected.json
```

It must return `PASS`. Save its stdout unchanged as
`{dir}/extraction-report.json`; its `pdf_sha256` must equal the final PDF's.
Then report posting eligibility per ATS step 6 of `contract-refine.md`.

### 7. Report and clean up

Write `{dir}/match-report.md` exactly as
`./references/formats/format-report.md` defines.

## Rules

- **Write-set:** `scout/applications/{slug}/` plus run-scoped temp for the
  baseline snapshot, expected manifest, and diagnostics. `data/`, `cv/`, and
  `scout/jobs/` stay read-only, and baseline material never enters the package
  or the profile, so a run can never damage the source it is checked against.
- **Cleanup:** only after every source, extraction, page, and visual check
  passes, both reports are complete, and the extraction hash matches the final
  PDF, remove `*.aux`, `*.log`, `*.out`, and all `.prev` backups. PASS leaves
  exactly:

      scout/applications/{slug}/
        match-report.md
        extraction-report.json
        {stem}.tex
        {stem}.pdf

- **Failure:** print extraction and source-comparison diagnostics, delete the
  failed `.tex` and `.pdf`, and restore the prior package, including no
  `extraction-report.json` when the prior package had none. With no prior
  package, leave `match-report.md` at `verdict: **FAIL**` and keep any
  `extraction-report.json` diagnostics. A stop leaves no new PASS package.
