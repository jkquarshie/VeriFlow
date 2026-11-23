"""
Tests for VeriFlow CLI and wrapper security validation.
"""

import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestVFWrapper(unittest.TestCase):
    def test_vf_help_runs(self):
        res = subprocess.run(
            ["./vf"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("Allowed commands", res.stdout)

    def test_vf_blocks_injection(self):
        res = subprocess.run(
            ["./vf", "clean && rm -rf /"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("disallowed", res.stdout.lower())

    def test_vf_rejects_unknown_command(self):
        res = subprocess.run(
            ["./vf", "nonexistent_target_12345"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("disallowed", res.stdout.lower())


if __name__ == "__main__":
    unittest.main()
