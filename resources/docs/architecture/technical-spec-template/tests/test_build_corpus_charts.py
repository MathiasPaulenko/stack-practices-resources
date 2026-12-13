import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import build_corpus_charts as charts


class CorpusChartTest(unittest.TestCase):
    def test_frequencies_count_substantive_rows(self):
        rows = charts.load_corpus(Path("corpus/corpus.csv"))
        frequencies = charts.frequencies(rows)
        self.assertEqual(len(rows), 11)
        self.assertEqual(frequencies["alternatives"], (9, 82))
        self.assertEqual(frequencies["requirement_ids"], (0, 0))

    def test_chart_svg_includes_scope_caveat(self):
        rows = charts.load_corpus(Path("corpus/corpus.csv"))
        svg = charts.render_chart(rows, lang="en", mobile=False)
        self.assertIn("11 public design docs/RFCs", svg)
        self.assertIn("not an industry-wide estimate", svg)
        self.assertIn("Requirement IDs", svg)

    def test_spanish_chart_is_localized(self):
        rows = charts.load_corpus(Path("corpus/corpus.csv"))
        svg = charts.render_chart(rows, lang="es", mobile=True)
        self.assertIn("11 documentos de diseño/RFC públicos", svg)
        self.assertIn("IDs de requisitos", svg)


if __name__ == "__main__":
    unittest.main()
