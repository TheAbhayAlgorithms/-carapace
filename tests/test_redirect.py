"""Tests for redirections, noclobber, fd duplication, and pipe heredocs."""

from __future__ import annotations

import os
import unittest

from carapace.ast import Redirect
from carapace.redirect import RedirectError, SavedFds, apply_redirects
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


if __name__ == "__main__":
    unittest.main()
