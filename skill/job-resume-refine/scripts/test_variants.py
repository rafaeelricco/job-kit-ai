"""One test per Bullet variant rule moved out of contract-refine.md."""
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


if __name__ == "__main__":
    unittest.main()
