# CV quality rubric — version 2

These weights are a designed evaluation framework, not a scientifically
validated scale, employer ATS score, or prediction of interview success.
`./scripts/review_score.py` owns the arithmetic.

| Criterion            | Weight | Assess                                                                |
| -------------------- | -----: | --------------------------------------------------------------------- |
| Positioning          |     15 | Top third of page 1: target title, specialty, strongest proof         |
| Achievement bullets  |     30 | Contribution, context, ownership, scope/outcome, clarity              |
| Skills and relevance |     15 | Focused capabilities that roles or projects name                      |
| Logical organization |     10 | Section order, chronology, dates, gaps, completeness, market norms    |
| Visual presentation  |      5 | Scannable role headers, hierarchy, whitespace, density, page breaks   |
| Writing              |     10 | Spelling, specific language, concision, consistency, varied structure |
| Parsing readiness    |     15 | Text recovery, reading order, intact fields and terminology           |

Rate each assessed criterion except Achievement bullets with an integer
from 0–4:
0 = absent or unusable; 1 = major weaknesses; 2 = mixed quality;
3 = solid with limited weaknesses; 4 = strong with no material weakness.
Explain each rating with located CV evidence and category-specific reasoning.

## Positioning

A recruiter's first pass reads the top third of page 1 and each role's
title, company, and dates. Rate Positioning on whether that area alone shows
the target title, specialty, and one strong proof. A missing summary is not
a deduction. A present summary takes that space, so a generic one lowers
Positioning. Audit a present summary for
identity, specificity, evidence, relevance, and concision with a separate
0–4 diagnostic rating. Generic means the patterns in
`job-resume-refine/references/formats/format-summary.md` "Not a summary",
or a summary about what the candidate wants rather than offers. Note,
without deducting, a summary over about 90 words or one in first person.
An objective statement suits students and career changers.

When a broad summary occupies the top third, assess whether it uses the
stronger target-relevant proof available elsewhere in the CV or corroborated
sources, including verified scale or a qualitative outcome. Relate its target
to resolved responsibilities the candidate demonstrates. Preserve historical
job titles; a functional explanation may clarify a title but must not replace it.

## Achievement bullets

Rate every experience/project bullet on the same 0–4 scale:
0 = no intelligible contribution;
1 = generic duty or unsupported claim, such as "responsible for", "helped
with", "worked on", or "involved in" with no outcome;
2 = specific action/context but unclear ownership or value, or a process
count (pull requests, commits, lines of code, tickets) as the only result;
3 = clear contribution with useful scope or concrete outcome; a percentage
or multiplier with no baseline, scale, or timeframe stops here;
4 = clear contribution, context, and convincing value with a result an
interviewer could probe, expressed concisely.
Bullets in the two most recent roles (latest end dates, current roles
first) weigh 2; other bullets weigh 1. A CV with no achievement
descriptions rates 0. Assess equivalent achievement descriptions when
experience uses paragraphs, one location per paragraph.

A demonstrated user capability or operational change is a concrete
qualitative outcome and can earn full credit. Apply this meaning of outcome
to ratings, Recruiter read, and action selection: an absent optional metric
does not erase an explicit qualitative result. Assess the specific contribution
and what it enables before calling a bullet duty-only or asking for scale.
Numbers and method details earn space when they clarify that evidence.
Note, without changing the rating, a bullet that bundles several
accomplishments or a round figure with no stated basis.

A technical reader should be able to connect the stated outcome to what the
candidate designed, implemented, integrated, evaluated, or operated. Explicit,
supported contribution matters even when a bullet rates 3 or 4.
Delivery (including publication), usage (internal testing, a customer pilot,
production), and measured impact are separate stages; coexisting milestones can
all be accurate, and an accurate release milestone can still need an
observed-use qualifier. Throughout the report, distinguish a stage stated in
the CV from one the reviewer inferred. A stage the CV states is a CV claim: keep it unless supplied
facts contradict it; missing private corroboration alone does not make it a
defect or an unknown. A stage no source states is never inferred from usage,
traffic, load, performance measurements, or delivery milestones, in praise or in
claims, because that invents usage the candidate never asserted; keep the
supported measurement or capability without a stage. When the CV states release
only and supplied facts limit usage to testing or a pilot, propose both the
supported release/timing and that usage limit; retain the wording when both are
already clear. Treat unstated usage as a clarification opportunity; ask about
an unstated stage only when it materially affects the assessment. Call a claim contradictory only when source evidence refutes what it
actually says.

