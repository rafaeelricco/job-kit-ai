"""Pin agreements no single shipped script can assert about itself.

Evidence cells, fit levels, guidance enums, duplicate-url wording, and scaffold error
scope are compared across the match modules. ``check_parse.check`` is driven
through the public ``check`` entry point against the whole-token table; the
scorer verifies quotes verbatim and has no token matcher to drift. Tracker query keys in
schema-dossier.md must equal ``normalize_url.TRACKER_*``.
"""

import unittest
import re
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Dict, FrozenSet, Mapping, Optional, Sequence, Tuple, get_args
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness  # noqa: E402

models = harness.load(harness.MATCH / "models.py")
score = harness.load(harness.MATCH / "score.py")
scaffold_guidance = harness.load(harness.MATCH / "scaffold_guidance.py")
validate_guidance = harness.load(harness.MATCH / "validate_guidance.py")
check_parse = harness.load(harness.REFINE / "check_parse.py")
normalize_url = harness.load(harness.STORE / "normalize_url.py")
normalize_source = harness.load(harness.STORE / "normalize_source.py")
validate_dossier = harness.load(harness.STORE / "validate_dossier.py")
FLOW_READ: Path = harness.SKILL / "job-store" / "references" / "flows" / "flow-read.md"

DECK: Path = (
    harness.SKILL
    / "job-profile"
    / "templates"
    / "data"
    / "search_packs.yaml"
)

SCHEMA_DOSSIER: Path = (
    harness.SKILL / "job-store" / "references" / "schemas" / "schema-dossier.md"
)
FLOW_GATE: Path = (
    harness.SKILL / "job-scout" / "references" / "flows" / "flow-gate.md"
)
FLOW_SEARCH: Path = (
    harness.SKILL / "job-scout" / "references" / "flows" / "flow-search.md"
)
FLOW_EXTRACT: Path = (
    harness.SKILL / "job-scout" / "references" / "flows" / "flow-extract.md"
)
FLOW_RANK: Path = harness.SKILL / "job-scout" / "references" / "flows" / "flow-rank.md"
FLOW_MATCH_GATE: Path = (
    harness.SKILL / "job-scout" / "references" / "flows" / "flow-match-gate.md"
)
FLOW_PREP: Path = harness.SKILL / "job-prep" / "references" / "flows" / "flow-prep.md"
CONTRACT_MATCH: Path = (
    harness.SKILL / "job-match" / "references" / "contracts" / "contract-match.md"
)
FLOW_JOB_MATCH: Path = (
    harness.SKILL / "job-match" / "references" / "flows" / "flow-match.md"
)
FLOW_MUTATE: Path = (
    harness.SKILL / "job-profile" / "references" / "flows" / "flow-mutate.md"
)
FLOW_PREFLIGHT: Path = (
    harness.SKILL / "job-scout" / "references" / "flows" / "flow-preflight.md"
)


@dataclass(frozen=True)
class BoundaryCase:
    """One text/token pair both whole-token matchers must agree on."""

    text: str
    token: str
    expected: bool


BOUNDARY_CASES: Tuple[BoundaryCase, ...] = (
    BoundaryCase("reactñ stack", "react", False),
    BoundaryCase("ongoing work", "go", False),
    BoundaryCase("c# and .net", "c#", True),
    BoundaryCase("node.js dev", "node.js", True),
    BoundaryCase("gestão de café", "café", True),
    BoundaryCase("react native", "react", True),
)


@dataclass(frozen=True)
class ScaffoldCase:
    """One candidate/job pair to scaffold and hand to the validator."""

    name: str
    candidate: Mapping[str, object]
    job: Mapping[str, object]


# The two ResumeGuidance fields scaffold_guidance leaves for the worker to fill.
# Validation errors naming these are expected on a raw skeleton; anything else
# means the scaffold got a field it owns wrong.


SCAFFOLD_CASES: Tuple[ScaffoldCase, ...] = (
    ScaffoldCase(
        name="empty candidate skills",
        candidate={"skills": [], "experience": []},
        job={
            "url": "https://example.test/a",
            "title": "Frontend Engineer",
            "required_skills": ["React"],
            "preferred_skills": [],
        },
    ),
    ScaffoldCase(
        name="empty required skills",
        candidate={"skills": ["React"], "experience": []},
        job={
            "url": "https://example.test/b",
            "title": "Frontend Engineer",
            "required_skills": [],
            "preferred_skills": ["TypeScript"],
        },
    ),
    ScaffoldCase(
        name="duplicate job terms",
        candidate={"skills": ["React", "React"], "experience": []},
        job={
            "url": "https://example.test/c",
            "title": "Frontend Engineer",
            "required_skills": ["React", "React"],
            "preferred_skills": ["React"],
        },
    ),
    ScaffoldCase(
        name="mixed case direct hold",
        candidate={"skills": ["React.js"], "experience": []},
        job={
            "url": "https://example.test/d",
            "title": "Frontend Engineer",
            "required_skills": ["react"],
            "preferred_skills": ["REACT"],
        },
    ),
    ScaffoldCase(
        name="matching candidate role",
        candidate={
            "skills": ["React"],
            "experience": [
                {
                    "company": "Acme",
                    "position": "Frontend Engineer",
                    "date": "2020-2024",
                }
            ],
        },
        job={
            "url": "https://example.test/e",
            "title": "Frontend Engineer",
            "required_skills": ["React"],
            "preferred_skills": [],
        },
    ),
)

DUPLICATE_URL: str = "https://example.test/duplicate"
DUPLICATE_MESSAGE: str = "duplicate JobProfile url"


