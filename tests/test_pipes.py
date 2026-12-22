"""Sandboxed tests for multi-stage pipelines, pipefail, and early-closing pipes."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestPipelines(unittest.TestCase):
    """Verify multi-stage pipelines, pipefail, and early-exit SIGPIPE behavior."""

    def test_multi_stage_pipeline_and_pipefail(self) -> None:
        """Verify 3-stage pipeline output and set -o pipefail exit status."""
        with Sandbox() as sb:
            res = sb.run_carapace(stdin_data="echo hello | tr a-z A-Z | cat\n")
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "HELLO\n")

            res_pf = sb.run_carapace(stdin_data="set -o pipefail\nfalse | true\n")
            self.assertNotEqual(res_pf.returncode, 0)

    def test_early_closing_pipeline_does_not_hang(self) -> None:
        """Verify yes | head -n 3 terminates promptly via SIGPIPE."""
        with Sandbox(timeout=3.0) as sb:
            res = sb.run_carapace(stdin_data="yes | head -n 3\n")
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "y\ny\ny\n")


if __name__ == "__main__":
    unittest.main()
