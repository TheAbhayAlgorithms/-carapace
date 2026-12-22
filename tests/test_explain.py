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

    def test_explain_prints_ast_and_catches_parse_error(self) -> None:
        """Verify --explain includes AST: section and reports ParseError with exit 2."""
        output = explain_command("if true; then echo ok | cat; fi")
        self.assertIn("AST:", output)
        self.assertIn("IfClause", output)
        self.assertIn("Pipeline (2 cmd(s))", output)

        with Sandbox() as sb:
            res = sb.run_carapace(["--explain", "if true; then echo"])
            self.assertEqual(res.returncode, 2)
            self.assertIn("syntax error", res.stderr)

    def test_explain_prints_expansions_without_running_command_sub(self) -> None:
        """Verify --explain previews arithmetic/brace expansions without executing $(...)."""
        with Sandbox() as sb:
            marker = sb.work / "never_created"
            res = sb.run_carapace(
                ["--explain", f"echo $((1 + 2)) {{a,b}} $(touch {marker.name})"]
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("Expansions:", res.stdout)
            self.assertIn("'3'", res.stdout)
            self.assertIn("'a', 'b'", res.stdout)
            self.assertFalse(marker.exists())

    def test_explain_shows_background_and_foreground_job_control(self) -> None:
        """Verify --explain summarizes foreground vs background (&) items."""
        with Sandbox() as sb:
            res = sb.run_carapace(["--explain", "sleep 1 & echo hi"])
            self.assertEqual(res.returncode, 0)
            self.assertIn("Job control:", res.stdout)
            self.assertIn("Item[0]: background (new pgid, updates $!)", res.stdout)
            self.assertIn("Item[1]: foreground", res.stdout)

    def test_explain_reports_history_privacy_policy(self) -> None:
        """Verify --explain reports whether a command would be recorded or ignored in history."""
        with Sandbox() as sb:
            rec = sb.run_carapace(["--explain", "echo normal"])
            self.assertEqual(rec.returncode, 0)
            self.assertIn("recorded (0600 history)", rec.stdout)

            ign = sb.run_carapace(["--explain", " export TOKEN=abc"])
            self.assertEqual(ign.returncode, 0)
            self.assertIn("ignored (leading space, blank, or secret pattern)", ign.stdout)

    def test_explain_reports_safe_mode_checks(self) -> None:
        """Verify --safe --explain highlights noclobber and destructive guards."""
        with Sandbox() as sb:
            cmd = " ".join(["rm", "--recursive", "*"]) + "; echo hi > out.txt"
            res = sb.run_carapace(["--safe", "--explain", cmd])
            self.assertEqual(res.returncode, 0)
            self.assertIn("Safety checks:", res.stdout)
            self.assertIn("destructive guard:", res.stdout)
            self.assertIn("noclobber:", res.stdout)


if __name__ == "__main__":
    unittest.main()
