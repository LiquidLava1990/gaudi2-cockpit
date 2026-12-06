"""Safety tests for cockpit-v12: no terminal control characters from command output,
and the ipmitool SDR cache lives in a private, trusted file. Linux only (the dashboard
imports termios and tty)."""

import importlib.machinery
import importlib.util
import os
import stat
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cockpit-v12"


def load_cockpit():
    loader = importlib.machinery.SourceFileLoader("cockpit_v12", str(SCRIPT))
    spec = importlib.util.spec_from_loader("cockpit_v12", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


cockpit = load_cockpit()


class RunStripsControlCharacters(unittest.TestCase):
    def test_escape_sequences_are_removed_but_lines_survive(self) -> None:
        hostile = "printf 'ok\\033]0;pwned\\007\\n\\033[2Jnext\\tcol\\n'"
        out = cockpit.run(["sh", "-c", hostile])
        self.assertNotIn("\x1b", out)
        self.assertNotIn("\x07", out)
        self.assertEqual(out.splitlines(), ["ok?]0;pwned?", "?[2Jnext\tcol"])

    def test_c1_control_characters_are_removed(self) -> None:
        self.assertEqual(cockpit.strip_control_characters("a\u009b31mb"), "a?31mb")


class SdrCacheIsPrivate(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_cache_directory_is_created_owner_only(self) -> None:
        path = cockpit.sdr_cache_path(base_dir=self.tmp.name)
        mode = stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode)
        self.assertEqual(mode, 0o700)
        self.assertFalse(path.startswith("/tmp/cockpit-v12"))

    def test_symlinked_cache_file_is_rejected(self) -> None:
        target = Path(self.tmp.name) / "elsewhere"
        target.write_bytes(b"x")
        link = Path(self.tmp.name) / "cache.sdr"
        link.symlink_to(target)
        self.assertFalse(cockpit.is_trusted_cache_file(str(link)))

    def test_world_writable_cache_file_is_rejected(self) -> None:
        cache = Path(self.tmp.name) / "cache.sdr"
        cache.write_bytes(b"x")
        cache.chmod(0o666)
        self.assertFalse(cockpit.is_trusted_cache_file(str(cache)))

    def test_private_cache_file_is_trusted(self) -> None:
        cache = Path(self.tmp.name) / "cache.sdr"
        cache.write_bytes(b"x")
        cache.chmod(0o600)
        self.assertTrue(cockpit.is_trusted_cache_file(str(cache)))

    def test_empty_or_missing_cache_file_is_not_trusted(self) -> None:
        self.assertFalse(cockpit.is_trusted_cache_file(str(Path(self.tmp.name) / "missing")))
        empty = Path(self.tmp.name) / "empty.sdr"
        empty.write_bytes(b"")
        self.assertFalse(cockpit.is_trusted_cache_file(str(empty)))


if __name__ == "__main__":
    unittest.main()
