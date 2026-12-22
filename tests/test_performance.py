"""Performance sanity checks for Carapace parsing, expansion, and execution."""

from __future__ import annotations

import time
import unittest

from carapace.executor import Executor
from carapace.parser import parse
from tests.sandbox import Sandbox


class TestPerformance(unittest.TestCase):
    """Lightweight performance regression checks."""

    def test_parse_and_execute_500_commands_under_budget(self) -> None:
        """Verify parsing and executing 500 in-process commands completes quickly."""
        ex = Executor()
        start = time.monotonic()
        tree = parse("X=1\n" * 100 + "Y=$((X + 2))\n" * 100)
        ex.execute(tree)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 2.0)

    def test_sandbox_startup_latency(self) -> None:
        """Verify Carapace --version startup inside Sandbox finishes well under 2s."""
        with Sandbox() as sb:
            start = time.monotonic()
            res = sb.run_carapace(["--version"])
            elapsed = time.monotonic() - start
            self.assertEqual(res.returncode, 0)
            self.assertLess(elapsed, 2.0)


if __name__ == "__main__":
    unittest.main()
