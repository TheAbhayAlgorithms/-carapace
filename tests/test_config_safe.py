"""Tests for Carapace rc file config loading and --safe mode guards."""

from __future__ import annotations

import io
import os
import unittest

from carapace.config import load_rc_file
from carapace.executor import Executor
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestConfigAndSafeMode(unittest.TestCase):
    """Sandbox tests for ~/.carapacerc loading and --safe guards."""

    def test_load_rc_file_applies_aliases_and_options_when_safe(self) -> None:
        """Verify 0600 ~/.carapacerc loads aliases, variables, and set options."""
        with Sandbox() as sb:
            rc_path = sb.home / ".carapacerc"
            rc_path.write_text(
                "alias ll='echo listed'\nset -f\nRC_LOADED=yes\n",
                encoding="utf-8",
            )
            os.chmod(rc_path, 0o600)

            err = io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stderr=err)
            loaded = load_rc_file(ex, stderr=err)

            self.assertTrue(loaded)
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(ex.state.aliases.get("ll"), "echo listed")
            self.assertIn("f", ex.state.options)
            self.assertEqual(ex.state.get("RC_LOADED"), "yes")

    def test_load_rc_file_rejects_world_writable_rc(self) -> None:
        """Verify 0666 ~/.carapacerc is skipped with a sanitized warning."""
        with Sandbox() as sb:
            rc_path = sb.home / ".carapacerc"
            rc_path.write_text("RC_PWNED=yes\n", encoding="utf-8")
            os.chmod(rc_path, 0o666)

            err = io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stderr=err)
            loaded = load_rc_file(ex, stderr=err)

            self.assertFalse(loaded)
            self.assertIsNone(ex.state.get("RC_PWNED"))
            self.assertIn("writable by group or others", err.getvalue())

    def test_safe_mode_guards_noclobber_destructive_and_dash_wildcard(self) -> None:
        """Verify --safe enforces noclobber, destructive confirmation, and dash warnings."""
        with Sandbox() as sb:
            existing = sb.work / "keep.txt"
            existing.write_text("original", encoding="utf-8")
            (sb.work / "-rf").write_text("dashfile", encoding="utf-8")

            res_clobber = sb.run_carapace(["--safe"], stdin_data="echo new > keep.txt\n")
            self.assertIn("noclobber", res_clobber.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), "original")

            res_dash = sb.run_carapace(["--safe"], stdin_data="echo *\n")
            self.assertEqual(res_dash.returncode, 0)
            self.assertIn("dash-leading name(s)", res_dash.stderr)

            cmd_str = " ".join(["rm", "--recursive", "."]) + "\nn\n"
            res_abort = sb.run_carapace(["--safe"], stdin_data=cmd_str)
            self.assertEqual(res_abort.returncode, 1)
            self.assertIn("aborted destructive command", res_abort.stderr)
            self.assertTrue(existing.exists())


if __name__ == "__main__":
    unittest.main()
