import copy
import json
import unittest

from blocklists.packs import check, load_all, problems

from .helpers import REAL

SCHEMA = json.loads((REAL / "packs/schema.json").read_text("utf-8"))
INDIA = json.loads((REAL / "packs/in.json").read_text("utf-8"))


class Packs(unittest.TestCase):
    def wrong(self, change, message):
        pack = copy.deepcopy(INDIA)
        change(pack)
        found = check(json.dumps(pack), SCHEMA, "in.json")
        self.assertTrue(any(message in problem for problem in found), found)

    def test_real_packs_pass(self):
        self.assertEqual(set(load_all(REAL / "packs")), {"in.json", "au.json"})

    def test_nothing_can_delete(self):
        for action in ("delete", "block", "reject"):
            self.wrong(lambda p, a=action: p["sender_rules"][0].update(action=a), "should be one of")

    def test_shape(self):
        self.wrong(lambda p: p.pop("summary"), "missing summary")
        self.wrong(lambda p: p.update(extra=1), "unknown field: extra")
        self.wrong(lambda p: p.update(format=2), "should be 1")
        self.wrong(lambda p: p.update(version="1"), "should be: integer")
        self.wrong(lambda p: p.update(version=True), "should be: integer")
        self.wrong(lambda p: p.update(version=0), "out of range")
        self.wrong(lambda p: p.update(calling_code="+91"), "wrong form")
        self.wrong(lambda p: p.update(sources=[]), "at least 1")
        self.wrong(lambda p: p["sources"][0].update(url="http://a.example"), "wrong form")
        self.wrong(lambda p: p["sender_rules"][0].update(title="x"), "too short")
        self.wrong(lambda p: p["number_rules"][0].update(digits=[10, 10]), "repeats")

    def test_sense(self):
        self.wrong(lambda p: p.update(country="AU"), "should be called au.json")
        self.wrong(lambda p: p.update(updated="2027-02-30"), "not a real date")
        self.wrong(lambda p: p["sender_rules"][1].update(id="in-text-promotion"), "used twice")
        self.wrong(lambda p: p["notes"][0].update(sources=["made-up"]), "no source called made-up")
        self.wrong(lambda p: p["sources"].append({**p["sources"][0], "id": "spare"}), "never used")
        self.wrong(lambda p: p["sender_rules"][0].update(action="warn"), "needs a message")
        self.wrong(lambda p: p["sender_rules"][0].update(value="-Q"), "should match 'XX-BRAND-P' but does not")
        self.wrong(lambda p: p["sender_rules"][0]["examples"].update(does_not_match=["A-P"]), "should not match")

    def test_india_140_and_1600_are_left_alone(self):
        for start in ("140", "1600", "1601", "1", "14", "16", "14012"):
            rule = {**INDIA["number_rules"][0], "id": "x", "starts_with": [start], "action": "silence"}
            self.wrong(lambda p, r=rule: p["number_rules"].append(r), "must be left alone")

    def test_not_json(self):
        self.assertIn("not valid JSON", check("{", SCHEMA, "in.json")[0])

    def test_checker_refuses_schema_words_it_does_not_know(self):
        with self.assertRaisesRegex(ValueError, "does not know"):
            list(problems("a", {"type": "string", "format": "uri"}, {}))
