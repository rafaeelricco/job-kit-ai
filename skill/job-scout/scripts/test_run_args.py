import json
import os
import subprocess
import sys
import unittest

from run_args import Stop, bind

HERE = os.path.dirname(os.path.abspath(__file__))
DECK = [{"id": "remote-ok", "entry": "https://a.test"}, {"id": "off", "enabled": False},
        {"id": "hn", "entry": "https://a.test"}]
KEY = {"TYPESAFE_API_KEY": "k"}


def ids(out):
    return [p["id"] for p in out["packs"]]


class Bind(unittest.TestCase):
    def stops(self, tokens, deck=DECK, env=KEY):
        with self.assertRaises(Stop):
            bind(tokens, deck, env)

    def test_no_token_lists_enabled_packs(self):
        out = bind([], DECK, {})
        self.assertEqual((out["mode"], ids(out)), ("list", ["remote-ok", "hn"]))

    def test_no_enabled_pack_and_no_url_stops(self):
        self.stops([], deck=[{"id": "off", "enabled": False}])
        out = bind(["jobs.example.com"], [{"id": "off", "enabled": False}], {})
        self.assertEqual(ids(out), ["jobs.example.com"])

    def test_all_runs_every_enabled_pack_then_adhoc(self):
        out = bind(["https://x.test/careers", "all"], DECK, {})
        self.assertEqual(ids(out), ["remote-ok", "hn", "x.test"])

    def test_named_ids_run_in_file_order_unique(self):
        self.assertEqual(ids(bind(["hn", "remote-ok", "hn"], DECK, {})), ["remote-ok", "hn"])

    def test_all_with_a_pack_id_stops(self):
        self.stops(["all", "hn"])

    def test_unknown_or_disabled_id_stops(self):
        self.stops(["nope"])
        self.stops(["off"])

    def test_bare_domain_is_adhoc_with_https(self):
        pack = bind(["jobs.example.com/eng"], DECK, {})["packs"][0]
        self.assertEqual(pack, {"id": "jobs.example.com", "adhoc": True, "source": "jobs.example.com",
                                "entry": "https://jobs.example.com/eng", "formulations": ["[role]"]})

    def test_adhoc_id_collision_gets_suffix(self):
        out = bind(["https://x.test/a", "https://x.test/b"], [{"id": "x.test"}], {})
        self.assertEqual(ids(out), ["x.test-2", "x.test-3"])

    def test_adhoc_unique_by_entry(self):
        self.assertEqual(ids(bind(["x.test", "https://x.test"], DECK, {})), ["x.test"])

    def test_repeated_entry_takes_no_collision_suffix(self):
        self.assertEqual(ids(bind(["x.test", "https://x.test", "https://x.test/b"], DECK, {})), ["x.test", "x.test-2"])

    def test_refresh_alone_or_with_typesafe(self):
        self.assertEqual(bind(["refresh"], DECK, {})["mode"], "refresh")
        self.assertTrue(bind(["refresh", "--typesafe"], DECK, KEY)["typesafe"])
        self.stops(["refresh", "hn"])
        self.stops(["refresh", "x.test"])

    def test_typesafe_rules(self):
        self.assertTrue(bind(["all", "--typesafe"], DECK, KEY)["typesafe"])
        self.stops(["all", "--typesafe", "--typesafe"])
        self.stops(["all", "--typesafe"], env={})
        self.stops(["all", "--typesafe"], env={"TYPESAFE_API_KEY": ""})

    def test_unknown_flag_stops(self):
        self.stops(["all", "--fast"])


class Cli(unittest.TestCase):
    def test_stop_exits_2(self):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "run_args.py")],
                              input=json.dumps({"tokens": ["nope"], "deck": DECK}),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("stop", json.loads(proc.stdout))

    def test_tokens_must_be_an_array(self):
        proc = subprocess.run([sys.executable, os.path.join(HERE, "run_args.py")],
                              input=json.dumps({"tokens": "all", "deck": [{"id": "a"}, {"id": "l"}]}),
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("run_args_error", json.loads(proc.stdout))


if __name__ == "__main__":
    unittest.main()
