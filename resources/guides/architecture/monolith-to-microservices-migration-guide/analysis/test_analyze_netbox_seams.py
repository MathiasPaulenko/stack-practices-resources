import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze_netbox_seams import imported_layer, imported_layer_group, production_python, summarize_edge_layers


class ProductionPythonTests(unittest.TestCase):
    def test_tests_py_is_not_a_production_edge_source(self):
        self.assertFalse(production_python(Path("netbox/account/tests.py")))

    def test_prefixed_test_file_is_not_a_production_edge_source(self):
        self.assertFalse(production_python(Path("netbox/dcim/test_cables.py")))

    def test_model_file_remains_a_production_edge_source(self):
        self.assertTrue(production_python(Path("netbox/dcim/models/cables.py")))


class ImportedLayerTests(unittest.TestCase):
    def test_imported_layer_uses_first_package_below_the_module(self):
        self.assertEqual(imported_layer("dcim.api.serializers_.cables"), "api")
        self.assertEqual(imported_layer("tenancy.ui.panels"), "ui")
        self.assertEqual(imported_layer("ipam.models"), "models")
        self.assertEqual(imported_layer("circuits"), "root")

    def test_imported_layer_group_maps_layers_to_migration_surfaces(self):
        self.assertEqual(imported_layer_group("dcim.models"), "model")
        self.assertEqual(imported_layer_group("dcim.api.serializers_.cables"), "api/graphql")
        self.assertEqual(imported_layer_group("tenancy.graphql.types"), "api/graphql")
        self.assertEqual(imported_layer_group("tenancy.ui.panels"), "form/filter/ui")
        self.assertEqual(imported_layer_group("ipam.filtersets"), "form/filter/ui")
        self.assertEqual(imported_layer_group("ipam.choices"), "other")


class EdgeLayerSummaryTests(unittest.TestCase):
    def test_summary_counts_edge_touchpoints_for_both_sides(self):
        edges = [
            {"source_module": "circuits", "target_module": "dcim", "import_module": "dcim.models"},
            {"source_module": "ipam", "target_module": "circuits", "import_module": "circuits.graphql.types"},
        ]

        rows = summarize_edge_layers(edges)
        counts = {
            (row["module"], row["direction"], row["target_layer"]): row["edge_touchpoints"]
            for row in rows
        }

        self.assertEqual(counts[("circuits", "outgoing", "models")], 1)
        self.assertEqual(counts[("dcim", "incoming", "models")], 1)
        self.assertEqual(counts[("ipam", "outgoing", "graphql")], 1)
        self.assertEqual(counts[("circuits", "incoming", "graphql")], 1)
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row["edge_touchpoints"] == 1 for row in rows))


if __name__ == "__main__":
    unittest.main()
