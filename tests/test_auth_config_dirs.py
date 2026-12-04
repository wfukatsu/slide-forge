from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import _auth  # noqa: E402
import images  # noqa: E402


class ConfigDirsTest(unittest.TestCase):
    """$GSLIDES_CONFIG_DIR takes one directory per service, joined like PATH."""

    def setUp(self) -> None:
        self.google = tempfile.TemporaryDirectory()
        self.gemini = tempfile.TemporaryDirectory()
        self.addCleanup(self.google.cleanup)
        self.addCleanup(self.gemini.cleanup)
        Path(self.google.name, "credentials.json").write_text("{}")
        Path(self.gemini.name, "gemini_api_key").write_text("test-key\n")
        joined = os.pathsep.join([self.google.name, self.gemini.name])
        env = patch.dict("os.environ", {"GSLIDES_CONFIG_DIR": joined,
                                        "GEMINI_API_KEY": "",
                                        "GOOGLE_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_each_directory_is_searched_in_order_before_the_repo(self):
        dirs = _auth.config_dirs()
        self.assertEqual(dirs[:2], [self.google.name, self.gemini.name])
        self.assertEqual(dirs[2], os.path.join(_auth.SKILL_DIR, "config"))

    def test_files_are_found_in_their_own_service_directory(self):
        self.assertEqual(_auth._find("credentials.json"),
                         os.path.join(self.google.name, "credentials.json"))
        self.assertEqual(images._api_key(), "test-key")

    def test_a_single_directory_still_works(self):
        with patch.dict("os.environ", {"GSLIDES_CONFIG_DIR": self.google.name}):
            self.assertEqual(_auth.config_dirs()[0], self.google.name)


if __name__ == "__main__":
    unittest.main()