## Skills and relevance

Distinguish experience evidence from a skill-list claim. A Skills entry no
role or project names is listed-only: parsers infer a skill's duration and
recency from the roles that mention it. Facts absent from the CV remain
visibility gaps; absence is not proof the candidate lacks them.

Ground missing-skill findings in the supplied posting or an explicit target
requirement. Use questions for additional potentially relevant
capabilities. Claims about market-wide screening need a supplied supporting
source.

## Organization and market norms

Judge length, section order, and presentation in the stated career and
market context. Avoid universal page-count, sentence-count, or font-size
penalties.
Evaluate exact displayed dates against the review date. Distinguish a style
inconsistency from an impossible range, future milestone, or difference among
sources. Respect documented role consolidation and explicit user choices.
Ask about unresolved discrepancies before recommending corrected dates or
splitting an entry.

Each of the first three items below lowers Logical organization; the last is
reported without a deduction:

- an unexplained gap of more than six months between roles, with the
  question to resolve;
- an employer a recruiter in the target market is unlikely to know, with no
  line on what it does or its size;
- for US, UK, Canadian, Brazilian, or remote-international targets, a photo,
  date of birth, marital status, national ID (CPF, RG, SSN), or full street
  address; state the norm applied for other markets, and apply the
  remote-international norm when no target market is known;
- when the target market differs from residence, whether work
  authorization, time zone, or contractor/EOR availability is visible. A
  missing line is a visibility gap, never an assumed answer.

## Writing

List every misspelling or wrong word as an observed defect at the top of
the fixes, after any blocking defects, and pass the count to
`./scripts/review_score.py` as `misspellings` (two or more cap Writing at 2).
`job-humanize/scripts/detect.py` hits, and most bullets sharing one sentence shape, are AI-writing risks:
recruiters report them, but no field study yet links them to callbacks.
Together they lower Writing by at most one point.

## Parsing readiness

Lower the rating for each observed failure:

- a page with no text layer;
- replacement (U+FFFD), private-use, control, or ligature code points in
  extracted text;
- words run together or split compared with the rendered page;
- a date range broken across lines, or a role's title, company, and dates
  separated in reading order;
- columns whose extraction interleaves;
- a file over 2.5 MB.

These risks do not prove that a given employer's parser fails.

## Blocking defects

A blocking defect makes the document unusable to a parser or a reader:

- no extractable text on any page;
- role headers or dates that extract out of order;
- text that extracts but is not visible on the rendered page;
- no email or phone number in the document body, including contact
  details that appear only in a page header or footer.

List each first in the fixes. Pass `./scripts/scan_cv.py` output to
`./scripts/review_score.py` as `scan` (its `blocking` issues count), and each
defect seen only on inspection, such as out-of-order headers, as `blocking`;
the overall score is then capped at 40.

## Score

Pass the ratings to `./scripts/review_score.py` as one JSON object on stdin:

- `criteria`: `positioning`, `skills`, `organization`, `visual`, `writing`,
  and `parsing`, each an integer 0–4, or `null` when unassessed;
- `bullets`: one `{"id": "E1.B1", "rating": 0-4, "recent": true}` per
  bullet, with `recent` true in the two most recent roles; `[]` when the CV
  has none;
- `blocking`: one short string per blocking defect the scan did not report;
- `scan`: the `./scripts/scan_cv.py` output, for PDF and DOCX;
- `misspellings`: the count of misspellings and wrong words;
- `requirements`, with a posting: one `{"id": "R1", "kind": "must", "credit": 1}`
  per matrix row, `kind` being `must`, `preference`, or `unclassified` and
  `credit` 0, 0.5, or 1.

Exit 1 with `review_score_error` means the input is malformed; fix it and
rerun. Report the script's numbers, never hand arithmetic.
Do not compare totals with different assessed coverage as equivalent.

## Posting alignment

If a posting is supplied, create a separate requirement-evidence matrix.
Deduplicate requirements. Weight explicit must-haves 2 and preferences 1;
unclassified requirements receive weight 1.
Evidence credit: clear support in an experience or project 1; partial
support, or support only in Skills or the summary, 0.5; not demonstrated 0.
Return N/A when no assessable requirements exist.
Report outside the alignment percentage: whether the headline title
matches or truthfully maps to the posting title; text copied from the
posting word for word; and a posting acronym or full form the CV never
spells the posting's way.
Report eligibility questions separately without assuming unknown answers.

