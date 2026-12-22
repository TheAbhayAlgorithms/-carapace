"""Tests for Carapace EXIT, ERR, and signal traps."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestScriptingTraps(unittest.TestCase):
    """Sandbox tests for trap execution on EXIT, ERR, and signals."""

    def test_exit_and_err_traps(self) -> None:
        """Verify EXIT trap runs on exit/EOF and ERR trap runs on command failure."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "trap 'echo err_caught' ERR\n"
                    "trap 'echo bye_exit' EXIT\n"
                    "false\n"
                    "exit 3\n"
                )
            )
            self.assertEqual(res.returncode, 3)
            self.assertEqual(res.stdout, "err_caught\nbye_exit\n")

    def test_signal_trap_usr1(self) -> None:
        """Verify trap handles SIGUSR1 delivered via kill -USR1 $$."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "trap 'echo got_usr1' USR1\n"
                    "kill -USR1 $$\n"
                    "echo after\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "got_usr1\nafter\n")


if __name__ == "__main__":
    unittest.main()
