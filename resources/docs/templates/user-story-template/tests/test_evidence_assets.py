import csv
import re
import unittest
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collect_user_story_dataset import evenly_spaced
from generate_evidence_svgs import format_percentage, missing_rates, score_summary

ROOT = Path(__file__).resolve().parents[1]


class EvidenceAssetsTest(unittest.TestCase):
    def test_evenly_spaced_keeps_first_last_and_requested_size(self):
        items = [{"number": number} for number in range(25)]
        selected = evenly_spaced(items, 10)
        self.assertEqual(len(selected), 10)
        self.assertEqual(selected[0]["number"], 0)
        self.assertEqual(selected[-1]["number"], 24)

    def test_dataset_rates_match_csv_rows(self):
        with (ROOT / "dataset/public-user-stories.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 40)
        rates = missing_rates(rows)
        self.assertEqual(rates["scope_boundary_present"], 1.0)
        self.assertGreater(rates["negative_or_edge_path_present"], 0.7)
        self.assertLess(rates["implementation_details_stay_out"], 0.3)

    def test_generated_svgs_exist_and_embed_dataset_percentage(self):
        expected = [
            "user-story-corpus-failures.svg",
            "user-story-corpus-failures-mobile.svg",
            "user-story-corpus-failures.es.svg",
            "user-story-corpus-failures-mobile.es.svg",
        ]
        for name in expected:
            with self.subTest(name=name):
                path = ROOT / "out" / name
                self.assertTrue(path.exists())
                text = path.read_text(encoding="utf-8")
                self.assertIn("<svg", text)
                self.assertIn("100%", text)
                self.assertNotRegex(text, r"&[a-zA-Z]+;")
                with (ROOT / "dataset/public-user-stories.csv").open(encoding="utf-8", newline="") as handle:
                    rows = list(csv.DictReader(handle))
                lang = "es" if name.endswith(".es.svg") else "en"
                for rate in missing_rates(rows).values():
                    self.assertIn(format_percentage(rate, lang), text)
                font_sizes = [int(size) for size in re.findall(r'font-size="(\d+)"', text)]
                if "mobile" in name:
                    self.assertIn('height="740"', text)
                    self.assertIn('width="430"', text)
                self.assertGreaterEqual(min(font_sizes), 14)

    def test_readiness_score_svgs_embed_dataset_summary(self):
        expected = [
            "user-story-readiness-scores.svg",
            "user-story-readiness-scores-mobile.svg",
            "user-story-readiness-scores.es.svg",
            "user-story-readiness-scores-mobile.es.svg",
        ]
        with (ROOT / "dataset/public-user-stories.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        summary = score_summary(rows)
        self.assertEqual(summary["median"], 6)
        self.assertEqual(summary["passing"], 5)
        self.assertEqual(summary["maximum"], 9)
        for name in expected:
            with self.subTest(name=name):
                path = ROOT / "out" / name
                self.assertTrue(path.exists())
                text = path.read_text(encoding="utf-8")
                self.assertIn("<svg", text)
                self.assertNotRegex(text, r"&[a-zA-Z]+;")
                is_spanish = name.endswith(".es.svg")
                self.assertIn("5 de 40" if is_spanish else "5 of 40", text)
                self.assertIn('width="430"' if "mobile" in name else 'width="1120"', text)
                self.assertIn('height="720"' if "mobile" in name else 'height="600"', text)
                font_sizes = [int(size) for size in re.findall(r'font-size="(\d+)"', text)]
                self.assertGreaterEqual(min(font_sizes), 14)
                self.assertEqual(text.count('fill="#2563eb"'), 5)


if __name__ == "__main__":
    unittest.main()
