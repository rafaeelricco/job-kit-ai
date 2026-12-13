# Job resume refine — flow

Load `./references/contracts/contract-refine.md` now. It owns the immutable
surfaces, Fact provenance, the selection steps, fit order, and failure behavior.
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
workflow. Direct URL refinement needs no saved dossier.

## Steps

### 1. Read the posting

| argument               | posting is                                     | `{slug}`                    |
| ---------------------- | ---------------------------------------------- | --------------------------- |
| `scout/jobs/` filename | that dossier, tailored from its live `url`     | filename minus `.md`        |
| a URL                  | the matching dossier, else the live page alone | that dossier's, else ad-hoc |
| pasted ad text         | the text itself; nothing to open               | ad-hoc                      |

Lookup obeys `job-store/references/schemas/schema-dossier.md` "URL normalize"
and its Slug rule. Compute identity with `./scripts/cv_guard.py` on JSON
stdin `{"action":"target","target":"…"}`. Use the normalized live URL after
redirects or the pasted ad text. Keep `target_sha256` for the report and
use `adhoc_slug` when there is no dossier. Never build a path from ad text.

Tailor from the live page when there is one, because a dossier's `## Posting`
may be stale. Page dead (404, expired, filled, withdrawn, or not accepting
applications) → stop. Record the company, title, required and preferred
requirements, and every printed domain, seniority, product, stack alias, and
supported exact term.

### 2. Freeze the baseline

Read `data/experiences.yml`, `data/skills.yaml`, `data/skills-by-company.yml`
when present, `data/languages.yaml`, `data/basics.yaml`, `data/job_search.yaml`
`positions`, confirmed duration answers from `data/answers.yaml` when present, and `data/stories/*.md` frontmatter. Story bodies stay closed; an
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

If a separate worker is unavailable, run the same classification inline
and validate it. Report consumed, inline, or fallback with the actual cause.
Invalid or missing guidance only disables advisory ordering. Always complete
the evidence steps below, including for direct skill holds.

Load `job-match/references/contracts/contract-resume-evidence.md`. Build one
trusted case for the canonical target, with separate CV and profile source IDs.
Apply steps 1–2 of the refinement contract. Full base inspection is required
before asserting visibility. Validate with `job-match/scripts/resume_evidence.py`.
Only use the unique `valid[0]` for that target, repair errors or stop. Record
priority IDs, exact source locations, privacy restrictions and any limitations.
Read each cited source in context. The validator checks provenance structure,
not whether the wording actually proves the work.

Run `./scripts/cv_guard.py` on JSON stdin before selecting and again after
each edit to the visible Summary. Example input:

```json
{
  "action": "summary",
  "summary": "Frontend engineer with five years building software products.",
  "years": { "career": 5, "full_time_engineering": 4 },
  "requirements": [
    { "scope": "full_time_engineering", "minimum": 5 },
    { "scope": "skill:Python", "minimum": 5 }
  ]
}
```

Use the empty string before drafting or when absent. Supply only confirmed
integer counts or null. Keep each scope distinct, including exact technology
and employment qualifiers. Compare explicit range bounds separately, never
substitute the upper bound as a count. Carry the ordered `tenure` results
into assessments and the report. Unmet and unresolved requirements are
gaps. An unsupported claim in the rendered text requires correction or FAIL.
For other languages omit durations unless separately verified as career-only.

### 4. Draft

`{stem}` = `python3 ./scripts/headline.py stem "{basics.yaml name}" "{title}"`;
`_Resume` marks a tailored package. `{dir}` = `scout/applications/{slug}`.

Create `{dir}` only after the baseline. Move any existing `*.pdf`, `*.tex`,
`match-report.md`, and `extraction-report.json` there to a `.prev` suffix: they
are this run's rollback, restored on any stop or `FAIL` (Rules, Failure).

Copy the base `.tex` to `{dir}/{stem}.tex` and apply `contract-refine.md` to
the copy, running `headline.py decide`, `variants.py`, and `skills_order.py`
where its surfaces table names them. Pass `evidence` = validated case,
`tasks` = ordered priority IDs, `achievements` = approved additions and
`roles[].budget` only on roles with a bullet list. Read the selector docstring
for item fields. Supply no discretionary scores. With zero real tasks skip
selection and keep all original bullets. On invalid selection fix the input
or roll back, never fall back to keyword-only mode. Compare `order`, `omitted`,
`additions` and `swaps` to the source before compilation. Preserve IDs of
surviving blocks and use the approved IDs for additions.
A variant swap replaces its block's expected text, a move reorders block IDs
inside one role, and a Headline swap replaces the `headline` block's text.
After every edit (draft, humanization, fit, or repair), refresh the editable
manifest entries and re-sequence block IDs after any move, from source and
Facts, never from PDF extraction.

Load `./references/formats/format-summary.md` before drafting the Summary.

### 5. Humanize the Summary

No Summary in the base → skip. Else load `job-humanize` and obey it once, with
`Surface: summary`, `CONTRACT` = `contract-refine.md` verbatim, and `DRAFT` =
the entire Summary. Recheck support, durations and selected exact terms.
All other blocks remain outside this pass.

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
Read the whole final CV and validate the same evidence catalog again with
its current CV sources and positions. Replace all baseline visibility judgments.
Report the actual visible contributors, including partial or absent proof.
Neither a keyword nor a selector citation proves an entire requirement.
Report posting eligibility per step 6 of `contract-refine.md`.

### 7. Report and clean up

Write `{dir}/match-report.md` exactly as
`./references/formats/format-report.md` defines. Before cleanup verify with
`./scripts/cv_guard.py` on JSON stdin using `action` = `verify`, absolute
`directory` = `{dir}` and the same `target` as step 1. Exit 2, any check failure
or any mismatch triggers rollback. Preserve unrelated plan and package files.

## Rules

- **Write-set:** `scout/applications/{slug}/` plus run-scoped temp for the
  baseline snapshot, expected manifest, and diagnostics. `data/`, `cv/`, and
  `scout/jobs/` stay read-only, and baseline material never enters the package
  or the profile, so a run can never damage the source it is checked against.
- **Cleanup:** only after every source, extraction, page, and visual check
  passes, both reports are complete, and the extraction hash matches the final
  PDF, remove `*.aux`, `*.log`, `*.out`, and all `.prev` backups. PASS leaves exactly these refinement outputs:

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
