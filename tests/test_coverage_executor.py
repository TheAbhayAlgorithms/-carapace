"""In-process Executor coverage tests for control flow, functions, options, traps, and pipelines."""

from __future__ import annotations

import io
import os
import unittest

from carapace.builtins import ShellExit
from carapace.executor import Executor
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestExecutorCoverage(unittest.TestCase):
    """In-process tests exercising Executor branches directly."""

    def test_control_flow_functions_and_aliases_in_process(self) -> None:
        """Exercise if/elif/else, while/until/for, case, functions, local, return, aliases."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(
                parse(
                    "if false; then echo no; elif true; then echo yes; else echo no2; fi\n"
                    "if false; then echo no; fi\n"
                    "i=0; while test $i -lt 3; do i=$((i+1)); if test $i -eq 2; then continue; fi; echo $i; done\n"
                    "u=1; until test $u -eq 0; do u=0; done\n"
                    "for x in a b; do if test $x = b; then break; fi; echo $x; done\n"
                    "case foo.py in *.py) echo py;; *) echo other;; esac\n"
                    "case nope in a) echo a;; esac\n"
                    "fn() { local L=1; echo $L:$1; return 5; }\n"
                    "fn hello; echo ret:$?\n"
                    "alias say='echo aliased'; say hi\n"
                )
            )
            self.assertIn("yes\n", out.getvalue())
            self.assertIn("py\n", out.getvalue())
            self.assertIn("1:hello\n", out.getvalue())
            self.assertIn("ret:5\n", out.getvalue())
            self.assertIn("aliased hi\n", out.getvalue())

    def test_options_traps_pipes_heredoc_and_safe_mode_in_process(self) -> None:
        """Exercise set -e/-u/-x/-n, traps, pipes, subshells, heredocs, and safe_mode."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(
                ShellState(env={"HOME": str(sb.home)}, safe_mode=True),
                stdin=io.StringIO("n\n"),
                stdout=out,
                stderr=err,
            )
            ex.state.cwd = str(sb.work)

            ex.execute(parse("set -x; echo tr; set +x"))
            self.assertIn("+ echo tr\n", err.getvalue())

            ex.execute(parse("trap 'echo err_trap' ERR; false; trap - ERR"))
            self.assertIn("err_trap\n", out.getvalue())

            ex.execute(parse("echo hi | cat > piped.txt; cat <<EOF\nval=$((2+3))\nEOF\n"))
            self.assertEqual((sb.work / "piped.txt").read_text(encoding="utf-8"), "hi\n")

            ex.execute(parse("(SUB=1; echo $SUB) > sub.txt"))
            self.assertEqual((sb.work / "sub.txt").read_text(encoding="utf-8"), "1\n")
            ex_fd = Executor(ShellState(env={"HOME": str(sb.home)}))
            ex_fd.state.cwd = str(sb.work)
            ex_fd.execute(parse("{ echo grp; } > grp.txt"))
            self.assertEqual((sb.work / "grp.txt").read_text(encoding="utf-8"), "grp\n")

            cmd = " ".join(["rm", "--recursive", "."])
            self.assertEqual(ex.execute(parse(cmd)), 1)
            self.assertIn("aborted destructive command", err.getvalue())

            ex.execute(parse("set -n; echo skipped; set +n"))
            ex.execute(parse("set -e"))
            with self.assertRaises(ShellExit):
                ex.execute(parse("false"))


if __name__ == "__main__":
    unittest.main()
