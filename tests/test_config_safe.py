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


if __name__ == "__main__":
    unittest.main()