def check_parse_contains(text: str, token: str) -> bool:
    """Run ``check_parse``'s own matcher by asking ``check`` for one identity token.

    ``check`` reports a token it never found under ``missing``; the out-of-order
    branch cannot fire for a single identity token, whose cursor is always 0. So an
    empty ``missing`` list is exactly "the real matcher found this token".
    """
    expected: Dict[str, object] = {
        "identity": [token],
        "roles": [],
        "skills": [],
    }
    verdict = check_parse.check(text, expected)
    return not verdict["missing"]


def instruction_text(path: Path) -> str:
    """Read shipped instructions with wrapping removed and case normalized."""
    return " ".join(harness.read(path).lower().split())


def instruction_section(path: Path, start: str, end: str) -> str:
    """Return one normalized markdown section, bounded by its next heading."""
    text = instruction_text(path)
    _before, marker, after = text.partition(start.lower())
    if not marker:
        raise AssertionError(f"missing instruction heading {start!r} in {path}")
    section, marker, _remainder = after.partition(end.lower())
    if not marker:
        raise AssertionError(f"missing instruction heading {end!r} in {path}")
    return section


def emittable_warnings() -> FrozenSet[str]:
    """Every code ``scaffold_guidance.source_warnings`` can return, derived by call.

    The four combinations of empty/non-empty candidate skills and job required
    skills cover both of the function's independent branches, so their union is the
    whole emittable set without any code being named here.
    """
    skill_choices: Tuple[Tuple[str, ...], ...] = ((), ("React",))
    required_choices: Tuple[Tuple[str, ...], ...] = ((), ("React",))
    found = set()
    for skills in skill_choices:
        for required in required_choices:
            candidate = models.CandidateProfile(skills=skills)
            job = models.JobProfile(url="https://example.test/w", required_skills=required)
            found.update(scaffold_guidance.source_warnings(candidate, job))
    return frozenset(found)


def scaffolded(case: ScaffoldCase) -> Dict[str, object]:
    """Return ``scaffold``'s output for one case, as JSON, worker untouched."""
    candidate = models.CandidateProfile.from_json(case.candidate)
    job = models.JobProfile.from_json(case.job)
    return scaffold_guidance.scaffold(candidate, job).to_json()


def identity_worker(guidance: Dict[str, object]) -> Dict[str, object]:
    """The no-op worker: guidance is handed to validation exactly as scaffolded."""
    return guidance


def guidance_payload(case: ScaffoldCase) -> Dict[str, object]:
    """Assemble the payload ``validate_guidance`` reads for one scaffolded case."""
    return {
        "candidate": dict(case.candidate),
        "jobs": [dict(case.job)],
        "guidance": [identity_worker(scaffolded(case))],
    }


def duplicate_sources() -> Tuple[Dict[str, object], Tuple[Dict[str, object], ...]]:
    """One candidate and one jobs list carrying the same url twice."""
    candidate: Dict[str, object] = {"skills": ["React"], "experience": []}
    job: Dict[str, object] = {
        "url": DUPLICATE_URL,
        "title": "Frontend Engineer",
        "required_skills": ["React"],
        "preferred_skills": [],
    }
    return candidate, (dict(job), dict(job))


def score_duplicate_message() -> Optional[str]:
    """Return the ``score_error`` ``score_all`` reports for the duplicated url."""
    candidate, jobs = duplicate_sources()
    payload = {
        "candidate": candidate,
        "jobs": [dict(job) for job in jobs],
        "matches": [{"url": DUPLICATE_URL, "score_breakdown": {"location": 10}}],
    }
    rows: Sequence[Dict[str, object]] = score.score_all(payload)
    errors = tuple(
        row["score_error"] for row in rows if isinstance(row.get("score_error"), str)
    )
    return str(errors[0]) if errors else None


def validate_duplicate_message() -> Optional[str]:
    """Return the validation error ``validate_guidance`` reports for the same urls."""
    candidate, jobs = duplicate_sources()
    payload = {
        "candidate": candidate,
        "jobs": [dict(job) for job in jobs],
        "guidance": [],
    }
    result = validate_guidance.validate_payload(payload)
    invalid = result["invalid"]
    messages = tuple(
        str(message)
        for row in invalid
        if row.get("url") == DUPLICATE_URL
        for message in row.get("errors", ())
    )
    return messages[0] if messages else None


class CeilingTests(unittest.TestCase):
    def test_every_ceiling_is_a_breakdown_field(self):
        names = frozenset(field.name for field in fields(models.ScoreBreakdown))
        for name in score.CEILINGS:
            with self.subTest(cell=name):
                self.assertIn(name, names)

    def test_source_is_the_only_extra_breakdown_field(self):
        names = frozenset(field.name for field in fields(models.ScoreBreakdown))
        self.assertEqual(names - frozenset(score.CEILINGS), frozenset({"source"}))

    def test_no_weights_or_bands_remain(self):
        for retired in ("WEIGHTS", "BANDS"):
            with self.subTest(name=retired):
                self.assertFalse(hasattr(score, retired))


class LevelTests(unittest.TestCase):
    def test_levels_match_the_literal(self):
        self.assertEqual(frozenset(models.LEVELS), frozenset(get_args(models.Level)))
        self.assertEqual(len(models.LEVELS), len(frozenset(models.LEVELS)))

    def test_levels_run_best_first(self):
        self.assertEqual(
            models.LEVELS, ("perfect_fit", "strong", "medium", "low", "insufficient_info")
        )

    def test_admitted_is_medium_and_above(self):
        self.assertEqual(models.ADMITTED, frozenset(models.LEVELS[:3]))
        for level in ("low", "insufficient_info"):
            with self.subTest(level=level):
                self.assertNotIn(level, models.ADMITTED)


