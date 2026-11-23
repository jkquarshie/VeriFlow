"""
Tests for VeriFlow doctor.py pre-flight diagnostics and engine detection.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.python import doctor


class TestDoctor(unittest.TestCase):
    def test_check_python_version(self):
        status, name, msg = doctor.check_python_version()
        self.assertEqual(status, "PASS")
        self.assertIn("Python 3", name)

    def test_check_directories(self):
        status, name, msg = doctor.check_directories()
        self.assertEqual(status, "PASS")
        self.assertIn("Repository Directories", name)

    def test_engine_selection_stata_preference(self):
        checks = [
            ("PASS", "Stata Binary (stata-mp)", "/usr/local/bin/stata-mp"),
            ("PASS", "Rscript Binary", "/usr/bin/Rscript"),
        ]
        test_engine_file = REPO_ROOT / ".test_engine"
        with patch.object(doctor, "Path", wraps=doctor.Path) as mock_path:
            with patch("src.python.doctor._append_handlog"):
                doctor.write_default_engine(checks)
        engine = (REPO_ROOT / ".engine").read_text().strip()
        self.assertEqual(engine, "stata")

    def test_engine_selection_r_fallback(self):
        checks = [
            ("WARN", "Stata Binary", "Not found on PATH"),
            ("PASS", "Rscript Binary", "/usr/bin/Rscript"),
        ]
        doctor.write_default_engine(checks)
        engine = (REPO_ROOT / ".engine").read_text().strip()
        self.assertEqual(engine, "r")

    def test_engine_selection_python_fallback(self):
        checks = [
            ("WARN", "Stata Binary", "Not found on PATH"),
            ("WARN", "Rscript Binary", "Not found on PATH"),
        ]
        doctor.write_default_engine(checks)
        engine = (REPO_ROOT / ".engine").read_text().strip()
        self.assertEqual(engine, "python")

    def test_load_env_parsing(self):
        tmp_env = REPO_ROOT / ".test_env_tmp"
        try:
            tmp_env.write_text("TEST_KEY=secret_value\n# Comment\nANOTHER_KEY=\"quoted\"\n")
            loaded = doctor.load_env(tmp_env)
            self.assertEqual(loaded.get("TEST_KEY"), "secret_value")
            self.assertEqual(loaded.get("ANOTHER_KEY"), "quoted")
        finally:
            if tmp_env.exists():
                tmp_env.unlink()


if __name__ == "__main__":
    unittest.main()
