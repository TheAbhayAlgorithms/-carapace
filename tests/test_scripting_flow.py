"""Tests for Carapace control-flow constructs (if, while, until, for, case, break, continue)."""

from __future__ import annotations

import unittest

from tests.sandbox import Sandbox


class TestScriptingControlFlow(unittest.TestCase):
    """Sandbox end-to-end tests for Phase 11 control-flow statements."""

    def test_if_elif_else_fi(self) -> None:
        """Verify if/elif/else/fi evaluates branches and preserves last status."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "X=2\n"
                    "if test $X -eq 1; then echo one\n"
                    "elif test $X -eq 2; then echo two\n"
                    "else echo other\n"
                    "fi\n"
                    "if false; then echo nope; fi\n"
                    "echo status:$?\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "two\nstatus:0\n")

    def test_while_until_for_break_and_continue(self) -> None:
        """Verify while, until, for, break, continue, and nested break 2."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "i=0\n"
                    "while test $i -lt 4; do\n"
                    "  i=$((i + 1))\n"
                    "  if test $i -eq 2; then continue; fi\n"
                    "  if test $i -eq 4; then break; fi\n"
                    "  echo w:$i\n"
                    "done\n"
                    "u=2\n"
                    "until test $u -eq 0; do\n"
                    "  echo u:$u\n"
                    "  u=$((u - 1))\n"
                    "done\n"
                    "for x in a b; do\n"
                    "  for y in 1 2; do\n"
                    "    echo $x$y\n"
                    "    if test $x = a -a $y = 2; then break 2; fi\n"
                    "  done\n"
                    "done\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "w:1\nw:3\nu:2\nu:1\na1\na2\n")

    def test_case_in_esac(self) -> None:
        """Verify case pattern matching with wildcards, alternation, and default."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "for item in foo.py bar.txt baz; do\n"
                    "  case $item in\n"
                    "    *.py) echo python ;;\n"
                    "    *.txt|*.md) echo doc ;;\n"
                    "    *) echo other ;;\n"
                    "  esac\n"
                    "done\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "python\ndoc\nother\n")


if __name__ == "__main__":
    unittest.main()
