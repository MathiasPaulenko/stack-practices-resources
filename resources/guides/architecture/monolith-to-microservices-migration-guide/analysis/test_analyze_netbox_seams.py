import ast
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze_netbox_seams import (
    import_nodes,
    imported_layer,
    imported_layer_group,
    production_python,
    summarize_edge_layers,
)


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
        self.assertEqual(imported_layer_group("dcim.base_filtersets"), "form/filter/ui")
        self.assertEqual(imported_layer_group("users.filterset_mixins"), "form/filter/ui")
        self.assertEqual(imported_layer_group("ipam.formfields"), "form/filter/ui")
        self.assertEqual(imported_layer_group("core.object_actions"), "form/filter/ui")
        self.assertEqual(imported_layer_group("ipam.choices"), "other")


class ImportNodesTests(unittest.TestCase):
    def test_from_root_import_of_submodule_uses_the_submodule_surface(self):
        cache = Path(__file__).resolve().parent.parent / ".cache"
        cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            netbox_root = Path(tmp) / "netbox"
            (netbox_root / "users" / "forms").mkdir(parents=True)
            (netbox_root / "account").mkdir(parents=True)
            source = netbox_root / "account" / "views.py"
            source.write_text("from users import forms", encoding="utf-8")

            tree = ast.parse(source.read_text(encoding="utf-8"))

            self.assertEqual(list(import_nodes(tree, source, netbox_root)), [(1, "users.forms")])

    def test_model_class_import_does_not_match_a_lowercase_module_on_windows(self):
        cache = Path(__file__).resolve().parent.parent / ".cache"
        cache.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            netbox_root = Path(tmp) / "netbox"
            (netbox_root / "vpn" / "models").mkdir(parents=True)
            (netbox_root / "vpn" / "models" / "l2vpn.py").write_text("", encoding="utf-8")
            (netbox_root / "dcim").mkdir(parents=True)
            source = netbox_root / "dcim" / "filtersets.py"
            source.write_text("from vpn.models import L2VPN", encoding="utf-8")

            tree = ast.parse(source.read_text(encoding="utf-8"))

            self.assertEqual(list(import_nodes(tree, source, netbox_root)), [(1, "vpn.models")])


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
