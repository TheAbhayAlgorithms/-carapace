"""Tests for the sandboxed test execution harness."""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

from tests.sandbox import MINIMAL_PATH, Sandbox


class TestSandbox(unittest.TestCase):
    """Verify sandbox isolation, environment, path checks, and timeouts."""

    def test_sandbox_creates_isolated_home_and_cleans_up(self) -> None:
        """Verify temporary home/work directories exist inside context and are removed after."""
        saved_root: Path | None = None
        with Sandbox() as sb:
            saved_root = sb.root
            self.assertTrue(sb.home.is_dir())
            self.assertTrue(sb.work.is_dir())
            self.assertEqual(sb.env["HOME"], str(sb.home))
            self.assertEqual(sb.env["PATH"], MINIMAL_PATH)
            self.assertNotEqual(sb.env["HOME"], os.environ.get("HOME"))
        self.assertIsNotNone(saved_root)
        self.assertFalse(saved_root.exists())

    def test_resolve_inside_rejects_escape(self) -> None:
        """Verify resolve_inside raises ValueError on path traversal outside sandbox."""
        with Sandbox() as sb:
            inside = sb.resolve_inside("subdir/file.txt")
            self.assertIn(sb.root, inside.parents)
            with self.assertRaises(ValueError):
                sb.resolve_inside("../../etc/passwd")

    def test_run_carapace_version_inside_sandbox(self) -> None:
        """Verify Carapace runs inside the sandbox and exits cleanly on EOF."""
        with Sandbox() as sb:
            res = sb.run_carapace(["--version"])
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout.strip(), "carapace 0.1.0")

            eof_res = sb.run_carapace(stdin_data="")
            self.assertEqual(eof_res.returncode, 0)

    def test_timeout_enforced(self) -> None:
        """Verify runaway commands are terminated by the sandbox timeout."""
        with Sandbox(timeout=0.5) as sb:
            with self.assertRaises(subprocess.TimeoutExpired):
                sb.run_command(["/bin/sleep", "5"])


if __name__ == "__main__":
    unittest.main()
