"""Tests for running Carapace script files with positional arguments in Sandbox."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestScriptingCLI(unittest.TestCase):
    """Sandbox tests for carapace <script> [args...] CLI execution."""

    def test_run_script_file_with_positional_args_and_traps(self) -> None:
        """Verify script file receives $0, $1..$#, runs control flow, and fires EXIT trap."""
        with Sandbox() as sb:
            script = sb.work / "demo.sh"
            script.write_text(
                (
                    "trap 'echo cleaned_up' EXIT\n"
                    "echo prog:$0 count:$#\n"
                    "for arg; do\n"
                    "  echo arg:$arg\n"
                    "done\n"
                    "exit 5\n"
                ),
                encoding="utf-8",
            )
            res = sb.run_carapace(["demo.sh", "alpha", "--beta", "gamma"])
            self.assertEqual(res.returncode, 5)
            self.assertEqual(
                res.stdout,
                "prog:demo.sh count:3\narg:alpha\narg:--beta\narg:gamma\ncleaned_up\n",
            )

    def test_missing_script_file_returns_127(self) -> None:
        """Verify nonexistent script file prints error and exits 127."""
        with Sandbox() as sb:
            res = sb.run_carapace(["does_not_exist.sh"])
            self.assertEqual(res.returncode, 127)
            self.assertIn("does_not_exist.sh", res.stderr)


if __name__ == "__main__":
    unittest.main()
