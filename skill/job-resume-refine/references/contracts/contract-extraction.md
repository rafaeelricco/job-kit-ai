# Contract (PDF extraction evaluator)

This is the authoritative contract for `./scripts/evaluate_pdf.py`. It is a
read-only check of a compiled resume PDF. It does not edit the PDF, source,
Facts, package, or profile, and it never installs tools or uses OCR. It checks
extracted text against a source-grounded manifest; it cannot prove whether a
PDF text object is visually hidden. Manifest construction, source comparison,
and visual review own that visibility check. PDF metadata, annotations, hidden
text, and other non-visible coverage never count as intentional coverage.

## Invocation and dependencies

Run it with the first available Python 3 launcher:

```text
python3 ./scripts/evaluate_pdf.py /abs/resume.pdf < expected.json
```

On Windows use `py -3` when available. The evaluator uses only the Python
standard library and the installed Poppler `pdftotext` executable. It runs
`pdftotext` twice against the same PDF: once in default mode and once with
`-layout`. The modes are required checks of one engine, not independent
implementations.

The expected manifest is read from stdin. It is created from the source and
Facts before compilation; it is never inferred from extracted text. It must
describe the complete visible inventory expected in the PDF, including
headings, identity, Summary, role headers, every selected bullet,
optional Technologies lines, Skills rows, and education. A base whose name
line carries a `% headline` comment gets three ordered blocks there: `name`,
then `headline`, then `identity` for the contact parts. Immutable base
bullets use stable IDs that remain unchanged across a refinement run. Apply the verified selection to the source manifest before evaluating the PDF.
Retain original IDs for swaps, insert approved addition IDs in their own role
and exclude only recorded omissions. Keep the full baseline for comparison.
Other changes are limited to editable blocks under the refinement contract.

## Expected manifest

The complete input object is:

```json
{
  "schema_version": 1,
  "blocks": [{ "id": "summary", "parts": ["non-empty expected visible text"] }],
  "terms": ["exact supported posting term"]
}
```

`schema_version` is the integer `1`. `blocks` is non-empty. Each block has a
non-empty string `id` and a non-empty `parts` array containing only non-empty
strings; block IDs are unique. `terms` is an array of non-empty strings. Terms
are deduplicated for coverage counts while preserving their first-seen order;
`terms: []` is valid. Unknown keys, malformed JSON, invalid UTF-8, empty IDs,
empty parts, or empty terms are input errors.

`terms` contains the exact supported posting terms selected for this compiled
artifact. Supported terms omitted by fit remain requirement-coverage gaps in
`match-report.md`; they are not added to the final manifest merely to force an
extraction failure.

Blocks are ordered groups. All blocks must occur in expected order in the
extracted body. Parts within one block may occur in any order, but each part
must be assigned to a non-overlapping occurrence. Different parts may have
overlapping text and still need separate occurrences. A Summary match cannot
mask a missing, damaged, or misplaced role header, bullet, or other block.
Missing, reordered, duplicated-when-a-distinct-occurrence-is-required, or
damaged expected content is `FAIL`.

## Matching and verdicts

`evaluate_pdf.py` owns matching; `test_evaluate_pdf.py` and `test_check_parse.py`
(quote and dash folds) pin each rule:
NFC and whitespace folding, quote and dash variants, source-grounded
hyphenation, ligature warnings, exact-term word boundaries (`C++` never
satisfies `C`), control characters, and the two-mode verdict. Exit status is
`0` for `PASS`, `1` for `FAIL`, and `2` for `ERROR`; `PASS` needs both modes to
pass. Two rules matter when you build the manifest: an exact term never matches
through a ligature, dehyphenation, or joined words, so select the term as the
page prints it; and a Summary hit never stands in for another block.

## Output JSON

One JSON object on stdout, no prose. The run reads `verdict`, `pdf_sha256`
(lowercase hex SHA-256 of the PDF), `modes.default` and `modes.layout` (each
with `verdict`, `blocks.recovered`/`blocks.total`, `terms.matched`/`terms.total`,
and `issues`), and the top-level `issues`. An issue has `severity`, `code`, and
`message`, plus `block_id`, `term`, `page`, and `excerpt` when known; a
top-level copy of a mode's issue names its `mode`. `tool.version` is `null`
when it cannot be read. Warnings
stay in `issues` even on `PASS`. `test_evaluate_pdf.py` pins the full shape,
including the echoed `expected` manifest and `tool`.
