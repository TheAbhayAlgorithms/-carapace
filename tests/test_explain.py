"""Tests for --explain token output inside the sandbox."""

from __future__ import annotations

import unittest

from carapace.explain import explain_command
from tests.sandbox import Sandbox


class TestExplainTokens(unittest.TestCase):
    """Verify --explain prints sanitized tokens without executing commands."""

    def test_explain_cli_prints_tokens_in_sandbox(self) -> None:
        """Verify --explain outputs token table and exits 0 without running commands."""
        with Sandbox() as sb:
            marker = sb.work / "should_not_exist"
            res = sb.run_carapace(["--explain", f"touch {marker.name} | cat"])
            self.assertEqual(res.returncode, 0)
            self.assertIn("Tokens:", res.stdout)
            self.assertIn("WORD", res.stdout)
            self.assertIn("OPERATOR", res.stdout)
            self.assertFalse(marker.exists())

    def test_explain_sanitizes_control_characters_in_tokens(self) -> None:
        """Verify --explain escapes ANSI sequences inside token values."""
        output = explain_command("echo bad\x1b[31mname")
        self.assertNotIn("\x1b", output)
        self.assertIn(r"\x1b", output)

    def test_explain_cli_reports_lexer_error_with_exit_two(self) -> None:
        """Verify --explain reports unterminated quotes on stderr with exit code 2."""
        with Sandbox() as sb:
            res = sb.run_carapace(["--explain", "echo 'unterminated"])
            self.assertEqual(res.returncode, 2)
            self.assertIn("syntax error", res.stderr)


if __name__ == "__main__":
    unittest.main()
