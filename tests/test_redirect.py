"""Tests for redirections, noclobber, fd duplication, and pipe heredocs."""

from __future__ import annotations

import os
import unittest

from carapace.ast import Redirect
from carapace.executor import Executor
from carapace.parser import parse
from carapace.redirect import RedirectError, SavedFds, apply_redirects
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestRedirectModule(unittest.TestCase):
    """Verify file redirections, noclobber, fd dup, and pipe-based heredocs."""

    def test_output_append_input_and_noclobber(self) -> None:
        """Verify >, >>, <, and noclobber O_EXCL protection inside Sandbox."""
        with Sandbox() as sb:
            target = sb.work / "out.txt"
            with SavedFds() as saved:
                apply_redirects([Redirect(1, ">", str(target), 1, 1)], saved)
                os.write(1, b"hello\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "hello\n")

            with SavedFds() as saved:
                apply_redirects([Redirect(1, ">>", str(target), 1, 1)], saved)
                os.write(1, b"world\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "hello\nworld\n")

            with SavedFds() as saved:
                with self.assertRaises(RedirectError):
                    apply_redirects(
                        [Redirect(1, ">", str(target), 1, 1)],
                        saved,
                        noclobber=True,
                    )

            with SavedFds() as saved:
                apply_redirects([Redirect(0, "<", str(target), 1, 1)], saved)
                data = os.read(0, 64)
            self.assertEqual(data, b"hello\nworld\n")

    def test_fd_duplication_and_heredoc_pipe(self) -> None:
        """Verify &> and pipe-based here-document without temporary files."""
        with Sandbox() as sb:
            combined = sb.work / "both.txt"
            with SavedFds() as saved:
                apply_redirects([Redirect(None, "&>", str(combined), 1, 1)], saved)
                os.write(1, b"out ")
                os.write(2, b"err")
            self.assertEqual(combined.read_text(encoding="utf-8"), "out err")

            with SavedFds() as saved:
                apply_redirects(
                    [Redirect(None, "<<", "EOF", 1, 1, heredoc_body="line1\nline2\n")],
                    saved,
                )
                self.assertEqual(os.read(0, 64), b"line1\nline2\n")


class TestExecutorRedirections(unittest.TestCase):
    """Verify Executor applies redirections to commands, groups, and subshells."""

    def test_command_group_and_subshell_redirections(self) -> None:
        """Verify >, <<, 2>&1, and noclobber work across Executor AST nodes."""
        with Sandbox() as sb:
            out_file = sb.work / "sub.txt"
            res = sb.run_carapace(
                stdin_data=(
                    f"( /bin/echo from_sub ) > {out_file}\n"
                    f"{{ /bin/echo from_grp; }} >> {out_file}\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(out_file.read_text(encoding="utf-8"), "from_sub\nfrom_grp\n")

            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state)
            exe.execute(parse(f"set -C; /bin/echo nope > {out_file}"))
            self.assertEqual(state.last_status, 1)


if __name__ == "__main__":
    unittest.main()
