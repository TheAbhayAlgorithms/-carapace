"""Sandboxed tests for multi-stage pipelines, pipefail, and early-closing pipes."""

from __future__ import annotations

import os
import unittest

from carapace.redirect import SavedFds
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

    def test_saved_fds_are_cloexec_and_heredoc_creates_no_temp_files(self) -> None:
        """Verify SavedFds marks backup fds non-inheritable and heredoc leaves zero temp files."""
        with SavedFds() as saved:
            saved.save(1)
            backup = saved._saved[1]
            self.assertIsNotNone(backup)
            assert backup is not None
            self.assertFalse(os.get_inheritable(backup))

        with Sandbox() as sb:
            res = sb.run_carapace(stdin_data="cat <<EOF\nsecret\nEOF\n")
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "secret\n")
            self.assertEqual(list(sb.work.iterdir()), [])

    def test_builtin_pipeline_and_redirections_in_sandbox(self) -> None:
        """Verify builtins work as pipeline stages and with file/heredoc redirections."""
        with Sandbox() as sb:
            out_file = sb.work / "builtin_out.txt"
            res = sb.run_carapace(
                stdin_data=(
                    f"echo hello_builtin > {out_file}\n"
                    "echo abc | tr a-z A-Z\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(out_file.read_text(encoding="utf-8"), "hello_builtin\n")
            self.assertEqual(res.stdout, "ABC\n")


if __name__ == "__main__":
    unittest.main()
