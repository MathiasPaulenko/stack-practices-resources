import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ACTIVE_OUTPUT = "header: Alicia\nprofile: Alicia <alice@example.com>"
PASSIVE_OUTPUT = (
    "controller.update\n"
    "model.change: Alicia\n"
    "controller.render\n"
    "view.render: Alicia <alice@example.com>"
)
ACTIVE_FLOW_OUTPUT = (
    "controller.update\n"
    "model.change: Alicia\n"
    "model.notify: 2 subscribers\n"
    "header.render: Alicia\n"
    "profile.render: Alicia <alice@example.com>"
)
FLOOD_OUTPUT = (
    "mode,updates,notifications,render_count\n"
    "naive,1000,1000,1000\n"
    "batched,1000,1000,1"
)
BURST_OUTPUT = (
    "mode,bursts,updates,notifications,render_count\n"
    "naive,1,1000,1000,1000\n"
    "batched,1,1000,1000,1\n"
    "naive,10,1000,1000,1000\n"
    "batched,10,1000,1000,10\n"
    "naive,100,1000,1000,1000\n"
    "batched,100,1000,1000,100\n"
    "naive,1000,1000,1000,1000\n"
    "batched,1000,1000,1000,1000"
)
LAYER_OUTPUT = (
    "before web: alice@example.com\n"
    "before cli: ALICE@EXAMPLE.COM\n"
    "after web: alice@example.com\n"
    "after cli: alice@example.com"
)


def run_command(args):
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if result.returncode != 0:
        raise AssertionError(
            f"command failed: {' '.join(map(str, args))}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


class CompanionTests(unittest.TestCase):
    def test_python_active_mvc(self):
        output = run_command([sys.executable, "mvc.py"])
        self.assertEqual(output, ACTIVE_OUTPUT)

    def test_node_active_mvc(self):
        output = run_command(["node", "mvc.js"])
        self.assertEqual(output, ACTIVE_OUTPUT)

    def test_java_active_mvc(self):
        with tempfile.TemporaryDirectory() as tmp:
            compile_result = subprocess.run(
                ["javac", "-d", tmp, str(ROOT / "UserMvc.java")],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
            output = run_command(["java", "-cp", tmp, "UserMvc"])
        self.assertEqual(output, ACTIVE_OUTPUT)

    def test_passive_flow(self):
        output = run_command([sys.executable, "experiments/passive_web_flow.py"])
        self.assertEqual(output, PASSIVE_OUTPUT)

    def test_active_flow(self):
        output = run_command(["node", "experiments/active_flow.js"])
        self.assertEqual(output, ACTIVE_FLOW_OUTPUT)

    def test_notification_flood(self):
        output = run_command(["node", "experiments/notification_flood.js"])
        self.assertEqual(output, FLOOD_OUTPUT)

    def test_burst_scaling_matrix(self):
        output = run_command(["node", "experiments/burst_scaling.js"])
        self.assertEqual(output, BURST_OUTPUT)

    def test_burst_scaling_degenerates_to_naive(self):
        output = run_command(
            ["node", "experiments/burst_scaling.js", "--updates", "50", "--bursts", "50"]
        )
        self.assertEqual(
            output,
            "mode,bursts,updates,notifications,render_count\n"
            "naive,50,50,50,50\n"
            "batched,50,50,50,50",
        )

    def test_flood_visual_smoke(self):
        output = run_command(
            [
                "node",
                "experiments/flood_visual.js",
                "--updates",
                "12",
                "--bursts",
                "3",
                "--inner-pace",
                "0",
                "--burst-pause",
                "0",
            ]
        )
        self.assertIn("done: 12 notifications -> naive 12 renders, batched 3", output)

    def test_layer_placement(self):
        output = run_command([sys.executable, "layer_placement.py"])
        self.assertEqual(output, LAYER_OUTPUT)


if __name__ == "__main__":
    unittest.main()
