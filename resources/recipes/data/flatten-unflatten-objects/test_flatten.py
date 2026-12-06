import copy
import json
import unittest
from pathlib import Path

from flatten import flatten, unflatten


def materialize(case):
    spec = case.get("input_spec")
    if not spec:
        return copy.deepcopy(case.get("input"))

    if spec["kind"] == "chain":
        value = spec["leaf"]
        for level in range(spec["depth"], 0, -1):
            value = {f"level{level}": value}
        return value

    if spec["kind"] == "circular":
        value = {"name": "cycle"}
        value["self"] = value
        return value

    raise ValueError(f"unknown input spec: {spec['kind']}")


class TypedBracketPathContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus_path = Path(__file__).with_name("conformance-corpus.json")
        cls.cases = json.loads(corpus_path.read_text(encoding="utf-8"))["cases"]

    def test_round_trip_cases_follow_the_contract(self):
        for case in self.cases:
            if case["operation"] != "round_trip":
                continue
            with self.subTest(case=case["id"]):
                source = materialize(case)
                if case["expected"] == "lossless":
                    restored = unflatten(flatten(source))
                    self.assertEqual(source, restored)
                elif case["expected"] == "error":
                    with self.assertRaises(Exception):
                        flatten(source)
                else:
                    self.fail(f"unexpected expectation {case['expected']}")

    def test_unflatten_cases_follow_the_contract(self):
        for case in self.cases:
            if case["operation"] != "unflatten":
                continue
            with self.subTest(case=case["id"]):
                if case["expected"] == "error":
                    with self.assertRaises(Exception):
                        unflatten(copy.deepcopy(case["flat_input"]))
                else:
                    self.fail(f"unexpected expectation {case['expected']}")


if __name__ == "__main__":
    unittest.main()