## Recruiter read

Qualitative and outside score arithmetic. Screen the candidate as a
recruiter for the target role would, using only the CV, the posting, and
the LinkedIn profile when supplied. Give:

- a shortlist call (advance, unsure, or not advance on this evidence) with
  the strongest supported reason for and against. State "no material concern
  identified" when no meaningful contrary reason is supported;
- when LinkedIn is supplied, whether its headline, titles, employers, and
  dates agree with the CV; a difference is a question to resolve, not proof
  either way;
- up to three hesitations a recruiter is likely to have, each with its CV
  location and the question that would resolve it.

## Career positioning

Run this diagnostic and Recruiter search visibility only when the user asks
for them. Both are qualitative and outside score arithmetic.

Give the reading a senior recruiter would give, direct and without generic
praise. Open with an honest diagnosis of why the search is probably not
producing results, each reason tied to a CV location or supplied context,
and say which reasons the CV cannot settle. Place the realistic level in market context:
the company types and sizes where the candidate is most competitive today. Name concrete
titles to search for within each direction. When the user names a target
role above the current level (for example Director or VP), state what is
missing to reach it. Immediate
actions cover repositioning the CV and LinkedIn profile and how the search is
run. Leave out compensation research and multi-year plans. Screening rates or
fit percentages from recruiter anecdotes are one person's experience, never
thresholds to score against. Present the result as a starting point, not a
verdict: it does not replace a conversation with someone who knows the market.

Compare the level advertised by the CV with the responsibility it
demonstrates: scope, autonomy, decision complexity, ownership, outcomes,
and influence. Separate individual-contributor and management evidence.
Titles and years alone do not establish seniority. Give a supported level
or range, its evidence, and the uncertainty; do not claim to establish the
candidate's actual ability from the document.

Offer up to three supported role directions and explain the evidence for
each. Keep conditional targets that require unshown responsibilities in the
gap questions, outside the supported-direction list.
Label each direction's industry context as demonstrated or a transfer
hypothesis; do not combine both under a demonstrated claim.
Discuss company size or stage only where the evidence supports it. Headcount
establishes size, not company stage, funding, or growth.
These are search directions, not rankings of live openings or predictions
of hiring success.

For the target role or supplied ambition, distinguish evidence already
available to surface, unanswered evidence questions, and development needs
established by the available facts. Missing CV evidence alone does not
establish missing experience. When the available evidence does not establish
experience, ask whether it exists rather than assuming it probably does.
Private Profile facts must be labeled when
they support a direction that the CV does not yet demonstrate.

## Recruiter search visibility

Check recognizable target titles, truthful title equivalents, important
capabilities, and relevant acronym/full-form variants against the posting
when supplied, otherwise against the resolved target and demonstrated work.

For each material term, distinguish visible and supported wording,
supported work expressed implicitly, listed-only claims, unsupported terms,
and unassessed surfaces. Cite the CV location or inspected page section.
Recommend terminology only when the underlying work supports it; preserve
historical titles and distinguish any functional explanation from the title.

Read each surface as a sourcer running Boolean searches would: can a search
for the role and capability terms find this profile without the candidate
applying? On LinkedIn, check where Recruiter search matches keywords: the
headline/profile card, About, each experience's title, description, and
location, and Skills.

Assess the CV and each supplied professional surface separately. Page
snapshots establish only what their supplied content shows. Inaccessible
pages remain unassessed, never absent from search or evidence of low ability.

Show one illustrative Boolean query using relevant title alternatives and
capabilities, then trace its terms to the evidence. Present it as a terminology
diagnostic, not a test of indexing, ranking, or recruiter discovery.
Build it as LinkedIn Recruiter supports: uppercase AND, OR, NOT; parentheses to
group; quotes for exact phrases in job titles, companies, and keywords; "+" and "-" are unsupported. Filters include
job titles, location, companies, skills, schools, industries, and spoken
languages. Keep it specific and inclusive, built from related titles and
essential skills rather than long exclusion lists; overlong queries degrade
results. Stop words such as
"and", "of", "for", "with", "after" are ignored, so "after sales" matches
"sales": distinctive words carry the match, and exact phrase presence is not a
complete model of search.
Do not repeat promotional claims as fact: that portals or applications no
longer work, that recruiters stopped reading CVs, that a profile is invisible
unless it matches an exact syntax, or that wording produces a salary or hiring
outcome.
