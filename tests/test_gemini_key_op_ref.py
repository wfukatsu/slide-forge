from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import images  # noqa: E402

REF = "op://API Key/Gemini API Key/credential"


class GeminiKeyOpRefTest(unittest.TestCase):
    """$GEMINI_API_KEY_OP_REF reads the key through `op read`, or stops."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # A key file that must never be used once a reference is set.
        Path(self.tmp.name, "gemini_api_key").write_text("file-key\n")
        env = patch.dict("os.environ", {"GSLIDES_CONFIG_DIR": self.tmp.name,
                                        "GEMINI_API_KEY": "",
                                        "GOOGLE_API_KEY": "",
                                        "GEMINI_API_KEY_OP_REF": REF,
                                        "GEMINI_API_KEY_OP_CMD": ""})
        env.start()
        self.addCleanup(env.stop)

    def _command(self, body: str) -> str:
        path = Path(self.tmp.name, "fake-op")
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return str(path)

    def test_the_reference_is_read_with_the_named_command(self):
        cmd = self._command('[ "$1" = read ] && [ "$2" = "%s" ] '
                            '&& echo op-key\n' % REF)
        with patch.dict("os.environ", {"GEMINI_API_KEY_OP_CMD": cmd}):
            self.assertEqual(images._api_key(), "op-key")

    def test_a_failed_read_stops_and_the_key_file_is_not_used(self):
        cmd = self._command("echo 'not signed in' >&2\nexit 1\n")
        with patch.dict("os.environ", {"GEMINI_API_KEY_OP_CMD": cmd}):
            with self.assertRaises(images.ImageGenerationError) as ctx:
                images._api_key()
        self.assertIn("not signed in", str(ctx.exception))

    def test_a_missing_command_stops_too(self):
        missing = os.path.join(self.tmp.name, "no-such-op")
        with patch.dict("os.environ", {"GEMINI_API_KEY_OP_CMD": missing}):
            with self.assertRaises(images.ImageGenerationError):
                images._api_key()

    def test_an_exported_key_still_wins(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "env-key"}):
            self.assertEqual(images._api_key(), "env-key")

    def test_without_a_reference_the_key_file_is_used_as_before(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY_OP_REF": ""}):
            self.assertEqual(images._api_key(), "file-key")


if __name__ == "__main__":
    unittest.main()
