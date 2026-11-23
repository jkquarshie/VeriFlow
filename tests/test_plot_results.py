"""
Tests for VeriFlow plot_results.py figure generation.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestPlotResults(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

        # Sample ground_truth.json
        self.sample_gt = {
            "metrics": {
                "b_ols": {"value": 0.155, "std_err": 0.015, "ci_lower": 0.125, "ci_upper": 0.185},
                "b_fe": {"value": 0.085, "std_err": 0.012, "ci_lower": 0.061, "ci_upper": 0.109},
                "b_re": {"value": 0.112, "std_err": 0.014, "ci_lower": 0.084, "ci_upper": 0.140},
                "n_obs": {"value": 4360},
                "n_clust": {"value": 545}
            }
        }
        self.gt_file = self.tmp_path / "ground_truth.json"
        self.gt_file.write_text(json.dumps(self.sample_gt))

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_ground_truth_structure(self):
        data = json.loads(self.gt_file.read_text())
        self.assertIn("metrics", data)
        self.assertIn("b_ols", data["metrics"])
        self.assertEqual(data["metrics"]["b_ols"]["value"], 0.155)


if __name__ == "__main__":
    unittest.main()
