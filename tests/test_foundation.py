"""Foundation tests for Carapace Phase 1."""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout

from carapace import __version__
from carapace.__main__ import main
from carapace.executor import Executor
from carapace.repl import DEFAULT_PROMPT, run_repl
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class _FakeTTY(io.StringIO):
    """In-memory stream that reports itself as an interactive TTY."""

    def isatty(self) -> bool:
        """Return True to simulate a terminal."""
        return True


class TestFoundation(unittest.TestCase):
    """Tests for CLI entry point, version flag, and EOF loop."""

    def test_version_flag_prints_version_and_exits_zero(self) -> None:
        """Verify --version outputs package version and exits with code 0."""
        buf = io.StringIO()
        with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertEqual(buf.getvalue().strip(), f"carapace {__version__}")

    def test_repl_exits_zero_on_immediate_eof(self) -> None:
        """Verify run_repl returns 0 immediately when stdin hits EOF."""
        stdin = io.StringIO("")
        stdout = io.StringIO()
        code = run_repl(stdin=stdin, stdout=stdout)
        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), "")

    def test_repl_reads_lines_until_eof(self) -> None:
        """Verify run_repl consumes multiple lines and exits cleanly on EOF."""
        with Sandbox() as sb:
            exe = Executor(ShellState(env=sb.env), stderr=io.StringIO())
            stdin = io.StringIO("true\ntrue\n")
            stdout = io.StringIO()
            code = run_repl(stdin=stdin, stdout=stdout, executor=exe)
            self.assertEqual(code, 0)

    def test_repl_interactive_tty_writes_prompt_and_newline(self) -> None:
        """Verify interactive TTY mode prints prompt and trailing newline on Ctrl-D."""
        with Sandbox() as sb:
            exe = Executor(ShellState(env=sb.env), stderr=io.StringIO())
            stdin = _FakeTTY("true\n")
            stdout = io.StringIO()
            code = run_repl(stdin=stdin, stdout=stdout, executor=exe)
            self.assertEqual(code, 0)
            self.assertEqual(stdout.getvalue(), f"{DEFAULT_PROMPT}{DEFAULT_PROMPT}\n")

    def test_repl_executes_command_and_recovers_from_syntax_error(self) -> None:
        """Verify sandboxed carapace runs commands via stdin and recovers from syntax errors."""
        with Sandbox() as sb:
            marker = sb.work / "created_by_repl.txt"
            res = sb.run_carapace(stdin_data=f"echo 'unclosed\ntouch {marker.name}\n")
            self.assertEqual(res.returncode, 0)
            self.assertIn("syntax error", res.stderr)
            self.assertTrue(marker.exists())


if __name__ == "__main__":
    unittest.main()