class EnumDriftTests(unittest.TestCase):
    def test_allowed_status_matches_models(self):
        self.assertEqual(
            validate_guidance.ALLOWED_STATUS,
            frozenset(get_args(models.GuidanceStatus)),
        )

    def test_allowed_kind_matches_models(self):
        self.assertEqual(
            validate_guidance.ALLOWED_KIND,
            frozenset(get_args(models.RequirementKind)),
        )

    def test_allowed_warnings_matches_scaffold(self):
        self.assertEqual(
            validate_guidance.ALLOWED_WARNINGS,
            emittable_warnings() | frozenset({"no_relevant_role"}),
        )

    def test_alias_targets_are_shipped_pack_ids(self):
        """Every fold target must name a pack some deck declares.

        The aliases are policy, not derivation (a host cannot be mapped to an
        id by rule), so nothing else catches a target that was renamed out of
        the deck or typo'd — the fold would simply mint a new label.

        The runtime authority is the operator's own deck, which tests never
        read (`tests/test_prose.py` keeps the profile root out of the suite),
        so the shipped template stands in for it. OPERATOR_ONLY names the ids
        the template omits but an operator deck may declare; each one is a
        template gap, not an alias defect.
        """
        # The template ships board-API packs only, and no LinkedIn or
        # hiring.cafe pack; stored dossiers still carry these sources.
        operator_only = frozenset({"ashby", "greenhouse", "hiring-cafe", "linkedin-jobs"})
        declared = frozenset(
            re.findall(r"(?m)^  - id:\s*(\S+)", DECK.read_text(encoding="utf-8"))
        )
        self.assertTrue(declared, "parsed no pack ids from the shipped deck")
        for alias, target in sorted(normalize_source.ALIASES.items()):
            with self.subTest(alias=alias):
                self.assertIn(target, declared | operator_only)

    def test_no_alias_target_is_itself_an_alias(self):
        """A fold must land in one hop, or `canonical` would depend on order."""
        aliases = normalize_source.ALIASES
        self.assertEqual(frozenset(aliases.values()) & frozenset(aliases), frozenset())

    def test_alias_keys_are_not_themselves_pack_ids(self):
        """A deck id must never be an alias key, or a real source would fold away."""
        declared = frozenset(
            re.findall(r"(?m)^  - id:\s*(\S+)", DECK.read_text(encoding="utf-8"))
        )
        self.assertEqual(frozenset(normalize_source.ALIASES) & declared, frozenset())


class BoundaryAgreementTests(unittest.TestCase):
    def test_score_has_no_token_matcher_to_drift(self):
        """Quotes are verified verbatim (whitespace-folded), not by token match."""
        self.assertFalse(hasattr(score, "_contains_token"))
        self.assertTrue(score.quote_in("needs  React\nand Go", ("We needs React and Go daily",)))
        self.assertFalse(score.quote_in("React Native", ("Senior React", "Native apps")))
        self.assertFalse(score.quote_in("React", None))

    def test_check_parse_matcher_agrees_with_table(self):
        for case in BOUNDARY_CASES:
            with self.subTest(text=case.text, token=case.token):
                self.assertEqual(
                    check_parse_contains(case.text, case.token), case.expected
                )


class PolicyAgreementTests(unittest.TestCase):
    def test_duplicate_url_message_is_shared(self):
        from_score = score_duplicate_message()
        from_validate = validate_duplicate_message()
        self.assertEqual(from_score, DUPLICATE_MESSAGE)
        self.assertEqual(from_validate, DUPLICATE_MESSAGE)
        self.assertEqual(from_score, from_validate)

    def test_raw_scaffold_validates(self):
        """The scaffold fills every source-decided field, so a raw skeleton validates."""
        for case in SCAFFOLD_CASES:
            with self.subTest(case=case.name):
                result = validate_guidance.validate_payload(guidance_payload(case))
                self.assertEqual(result["invalid"], [])

    def test_direct_skill_hold_is_directional(self):
        cases = (
            ("React.js", "React", True),
            ("React", "React.js", False),
        )
        for candidate_term, job_term, expected in cases:
            with self.subTest(candidate=candidate_term, job=job_term):
                self.assertEqual(
                    models.direct_skill_hold(candidate_term, job_term), expected
                )


