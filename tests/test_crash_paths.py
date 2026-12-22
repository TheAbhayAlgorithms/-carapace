"""Crash-path and failure-mode tests for Carapace."""

from __future__ import annotations

import os
import unittest

from tests.sandbox import Sandbox


class TestCrashPaths(unittest.TestCase):
    """Verify Carapace handles OS/FS/syntax errors cleanly without tracebacks."""

    def test_enoent_eacces_eisdir_and_bad_redirects(self) -> None:
        """Verify missing commands, non-executable files, directories, and bad FDs fail cleanly."""
        with Sandbox() as sb:
            noexec = sb.work / "plain.txt"
            noexec.write_text("hi", encoding="utf-8")
            os.chmod(noexec, 0o600)
            subdir = sb.work / "adir"
            subdir.mkdir()

            res = sb.run_carapace(
                stdin_data=(
                    "./missing_bin; echo e1:$?\n"
                    "./plain.txt; echo e2:$?\n"
                    "./adir; echo e3:$?\n"
                    "cat < missing_input.txt; echo e4:$?\n"
                    "echo hi 9>&99; echo e5:$?\n"
                    "echo $((1 / 0)); echo e6:$?\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertNotIn("Traceback", res.stderr)
            self.assertEqual(res.stdout, "e1:127\ne2:126\ne3:126\ne4:1\ne5:1\ne6:1\n")

    def test_unterminated_heredoc_at_eof_returns_syntax_error(self) -> None:
        """Verify unclosed here-document at EOF reports syntax error 2 cleanly."""
        with Sandbox() as sb:
            res = sb.run_carapace(stdin_data="cat <<EOF\nunfinished\n")
            self.assertEqual(res.returncode, 2)
            self.assertNotIn("Traceback", res.stderr)
            self.assertIn("syntax error", res.stderr)


if __name__ == "__main__":
    unittest.main()
