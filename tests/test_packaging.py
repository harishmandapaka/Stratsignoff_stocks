"""Unit tests of the package settings in pyproject.toml.

setuptools 77 and later read the license as an SPDX expression (PEP 639). They give a deprecation
warning for the old license table and for license classifiers.
"""
import re
import unittest
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 has no tomllib
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"


@unittest.skipIf(tomllib is None, "tomllib is in Python 3.11 and later")
class PackageSettingsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))

    def test_license_is_an_spdx_expression(self):
        self.assertEqual(self.settings["project"]["license"], "MIT")
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_no_license_classifier(self):
        classifiers = self.settings["project"]["classifiers"]
        self.assertEqual([c for c in classifiers if c.startswith("License ::")], [])

    def test_build_needs_setuptools_77_or_later(self):
        requires = [r.replace(" ", "") for r in self.settings["build-system"]["requires"] if r.startswith("setuptools")]
        self.assertEqual(len(requires), 1)
        match = re.fullmatch(r"setuptools>=(\d+)(\.\d+)*", requires[0])
        self.assertIsNotNone(match, requires[0])
        self.assertGreaterEqual(int(match.group(1)), 77)


if __name__ == "__main__":
    unittest.main()
