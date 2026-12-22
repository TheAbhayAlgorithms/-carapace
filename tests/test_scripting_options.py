"""Tests for Carapace set options (-e, -u, -x, -f, -C, -n, -v, -o pipefail)."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestScriptingOptions(unittest.TestCase):
    """Sandbox tests for all Phase 11 set options."""

    def test_set_e_errexit_and_if_suppression(self) -> None:
        """Verify set -e aborts on failure except in if/while/&&/||/! conditions."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "set -e\n"
                    "if false; then echo no; fi\n"
                    "! false\n"
                    "false || echo recovered\n"
                    "false\n"
                    "echo unreachable\n"
                )
            )
            self.assertEqual(res.returncode, 1)
            self.assertEqual(res.stdout, "recovered\n")

    def test_set_u_x_n_v_and_f_C_pipefail(self) -> None:
        """Verify set -u, -x, -n, -v, -f, -C, and -o pipefail."""
        with Sandbox() as sb:
            res_u = sb.run_carapace(stdin_data="set -u\necho $MISSING_VAR\necho after\n")
            self.assertEqual(res_u.returncode, 1)
            self.assertIn("unbound variable", res_u.stderr)
            self.assertNotIn("after", res_u.stdout)

            res_x = sb.run_carapace(stdin_data="set -x\necho traced\nset +x\necho plain\n")
            self.assertEqual(res_x.returncode, 0)
            self.assertIn("+ echo traced\n", res_x.stderr)
            self.assertEqual(res_x.stdout, "traced\nplain\n")

            res_n = sb.run_carapace(stdin_data="set -n\necho skipped\n")
            self.assertEqual(res_n.returncode, 0)
            self.assertEqual(res_n.stdout, "")

            res_v = sb.run_carapace(stdin_data="set -v\necho verbose_ok\n")
            self.assertEqual(res_v.returncode, 0)
            self.assertIn("echo verbose_ok\n", res_v.stderr)
            self.assertEqual(res_v.stdout, "verbose_ok\n")

            (sb.work / "a.txt").write_text("hi", encoding="utf-8")
            res_f = sb.run_carapace(stdin_data="set -f\necho *.txt\n")
            self.assertEqual(res_f.stdout, "*.txt\n")

            res_c = sb.run_carapace(stdin_data="set -C\necho new > a.txt\n")
            self.assertIn("noclobber", res_c.stderr)

            res_p = sb.run_carapace(stdin_data="set -o pipefail\nfalse | true\necho $?\n")
            self.assertEqual(res_p.stdout, "1\n")


if __name__ == "__main__":
    unittest.main()