class JobScoutStoreInstructionTests(unittest.TestCase):
    def test_gate_reapplies_date_after_extract(self):
        gate = instruction_text(FLOW_GATE)
        self.assertIn("drop a `jd_date` older than the kit `date_posted` window", gate)
        self.assertIn("a blank date is not a drop", gate)
        self.assertIn(
            "printed work_model that does not intersect kit-true flags (unknown → not a drop; no kit-true flag → not a drop)",
            gate,
        )
        self.assertIn(
            "named onsite place with no shared work_model flag (no kit-true flag → not a drop)",
            gate,
        )

    def test_date_posted_window_has_one_home(self):
        # The window rules themselves live in skill/job-scout/scripts/test_gate_rules.py.
        self.assertIn("`./scripts/gate_rules.py` `window()`", instruction_text(FLOW_SEARCH))
        self.assertIn("run `./scripts/gate_rules.py`", instruction_text(FLOW_GATE))

    def test_search_keep_uses_residence_and_keeps_unknowns(self):
        search = instruction_text(FLOW_SEARCH)
        self.assertIn("job-profile/references/contracts/contract-geography.md", search)
        self.assertIn("printed permitted candidate locations incompatible with residence", search)
        self.assertIn("known unmet explicit authorization requirement", search)
        self.assertIn("→ drop; `worldwide` → keep", search)
        self.assertIn("unknown geographic membership or authorization stays unknown", search)
        self.assertNotIn("also_eligible_from", search)
        self.assertNotIn("legally_allowed_to_work_in_us", search)
        self.assertIn("location unknown → keep", search)
        self.assertIn("no kit-true flag → keep", search)
        self.assertIn("still collects stored slugs (2)", search)
        # Slug-from-URL rules (embed `for`, Lever EU) live in skill/job-scout/scripts/test_collect.py.
        self.assertIn("passing (1) and (2) as raw urls: the collector derives each tenant", search)

    def test_shared_geography_separates_residence_and_authorization(self):
        path = harness.SKILL / "job-profile" / "references" / "contracts" / "contract-geography.md"
        geography = instruction_text(path)
        self.assertIn("`data/basics.yaml` country", geography)
        self.assertIn("explicit country exclusions override broader included regions", geography)
        self.assertIn("missing hiring-location requirements stay unknown", geography)
        self.assertIn("never infer an authorization requirement from a remote country label alone", geography)
        self.assertIn("job-apply/references/contracts/contract-screening.md", geography)
        for path in (FLOW_SEARCH, FLOW_GATE, CONTRACT_MATCH):
            text = instruction_text(path)
            with self.subTest(path=path):
                self.assertIn("job-profile/references/contracts/contract-geography.md", text)
                self.assertNotIn("also_eligible_from", text)
                self.assertNotIn("remote bound to a country the kit has no authorization for", text)

    def test_authorization_derives_from_citizenships_and_permits(self):
        screening = instruction_text(harness.SKILL / "job-apply" / "references" / "contracts" / "contract-screening.md")
        self.assertIn("`citizenships` plus `basics.yaml` `permits`", screening)
        self.assertIn("| every result `false`", screening)
        self.assertIn("name the asked jurisdiction by its full country name or `eu`", screening)
        self.assertIn("never a bare two-letter code", screening)
        self.assertIn(
            "| a permit `true` and no citizenship `true` | `yes` | not derived | not derived |", screening
        )
        self.assertIn("a permit match never answers visa or sponsorship", screening)
        self.assertNotIn("| any `true`", screening)
        self.assertIn("only a country or the eu is a jurisdiction; any other region", screening)
        self.assertIn("eu free movement comes from citizenships only; a permit covers its own country", screening)
        self.assertIn('`"places": ["eu"]` once per citizenship and once for an asked country', screening)
        state = instruction_text(harness.SKILL / "job-match" / "references" / "schemas" / "schema-state.md")
        self.assertIn('"work_authorization": { "citizenships": [], "permits": [] }', state)
        self.assertNotIn("authorized_in", state)
        for path in harness.SKILL.rglob("*.md"):
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("legal_authorization", text)
                self.assertNotIn("requires_us_sponsorship", text)

    def test_eligibility_never_reads_search_markets(self):
        gate = instruction_text(FLOW_GATE)
        self.assertIn("residence matches the printed permitted candidate locations", gate)
        self.assertIn("no explicit authorization requirement remains unmet or unknown → `confirmed`", gate)
        self.assertIn("never match from search markets, citizenship, timezone, or the company's country", gate)
        self.assertIn("`work_model: remote` alone", gate)
        self.assertNotIn("a named `locations` entry", gate)
        rank = instruction_text(FLOW_RANK)
        self.assertIn("`score` is run-local: it is never written to a dossier", rank)
        self.assertNotIn("bucket", rank)
        self.assertNotIn("direct_regions", rank)

    def test_search_in_drop_never_reads_remote_postings(self):
        clause = "onsite or hybrid-without-remote place that matches no `location.search_in` entry"
        for path in (FLOW_GATE, CONTRACT_MATCH):
            text = instruction_text(path)
            with self.subTest(path=path.name):
                self.assertIn(clause, text)
                self.assertNotIn("location-restricted", text)

    def test_job_match_guards_empty_and_legacy_location(self):
        contract = instruction_text(CONTRACT_MATCH)
        self.assertIn("(never under `worldwide` or an empty `search_in`)", contract)
        for path in (FLOW_JOB_MATCH, FLOW_PREFLIGHT):
            text = instruction_text(path)
            with self.subTest(path=path):
                self.assertIn("presence of `location.also_eligible_from` or `direct_regions`, including empty values", text)
                self.assertIn("/job-profile continue fill basics.country", text)
                self.assertIn("missing or unresolved", text)
        state = instruction_text(harness.SKILL / "job-match" / "references" / "schemas" / "schema-state.md")
        self.assertIn('"residence": { "country": null, "regions": [] }', state)
        self.assertNotIn("country_code", state)
        self.assertNotIn("also_eligible_from", state)

    def test_legacy_candidate_yaml_moves_before_any_fact_reader_runs(self):
        mutate = instruction_text(FLOW_MUTATE)
        self.assertIn("legacy `data/candidate.yaml` present → move its valued keys in one confirm cycle", mutate)
        self.assertIn("| `screening_defaults.qa[]` | `answers.yaml` `qa[]`, appended verbatim |", mutate)
        self.assertIn(
            "| `work_preferences_from_resume.willing_to_*` | `job_search.yaml` `availability`: assessments → "
            "`technical_assessment`, drug tests → `drug_test`, background checks → `background_check` |",
            mutate,
        )
        screening = instruction_text(harness.SKILL / "job-apply" / "references" / "contracts" / "contract-screening.md")
        self.assertIn("`job_search.yaml` `availability` prints them", screening)
        self.assertNotIn("screening_defaults", screening)
        self.assertIn("create it from `./templates/data/answers.yaml`", mutate)
        self.assertIn("after every rename succeeds, delete `data/candidate.yaml`", mutate)
        self.assertIn("moved `qa[]` rows keep their `confirmed_at`", mutate)
        profile = instruction_text(harness.SKILL / "job-profile" / "SKILL.md")
        self.assertIn("when the operator runs `/job-profile` itself (not a skill loading this edit path)", profile)
        stop = "`data/candidate.yaml` present → stop; migrate via `/job-profile`."
        readers = (
            harness.SKILL / "job-apply" / "SKILL.md",
            harness.SKILL / "job-prep" / "SKILL.md",
            harness.SKILL / "job-match" / "SKILL.md",
            FLOW_PREFLIGHT,
        )
        for path in readers:
            with self.subTest(path=str(path.relative_to(harness.SKILL))):
                self.assertIn(stop, instruction_text(path))

    def test_careers_pack_stays_keep_only(self):
        mutate = instruction_text(FLOW_MUTATE)
        self.assertIn(
            "`packs location <id> surface` removes the key, and refuses on a `surface: careers` pack",
            mutate,
        )
        self.assertIn(
            "a `surface: careers` pack without `location: keep-only` fails validation",
            instruction_text(harness.SKILL / "job-profile" / "references" / "schemas" / "schema-search-packs.md"),
        )

    def test_packs_listing_shows_default_role_token(self):
        show = instruction_text(harness.SKILL / "job-profile" / "references" / "flows" / "flow-show.md")
        self.assertIn(
            "`tokens` = the placeholder tokens in the pack's `formulations`; key absent → `[role]`",
            show,
        )

    def test_hybrid_work_model_answers_remote_and_in_person_yes(self):
        screening = instruction_text(harness.SKILL / "job-apply" / "references" / "contracts" / "contract-screening.md")
        self.assertIn("remote is `yes` when `work_model.remote` or `work_model.hybrid` is true, else `no`.", screening)
        self.assertIn("in-person is `yes` when `work_model.onsite` or `work_model.hybrid` is true, else `no`.", screening)
        state = instruction_text(harness.SKILL / "job-match" / "references" / "schemas" / "schema-state.md")
        self.assertIn("| `preferences.remote` | `job_search.yaml` `work_model.remote` or `work_model.hybrid` true → `yes`", state)

    def test_tailored_resume_version_gates_leftover_reuse(self):
        refine = harness.SKILL / "job-resume-refine" / "references"
        report = instruction_text(refine / "formats" / "format-report.md")
        self.assertIn("cv: v2 · headline", report)
        inputs = instruction_text(
            harness.SKILL
            / "job-apply"
            / "references"
            / "contracts"
            / "contract-application-inputs.md"
        )
        self.assertIn("and a `cv: v2` line", inputs)
        contract = instruction_text(refine / "contracts" / "contract-refine.md")
        self.assertIn("never print a per-skill or per-discipline", contract)
        self.assertNotIn("no pool selection", contract)

    def test_equivalent_posting_is_a_gap_not_a_merge_or_log(self):
        schema = instruction_text(SCHEMA_DOSSIER)
        self.assertIn("scout writes two events, both posting state", schema)
        self.assertNotIn("| equivalent", schema)
        self.assertNotIn("| first persist", schema)
        scout = instruction_text(
            harness.SKILL / "job-scout" / "references" / "flows" / "flow-persist.md"
        )
        self.assertIn("do not merge", scout)
        self.assertIn("name the pair under gaps as `equivalent of scout/jobs/{other}`", scout)
        self.assertIn("write no log line for it", scout)
        queue = instruction_text(
            harness.SKILL / "job-store" / "references" / "flows" / "flow-queue.md"
        )
        self.assertIn("possible duplicate of scout/jobs/{other}", queue)
        self.assertIn("`new` and not dead-by-log", queue)
        self.assertIn("`applied`, `interview`, or `offer`", queue)
        self.assertIn("`pay below min per scout/jobs/{filename}: {pay_usd_year}`", queue)
        self.assertIn("clauses 1, 2, 4, 6, and 7 have none", queue)

    def test_zero_keep_runs_are_a_named_defect(self):
        search = instruction_text(FLOW_SEARCH)
        self.assertIn("`zero_result_runs` = runs that kept no card", search)
        self.assertIn("a routed run is one expanded formulation, or one board slug on a `kind: board` pack, with location applied only as a keep filter", search)
        self.assertIn("a dom run is one expanded formulation, per entry under a `search_in` list, or once under `worldwide`", search)
        self.assertIn("for dom runs under a `search_in` list, every run for one entry zero-keep", search)
        self.assertIn("→ `defect: zero_results`", search)
        self.assertIn("a pack with `location: keep-only` runs under a `search_in` list as under `worldwide`", search)
        self.assertIn("a `location: keep-only` pack has no per-location runs", search)
        self.assertNotIn("empty and clean is `pass`", search)

    def test_surface_interrupt_is_neither_zero_nor_unsubmitted_fault(self):
        search = instruction_text(FLOW_SEARCH)
        self.assertIn("`pack | formulations_run | zero_result_runs | unsubmitted_runs | verdict`", search)
        self.assertIn("is an interrupt, never a zero and never `query_not_submitted`", search)
        self.assertIn("re-submit one formulation that kept cards earlier in this run", search)
        self.assertIn("a run that recovers on another engine counts as submitted", search)
        self.assertIn("an interrupted page is not a zero_result_run", search)
        self.assertIn("every built run after the interrupted one is unsubmitted", search)
        self.assertIn(
            "`unsubmitted_runs` = built runs never submitted, counted after the interrupted run",
            search,
        )
        self.assertNotIn("every built run from the first interrupted one on", search)
        self.assertNotIn("counted from the first interrupted run", search)
        self.assertIn("`unsubmitted_runs` above `0` is always `defect: surface_interrupted`", search)
        self.assertIn("`query_not_submitted` names a pack fault", search)

    def test_dead_rows_are_decided_on_apply_signals_and_never_refilled(self):
        extract = instruction_text(FLOW_EXTRACT)
        search = instruction_text(FLOW_SEARCH)
        self.assertIn("`dead` is decided at the first page read", extract)
        self.assertIn("a 200 with a short not-found body counts", extract)
        self.assertIn("an ats api that returns no payload for the id", extract)
        self.assertIn("read nothing further on that page", extract)
        self.assertIn(
            "keep search columns (at minimum `url`) with `status` and `status_reason`",
            extract,
        )
        self.assertIn("the row keeps its pre-redirect url", extract)
        self.assertIn("a posting that redirects to another posting", extract)
        self.assertIn("is `dead` below and is never canonicalized", extract)
        self.assertIn("owns no dossier under its pre-fold url", extract)
        self.assertNotIn("closure lookup still finds", extract)
        self.assertNotIn("a posting that redirects → replace", extract)
        self.assertIn("no pack has a candidate cap", search)
        self.assertNotIn("pack cap", extract)
        self.assertIn("set its date control to the `date_posted` window when it has one", search)

    def test_dom_candidates_carry_a_proven_formulation(self):
        search = instruction_text(FLOW_SEARCH)
        schema = instruction_text(SCHEMA_DOSSIER)
        self.assertIn("a dom candidate's `matched_query` is the expanded formulation whose echo proved the run", search)
        self.assertIn("has no proven run and is not a candidate", search)
        self.assertIn("the pack declares its surfaces; a run never adds one", search)
        self.assertIn("an expanded pack formulation, or a `positions[]` entry on a `kind: board` or `kind: careers` route", schema)
        self.assertIn("outside a declared careers route", search)
        self.assertIn("use the board route's `positions[]` and `seniority` title rule", search)
        self.assertIn("is not a provenance and the row does not persist", schema)

    def test_board_slugs_are_discovered_new_first(self):
        discovery = instruction_text(harness.SKILL / "job-company-scout" / "references" / "flows" / "flow-discover.md")
        self.assertIn("if no corresponding template pack exists, use a declared careers pack", discovery)
        search = instruction_text(FLOW_SEARCH)
        other_ats = instruction_section(
            FLOW_SEARCH, "### Other ATS board routes", "## Declared careers listings"
        )
        board_api = instruction_section(
            FLOW_SEARCH, "### Board API route", "### Other ATS board routes"
        )
        prep = instruction_text(FLOW_PREP)
        self.assertIn(
            "`site:` cards on a `kind: board` pack are slug sources, not candidates",
            other_ats,
        )
        self.assertIn("(3) every row of each `slug_lists` entry", other_ats)
        self.assertIn("no slug is skipped or deferred to a later run", other_ats)
        self.assertNotIn("the window", other_ats)
        self.assertIn("disabled explicit tenants are excluded from every seed source", other_ats)
        self.assertIn('"slugs": <explicit seeds, (1), and (2)>', other_ats)
        self.assertNotIn("mod seed count", other_ats)
        self.assertNotIn("`data/boards.yaml` is an optional seed", other_ats)
        self.assertNotIn(
            "slugs are the `data/boards.yaml` rows whose `ats` equals the pack's; none → `defect: no_boards`",
            other_ats,
        )
        self.assertIn("selected profile pack only", board_api)
        self.assertIn("`route.ats` is `ashby`, `greenhouse`, or `lever`", board_api)
        self.assertIn("skips disabled `pack.boards` rows before validating board urls", board_api)
        self.assertIn("every row of each `route.slug_lists` entry whose tenant is not already a `pack.boards` row", board_api)
        self.assertIn(
            "if the pack has no enabled board and no `slug_lists` entry, report `defect: no_boards` and make no request",
            board_api,
        )
        self.assertIn('"boards": <pack.boards>, "lists": <slug_lists>', board_api)
        self.assertIn("do not send `slugs`, read the store for tenant seeds, or run a search engine", board_api)
        self.assertIn("valid_empty", board_api)
        self.assertIn("fallback_attempted", board_api)
        self.assertIn("fallback_recovered", board_api)
        self.assertIn("failed, partial, deferred, or unresolved runs are not zero-result runs", board_api)
        self.assertIn("board_api_branch: true", board_api)
        self.assertIn("sort by `first_seen` descending", prep)
        self.assertNotIn("then `first_seen` ascending", prep)
        self.assertIn("the match level is checked when scout first saves a row", prep)
        self.assertIn("can still be queued here; run `/job-match` to re-check fit", prep)
        self.assertNotIn("possible_match", prep)

    def test_board_api_full_source_and_fallback_scope_survive_to_match(self):
        search = instruction_text(FLOW_SEARCH)
        extract = instruction_text(FLOW_EXTRACT)
        match_gate = instruction_text(FLOW_MATCH_GATE)
        rank = instruction_text(FLOW_RANK)
        self.assertIn("board_api_branch: true", search)
        self.assertIn("it does not apply to ad-hoc packs or refresh rows", search)
        self.assertIn("carry it through match but never persist it", search)
        self.assertIn("preserve `board_api_branch: true`", search)
        self.assertIn("complete api jd", extract)
        # Per-ATS body fields live in skill/job-scout/scripts/test_api_posting.py.
        self.assertIn("run `./scripts/api_posting.py`", extract)
        self.assertIn("board-listing browser fallback", extract)
        self.assertIn("missing optional api date, pay, or geography", extract)
        self.assertIn("does not trigger browser fallback", extract)
        self.assertIn("board_api_branch: true", match_gate)
        self.assertIn("complete run-local jd", match_gate)
        self.assertIn("browser fallback body", match_gate)
        self.assertIn("posting-level browser fallbacks attempted, recovered", rank)
        self.assertIn("successful empty boards and incomplete coverage are distinct", rank)

    def test_discovery_markets_qualify_by_territory_headquarters(self):
        discovery = instruction_text(harness.SKILL / "job-company-scout" / "references" / "flows" / "flow-discover.md")
        self.assertIn("every market requires explicit headquarters or principal operating-base evidence", discovery)
        self.assertIn("the united kingdom is not a member", discovery)
        self.assertNotIn("for the uk market, require", discovery)
        template = (harness.SKILL / "job-profile" / "templates" / "data" / "search_packs.yaml").read_text(encoding="utf-8")
        for market in ("    uk:\n", "    us:\n", "    eu:\n"):
            self.assertIn(market, template)

    def test_company_list_limit_is_not_a_coverage_cap(self):
        search = instruction_text(FLOW_SEARCH)
        self.assertIn("the limit is not a coverage cap", search)
        self.assertIn("never `list_truncated`; the next run resumes from state", search)

    def test_stack_diagnostic_does_not_gate_full_matching(self):
        rank = instruction_text(FLOW_RANK)
        match_gate = instruction_text(FLOW_MATCH_GATE)
        reader = instruction_text(FLOW_READ)
        self.assertIn("either list empty → unscored (`—`)", rank)
        self.assertIn("keep that diagnostic value and continue to job match", rank)
        self.assertIn("never invent requirements from the profile", rank)
        self.assertIn("every input row proceeds to match below", match_gate)
        self.assertIn("including low or unknown rank `score`", match_gate)
        self.assertIn("rank `score` is diagnostic only; it never filters a row", match_gate)
        self.assertIn("keep: match level `perfect_fit`, `strong`, or `medium`", match_gate)
        self.assertIn('`job-match/references/contracts/contract-match.md` "fit levels"', match_gate)
        self.assertIn("a final level `low` goes to gaps as `match below bar`", match_gate)
        self.assertIn("a final level `insufficient_info` goes to gaps as `match insufficient info`", match_gate)
        self.assertIn("`job-match/references/flows/flow-match.md` review predicate", match_gate)
        self.assertIn("every `perfect_fit` and `strong` row", match_gate)
        self.assertIn("carry the scorer's `level` on each kept row for the chat list only; it is run-local", match_gate)
        self.assertIn("never written to a dossier", match_gate)
        shared = instruction_text(harness.MATCH.parent / "references" / "flows" / "flow-score.md")
        self.assertIn("`job-match/references/flows/flow-score.md`", match_gate)
        self.assertIn("then **score**, once for that row", shared)
        self.assertIn("low or unknown `score` does not prevent a new dossier", reader)

        obsolete = (
            "match_score",
            "match_decision",
            "match_confidence",
            "possible_match",
            "weak_match",
            "confidence` is below",
            "score<=7",
            "score≤7",
            "integer `score` ≤ 7",
            "integer `score` 8–10",
            "unscored rows get no new dossier",
        )
        for text in (rank, match_gate, reader):
            for phrase in obsolete:
                with self.subTest(text=text[:40], phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_normalizer_is_the_shipped_script(self):
        section = instruction_section(SCHEMA_DOSSIER, "## URL normalize", "## File format")
        self.assertIn("run `./scripts/normalize_url.py`", section)
        self.assertIn("never by hand", section)
        self.assertIn("`hiringcafe.com` `/job/{slug}-{id}` → `/job/{id}`", section)
        self.assertIn("compare normalized to normalized", section)

    def test_tracker_keys_match_prose(self):
        section = instruction_section(SCHEMA_DOSSIER, "## URL normalize", "## File format")
        rule = section.partition("3. drop tracker query keys")[2].partition("(case-insensitive)")[0]
        prose = frozenset(re.findall(r"`([^`]+)`", rule))
        script = frozenset(prefix + "*" for prefix in normalize_url.TRACKER_PREFIXES) | frozenset(
            key.lower() for key in normalize_url.TRACKER_KEYS
        )
        self.assertEqual(prose, script)

    def test_dossier_validator_matches_readers(self):
        rule = FLOW_READ.read_text(encoding="utf-8").partition("Required keys:")[2].partition(".")[0]
        self.assertEqual(tuple(re.findall(r"`([^`]+)`", rule)), validate_dossier.KEYS)

    def test_discovery_and_matching_are_pay_neutral(self):
        gate = instruction_text(FLOW_GATE)
        rank = instruction_text(FLOW_RANK)
        for text in (gate, rank, instruction_text(FLOW_JOB_MATCH), instruction_text(CONTRACT_MATCH)):
            for token in ("pay_usd_year", "below_min", "pay.py"):
                self.assertNotIn(token, text)
        self.assertIn("by level (`perfect_fit`, `strong`, `medium`", rank)
        self.assertIn("then `eligibility` `confirmed` before `unknown`", rank)
        self.assertIn("`{level label} {company} — {title}`", rank)
        self.assertIn("never print a number", rank)
        self.assertNotIn("match_score", rank)
        self.assertIn("stable input order for ties", rank)
        preflight = instruction_text(FLOW_PREFLIGHT)
        self.assertNotIn("plus pay min and target", preflight)
        self.assertIn("`exclude_hire_from`), `exclude_companies`, and the job-apply fact keys", preflight)
        self.assertNotIn("prune_score_max", preflight)
        self.assertIn("ignore the contents of the salary fields", preflight)
        self.assertNotIn("salary_expectations.salary_range_usd", preflight)
        self.assertNotIn("capped at 40", preflight)

    def test_application_queue_uses_current_minimum_and_raw_salary(self):
        queue = instruction_text(
            harness.SKILL / "job-store" / "references" / "flows" / "flow-queue.md"
        )
        self.assertIn("current `job_search.yaml` `salary_expectations.min` and this row's raw `salary`", queue)
        self.assertIn("fail only when the result's `below_min` is true", queue)
        self.assertIn("ignore any legacy dossier `pay_usd_year` row", queue)
        self.assertIn("a `pay.py` exit 1 stops the queue", queue)
        self.assertIn("`salary_expectations.salary_range_usd`, a `min` / `target` with `amount` or `period`", queue)
        self.assertIn("migrate via `/job-profile`. no row passes clause 7 on a stop", queue)
        schema = instruction_text(SCHEMA_DOSSIER)
        self.assertIn("keep printed `salary` as an application fact", schema)
        self.assertIn("accept legacy `pay_usd_year` rows when reading dossiers and omit them when writing", schema)


class EvidenceIsolationTests(unittest.TestCase):
    def evidence(self, cv_assessed=False):
        return {
            "cases": [{"target": "posting:1", "cv_assessed": cv_assessed,
                       "requirements": [{"id": "R1", "kind": "required", "text": "Kubernetes"}],
                       "sources": [{"id": "P1", "origin": "profile", "kind": "achievement",
                                    "location": "data/experiences.yml[0].summary[0]",
                                    "text": "Operated Kubernetes services. PrivateOnlyFact."}]}],
            "assessments": [{"target": "posting:1", "requirements": [{"requirement_id": "R1",
                             "support": "direct", "source_ids": ["P1"],
                             "cv_visibility": "absent" if cv_assessed else "unassessed", "question": None}]}],
        }

    def test_evidence_enrichment_leaves_matching_outputs_unchanged(self):
        import copy
        evidence = harness.load(harness.MATCH / "resume_evidence.py")
        candidate = {"roles": ["Senior Backend Engineer"], "skills": ["Python"], "years_experience": 7,
                     "experience": [{"company": "Example", "position": "Senior Backend Engineer"}]}
        job = {"url": "posting:1", "title": "Senior Backend Engineer", "required_skills": ["Python", "Kubernetes"],
               "preferred_skills": [], "years_experience": "5+", "seniority": "senior"}
        payload = {"candidate": candidate, "jobs": [job], "matches": [{"url": job["url"],
                   "strengths": ["PrivateOnlyFact"], "score_breakdown": {"seniority": 15, "location": 10}}]}
        original = copy.deepcopy(payload)
        before_matches = score.score_all(payload)
        before_guidance = scaffold_guidance.scaffold(models.CandidateProfile.from_json(candidate),
                                                     models.JobProfile.from_json(job)).to_json()
        diagnostic = evidence.validate_payload(self.evidence())
        self.assertEqual(diagnostic["invalid"], [])
        self.assertEqual(diagnostic["valid"][0]["requirements"][0]["action"], "inspect_cv")
        self.assertEqual(score.score_all(payload), before_matches)
        self.assertEqual(scaffold_guidance.scaffold(models.CandidateProfile.from_json(candidate),
                                                   models.JobProfile.from_json(job)).to_json(), before_guidance)
        self.assertEqual(payload, original)
        self.assertNotIn("privateonlyfact", models.CandidateProfile.from_json(candidate).evidence_tokens)
        self.assertNotIn("strengths", before_matches[0])
        self.assertNotIn("privateonlyfact", str(before_matches[0]).lower())
        self.assertEqual(before_guidance["requirements"][1]["status"], "unknown")

    def test_review_diagnostics_preserve_existing_numeric_anchors(self):
        evidence = harness.load(harness.MATCH / "resume_evidence.py")
        review = harness.load(harness.SKILL / "job-resume-review" / "scripts" / "review_score.py")
        parser = harness.load(harness.REPO / "tests" / "evals" / "report_parse.py")
        payload = {"criteria": {key: 3 for key in ("positioning", "skills", "organization", "visual", "writing", "parsing")},
                   "bullets": [{"id": "E1.B1", "rating": 4, "recent": True}],
                   "requirements": [{"id": "R1", "kind": "must", "credit": 0.5}]}
        before_score = review.score(payload)
        diagnostic = evidence.validate_payload(self.evidence(cv_assessed=True))
        self.assertEqual(diagnostic["invalid"], [])
        self.assertEqual(diagnostic["valid"][0]["requirements"][0]["action"], "surface_fact")
        self.assertEqual(review.score(payload), before_score)
        self.assertEqual(before_score["alignment"], 50)
        report = "Score: {}/100 · coverage 100% · final\n\n".format(before_score["score"]) + (
            "| Requirement | Weight | Evidence | Credit |\n"
            "| --- | --- | --- | --- |\n| Kubernetes | 2 | Skills only | 0.5 |\n")
        extra = ("\n| Requirement | Support | Source | Visibility | Next action |\n"
                 "| --- | --- | --- | --- | --- |\n"
                 "| Kubernetes | direct | Profile P1 | absent | Surface the verified work |\n")
        before, after = parser.parse(report), parser.parse(report + extra)
        for field in ("score", "coverage", "provisional", "capped_from", "criteria", "bullets", "matrix"):
            self.assertEqual(getattr(before, field), getattr(after, field))


if __name__ == "__main__":
    unittest.main()
