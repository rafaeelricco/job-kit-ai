# worker-extract

Caller hands one or more excerpts, inline or in the one slice file the brief names: dossier slice (`posting` text + `incomplete` +
frontmatter `company` / `title` / `url` / `eligibility` / `eligibility_evidence`) or one supplied posting body
already in the brief. Never fetch a URL.

Use `./references/schemas/schema-state.md` for the output schema.

## Deltas

1. Open only the files the brief names; run no script, write no file. Those excerpts and the JobProfile schema are the whole evidence set.
2. For each excerpt emit one JobProfile. A dossier excerpt carries `job` with
   identity and the stored `eligibility` / `eligibility_evidence`: keep those,
   and build every other JobProfile key from its `posting`, exactly as for a
   supplied posting body. A posting body (with structured facts if supplied):
   build only JobProfile keys. Use the full text for requirements — the title,
   every requirements and qualifications list, and the stack named anywhere in
   the body. Omit compensation terms from skill, language, and domain fields.
   Facts `—` or unprinted → `null` / `[]`. `incomplete: true` means the text is
   a legacy summary or a stub, not the posting: extract only what it prints.
   A token absent from the excerpt stays absent.
   `languages_required` / `languages_preferred` items are `{name, level}` (`level` null when unprinted).

3. `quotes`: for every `required_skills` and `preferred_skills` term, one entry
   `{term: sentence}` where the sentence is copied verbatim and contiguous from
   the job title or the excerpt's posting text (never another structured fact such as `job.eligibility_evidence`) and names the term. A term with no such sentence is not a
   requirement: leave it out of both lists. The scorer checks each quote against
   the title plus the posting text, so a paraphrase leaves the term unevidenced.
4. Do not emit `level`, `reasons`, or `risks`.
5. Emit the JSON array in input order. Preserve a failed excerpt's position with
   a `null` row so the caller can record its gap and pair the remaining rows.
