"""One test per Bullet variant rule moved out of contract-refine.md."""
import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest import mock

import variants
from variants import pick

ROLE = {"company": "Acme", "date": "Jan. 2022 -- Present", "bullets": [
    {"id": "acme-1", "visible": "Built the billing portal used by 40 merchants."},
    {"id": "acme-2", "visible": "Migrated the build to Vite and cut CI time."},
    {"id": "acme-3", "visible": "Led the design system effort."},
]}
OTHER = {"company": "Beta", "date": "Jan. 2020 -- Dec. 2021", "bullets": [
    {"id": "beta-1", "visible": "Wrote Python services for search."},
]}


def variant(replaces="Built the billing", visible="Built the billing portal in React for 40 merchants.",
            company="Acme", date="Jan. 2022 -- Present", process_count=False):
    return {"company": company, "date": date, "replaces": replaces,
            "visible": visible, "process_count": process_count}


def run(variant_list, terms=("React",), never_say=(), numbers=(), roles=(ROLE,)):
    return pick(list(roles), list(variant_list), list(terms), list(never_say), list(numbers))


class VariantTests(unittest.TestCase):
    def test_eligible_variant_with_more_required_terms_swaps(self):
        swaps, _, skipped = run([variant()])
        self.assertEqual(swaps, [{"block_id": "acme-1", "variant": 0}])
        self.assertEqual(skipped, [])

    def test_role_maps_only_on_unique_company_and_date(self):
        self.assertEqual(run([variant(date="Jan. 2019 -- Present")])[2], [{"variant": 0, "reason": "unmapped"}])
        twin = dict(ROLE, bullets=[{"id": "twin-1", "visible": "Other work."}])
        self.assertEqual(run([variant()], roles=(ROLE, twin))[2], [{"variant": 0, "reason": "unmapped"}])

    def test_replaces_is_case_sensitive_prefix_of_exactly_one_frozen_bullet(self):
        self.assertEqual(run([variant(replaces="built the billing")])[2], [{"variant": 0, "reason": "matched_0"}])
        twin = dict(ROLE, bullets=ROLE["bullets"] + [{"id": "acme-4", "visible": "Built the billing API."}])
        self.assertEqual(run([variant()], roles=(twin,))[2], [{"variant": 0, "reason": "matched_n"}])

    def test_prefix_folds_whitespace(self):
        self.assertEqual(run([variant(replaces="Built  the\nbilling")])[0][0]["block_id"], "acme-1")

    def test_never_say_or_process_count_is_ineligible(self):
        self.assertEqual(run([variant()], never_say=["billing PORTAL"])[2][0]["reason"], "never_say")
        self.assertEqual(run([variant(process_count=True)])[2][0]["reason"], "process_count")

    def test_new_number_needs_replaced_bullet_or_verified_outcome(self):
        new = variant(visible="Built the billing portal in React, lifting conversion 12%.")
        self.assertEqual(run([new])[2][0]["reason"], "unverified_number")
        self.assertEqual(run([new], numbers=["+12% conversion"])[0][0]["variant"], 0)

    def test_never_say_hits_at_a_word_start(self):
        self.assertEqual(run([variant()], never_say=["AI"])[0][0]["variant"], 0)
        self.assertEqual(run([variant(visible="Built the billing portal in React for 40 merchants, no rockstars.")],
                             never_say=["rockstar"])[2][0]["reason"], "never_say")
        self.assertEqual(run([variant(visible="Built the billing portal in React with AI for 40 merchants.")],
                             never_say=["AI"])[2][0]["reason"], "never_say")

    def test_digits_inside_names_are_not_numbers_but_spelled_numbers_are(self):
        s3 = variant(visible="Built the billing portal in React on AWS S3 for 40 merchants.")
        self.assertEqual(run([s3])[0][0]["variant"], 0)
        for name in ("P99", "ES2015", "H264"):
            glued = variant(visible="Built the billing portal in React with {} for 40 merchants.".format(name))
            self.assertEqual(run([glued])[0], [{"block_id": "acme-1", "variant": 0}], name)
        words = dict(variant(visible="Built the billing portal in React for three teams and 40 merchants."),
                     spelled_numbers=["3"])
        self.assertEqual(run([words])[2][0]["reason"], "unverified_number")
        base = dict(ROLE, bullets=[{"id": "t-1", "visible": "Led three teams on billing.", "spelled_numbers": ["3"]}])
        led = dict(variant(replaces="Led three", visible="Led three teams on billing in React."),
                   spelled_numbers=["3"])
        self.assertEqual(run([led], roles=(base,))[0], [{"block_id": "t-1", "variant": 0}])

    def test_swap_only_when_more_required_terms_print(self):
        same = variant(visible="Built the billing portal for 40 merchants quickly.")
        self.assertEqual(run([same])[2][0]["reason"], "no_gain")

    def test_terms_use_evaluator_whole_word_rule(self):
        self.assertEqual(run([variant(visible="Built the billing portal in Reactive for 40 merchants.")])[2][0]["reason"],
                         "no_gain")

    def test_tie_takes_most_then_first_in_file_order(self):
        one = variant(visible="Built the billing portal in React for 40 merchants.")
        two = variant(visible="Built the billing portal in React and TypeScript for 40 merchants.")
        swaps, _, skipped = run([one, two], terms=("React", "TypeScript"))
        self.assertEqual(swaps, [{"block_id": "acme-1", "variant": 1}])
        self.assertEqual(skipped, [{"variant": 0, "reason": "outranked"}])
        swaps, _, skipped = run([one, dict(one)])
        self.assertEqual(swaps[0]["variant"], 0)
        self.assertEqual(skipped, [{"variant": 1, "reason": "outranked"}])

    def test_required_term_bullets_move_first_stably_within_role(self):
        _, order, _ = run([], terms=("Vite", "design system"), roles=(ROLE, OTHER))
        self.assertEqual(order, [["acme-2", "acme-3", "acme-1"], ["beta-1"]])

    def test_order_uses_swapped_text(self):
        _, order, _ = run([variant()])
        self.assertEqual(order, [["acme-1", "acme-2", "acme-3"]])

    def test_cli_and_bad_input(self):
        payload = json.dumps({"roles": [ROLE], "variants": [variant()], "required_terms": ["React"]})
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(payload)), redirect_stdout(out):
            self.assertEqual(variants.main(), 0)
        self.assertEqual(json.loads(out.getvalue())["swaps"][0]["variant"], 0)
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("[]")), redirect_stdout(out):
            self.assertEqual(variants.main(), 2)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.role = copy.deepcopy(ROLE)
        self.bullets = self.role["bullets"]
        self.data = {
            "roles": [self.role, OTHER], "tasks": [],
            "required_terms": ["billing", "portal"],
            "evidence": {"schema_version": 1, "target": "posting:1", "requirements": []},
        }

    def task(self, name, support, *items):
        self.data["tasks"].append(name)
        sources = []
        for entry in items:
            origin = "profile" if "company" in entry else "cv"
            key = entry.setdefault("source_id", origin + ":" + entry.get("id", str(len(sources))))
            sources.append({"origin": origin, "id": key, "text": entry["visible"],
                            "location": key, "kind": "achievement"})
        row = {"requirement_id": name, "support": support,
               "sources": sources, "source_ids": [s["id"] for s in sources]}
        self.data["evidence"]["requirements"].append(row)
        return row

    def library(self, text):
        entry = dict(variant(visible=text), id="acme-extra")
        del entry["replaces"]
        self.data["achievements"] = [entry]
        return entry

    def test_new_partial_before_repeated_direct_then_keyword_tiebreak(self):
        self.task("scope", "partial", self.bullets[2])
        self.task("delivery", "direct", self.bullets[0], self.bullets[1])
        result = variants.select(self.data)
        self.assertEqual(result["order"], [["acme-1", "acme-3", "acme-2"], ["beta-1"]])
        self.assertEqual(result["coverage"][0], {
            "requirement_id": "scope", "support": "partial", "block_ids": ["acme-3"]})
        self.assertEqual(result["omitted"], [])

    def test_priority_then_stable_order_for_ties(self):
        self.task("first", "direct", self.bullets[1], self.bullets[2])
        self.task("second", "direct", self.bullets[0])
        self.assertEqual(variants.select(self.data)["order"][0], ["acme-2", "acme-1", "acme-3"])

    def test_choose_complementary_variant_even_with_fewer_hits(self):
        repeated = variant()
        fresh = dict(variant(visible="Built tools to reconcile payments."), source_id="profile:fresh")
        self.data["variants"] = [repeated, fresh, variant(visible="React billing portal.")]
        self.task("delivery", "direct", repeated, self.bullets[1])
        self.task("domain", "direct", fresh)
        result = variants.select(self.data)
        self.assertEqual(result["swaps"], [{"block_id": "acme-1", "variant": 1}])
        self.assertEqual(result["skipped"], [{"variant": 0, "reason": "outranked"},
                                             {"variant": 2, "reason": "no_gain"}])

    def test_swap_cannot_erase_a_cited_task(self):
        self.data["variants"] = [variant()]
        self.task("work", "direct", self.bullets[0])
        self.task("other", "direct", self.data["variants"][0])
        result = variants.select(self.data)
        self.assertEqual(result["swaps"], [])
        self.assertIsNone(result["coverage"][1]["support"])

    def test_add_only_for_new_proof_and_cap_only_when_requested(self):
        extra = self.library("Assessed risk for new suppliers.")
        self.task("design", "direct", self.bullets[2])
        self.task("risk", "partial", extra)
        result = variants.select(self.data)
        self.assertEqual(result["additions"], [{"block_id": "acme-extra", "achievement": 0}])
        self.assertEqual(len(result["order"][0]), 4)
        self.role["budget"] = 2
        result = variants.select(self.data)
        self.assertEqual(result["order"], [["acme-3", "acme-extra"], ["beta-1"]])
        self.assertEqual(result["omitted"], [{"block_id": "acme-1", "reason": "budget"},
                                             {"block_id": "acme-2", "reason": "budget"}])
        self.role["budget"] = 1
        with self.assertRaisesRegex(ValueError, "budget"):
            variants.select(self.data)

    def test_approved_tex_escapes_compare_as_visible_literals(self):
        raw = r"Built React \& TypeScript tools that cut errors by 20\%."
        self.role["verified_numbers"] = ["20"]
        extra = self.library("Built React & TypeScript tools that cut errors by 20%.")
        source = self.task("tools", "direct", extra)["sources"][0]
        source["text"] = raw
        self.assertEqual(variants.select(self.data)["additions"][0]["block_id"], extra["id"])
        self.assertEqual(source["text"], raw)
        extra["visible"] = extra["visible"].replace("tools", "services")
        with self.assertRaisesRegex(ValueError, "exact achievement"):
            variants.select(self.data)

    def test_formatted_profile_text_matches_visible_addition_and_swap(self):
        for kind in ("addition", "swap"):
            with self.subTest(kind=kind):
                case = EvidenceTests()
                case.setUp()
                visible = "Built React & TypeScript tools for billing."
                raw = r"Built \textbf{\emph{React} \& TypeScript} tools for billing."
                if kind == "addition":
                    item = case.library(visible)
                else:
                    item = variant(visible=visible)
                    case.data["variants"] = [item]
                source = case.task("tools", "direct", item)["sources"][0]
                source["text"] = raw
                result = variants.select(case.data)
                self.assertEqual(len(result[kind + "s"]), 1)
                self.assertEqual(source["text"], raw)
                item["visible"] = visible.replace("billing", "operations")
                with self.assertRaisesRegex(ValueError, "exact achievement"):
                    variants.select(case.data)

    def test_formatting_does_not_hide_commands_or_missing_braces(self):
        entry = self.library("Built React tools for billing.")
        source = self.task("tools", "direct", entry)["sources"][0]
        for raw in (r"Built \unknown{React} tools for billing.", r"Built \textbf{React tools for billing.",
                    r"Built \textbf{React} tools for \emph{a different client}."):
            source["text"] = raw
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "exact achievement"):
                variants.select(self.data)

    def test_redundant_addition_skipped(self):
        extra = self.library("Implemented billing portal features.")
        self.task("work", "direct", self.bullets[1], extra)
        self.assertEqual(variants.select(self.data)["additions"], [])

    def test_no_bullet_list_has_no_item_macro_for_additions(self):
        self.role["bullets"] = []
        extra = self.library("Implemented billing portal features.")
        self.task("work", "direct", extra)
        result = variants.select(self.data)
        self.assertEqual(result["order"], [[], ["beta-1"]])
        self.assertEqual(result["skipped"], [{"achievement": 0, "reason": "unmapped"}])

    def test_mixed_skill_and_work_citations_never_credit_the_skill(self):
        row = self.task("design", "direct", self.bullets[2], self.bullets[0])
        row["sources"][1]["kind"] = "skill"
        with self.assertRaisesRegex(ValueError, "achievement"):
            variants.select(self.data)
        del self.bullets[0]["source_id"]
        self.assertEqual(variants.select(self.data)["coverage"][0]["block_ids"], ["acme-3"])

    def test_shared_source_id_cannot_refer_to_two_texts(self):
        self.task("design", "direct", self.bullets[2])
        second = self.task("scope", "partial", self.bullets[2])
        second["sources"][0]["text"] = "Another achievement."
        with self.assertRaisesRegex(ValueError, "conflicting source"):
            variants.select(self.data)

    def test_unresolved_task_no_credit_retain_role_and_one_bullet(self):
        self.role["budget"] = 1
        self.task("unknown", "unresolved")
        result = variants.select(self.data)
        self.assertEqual(result["order"], [["acme-1"], ["beta-1"]])
        self.assertEqual(result["coverage"], [{"requirement_id": "unknown",
                                               "block_ids": [], "support": None}])

    def test_library_cannot_borrow_base_or_other_role_numbers(self):
        extra = self.library("Served 40 merchants across three markets.")
        extra["spelled_numbers"] = ["3"]
        self.task("markets", "direct", extra)
        self.data["verified_numbers"] = ["40", "3"]
        self.data["roles"][1] = dict(OTHER, verified_numbers=["40", "3"])
        for numbers in ([], ["3"], ["40"]):
            self.role["verified_numbers"] = numbers
            self.assertEqual(variants.select(self.data)["skipped"][0]["reason"], "unverified_number")
        self.role["verified_numbers"] = ["40", "3"]
        self.assertTrue(variants.select(self.data)["additions"])

    def test_approved_library_subject_to_all_safety_checks(self):
        extra = self.library("Led supplier audits.")
        self.task("lead", "direct", extra)
        for changes, reason in (({"date": "2023"}, "unmapped"), ({"process_count": True}, "process_count"),
                                ({}, "never_say")):
            self.data["achievements"] = [dict(extra, **changes)]
            self.data["never_say"] = ["Led"] if not changes else []
            self.assertEqual(variants.select(self.data)["skipped"], [{"achievement": 0, "reason": reason}])

    def test_inconsistent_sources_and_task_lists_fail_closed(self):
        row = self.task("work", "direct", self.bullets[0])
        for invalid in ([], "work", ["work", "work"], ["absent"], [1]):
            with self.assertRaises(ValueError):
                variants.select(dict(self.data, tasks=invalid))
        for field, value in (("kind", "skill"), ("origin", "profile"),
                             ("text", "Different work."), ("id", "unknown")):
            old = row["sources"][0][field]
            row["sources"][0][field] = value
            with self.assertRaises(ValueError):
                variants.select(self.data)
            row["sources"][0][field] = old
        for budget in (None, True, 0, -1, 1.5):
            self.role["budget"] = budget
            with self.assertRaisesRegex(ValueError, "budget"):
                variants.select(self.data)

    def test_missing_evidence_never_silently_enables_keyword_swaps(self):
        self.data["variants"] = [variant()]
        del self.data["evidence"]
        out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(json.dumps(self.data))), redirect_stdout(out):
            self.assertEqual(variants.main(), 2)
        self.assertIn("error", json.loads(out.getvalue()))


if __name__ == "__main__":
    unittest.main()
