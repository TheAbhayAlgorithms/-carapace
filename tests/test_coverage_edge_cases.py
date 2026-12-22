"""Targeted edge-case tests for builtins, redirections, and executor hardening."""

from __future__ import annotations

import io
import os
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.introspect import builtin_getopts, builtin_test
from carapace.builtins.io import builtin_printf, builtin_read
from carapace.executor import Executor
from carapace.parser import parse
from carapace.redirect import RedirectError, SavedFds, apply_redirects
from carapace.ast import Redirect
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestBuiltinsEdgeCases(unittest.TestCase):
    """In-process edge-case tests for io, introspect, and env_misc builtins."""

    def test_read_printf_getopts_and_test_operators(self) -> None:
        """Exercise read flags, printf formats, getopts, and test file/int operators."""
        with Sandbox() as sb:
            f = sb.work / "sample.txt"
            f.write_text("abc", encoding="utf-8")
            os.chmod(f, 0o700)

            out, err = io.StringIO(), io.StringIO()
            st = ShellState(env={"HOME": str(sb.home)})
            st.cwd = str(sb.work)
            st.positional = ["-a", "-b", "val", "rest"]

            ctx_read = BuiltinContext(
                state=st,
                stdin=io.StringIO("one two\\ three\n"),
                stdout=out,
                stderr=err,
            )
            self.assertEqual(builtin_read(["-r", "V1", "V2"], ctx_read), 0)
            self.assertEqual(st.get("V1"), "one")
            self.assertEqual(st.get("V2"), "two\\ three")
            self.assertEqual(builtin_read(["V3"], ctx_read), 1)  # EOF

            ctx = BuiltinContext(state=st, stdin=io.StringIO(), stdout=out, stderr=err)
            self.assertEqual(builtin_printf(["%x:%o:%u:%c:%%", "15", "8", "42", "A"], ctx), 0)
            self.assertIn("f:10:42:A:%", out.getvalue())

            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 0)
            self.assertEqual(st.get("OPT"), "a")
            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 0)
            self.assertEqual(st.get("OPT"), "b")
            self.assertEqual(st.get("OPTARG"), "val")
            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 1)

            for expr in (
                ["-e", str(f)],
                ["-f", str(f)],
                ["-r", str(f)],
                ["-w", str(f)],
                ["-x", str(f)],
                ["-s", str(f)],
                ["-d", str(sb.work)],
                ["3", "-gt", "2"],
                ["2", "-le", "2"],
                ["1", "-ne", "2"],
                ["a", "!=", "b"],
                ["x", "-a", "y"],
            ):
                self.assertEqual(builtin_test(expr, ctx), 0, f"failed test {expr}")

    def test_redirect_and_executor_edge_branches(self) -> None:
        """Exercise <>, n>&-, &>, bad traps, and for-loop over positional params."""
        with Sandbox() as sb:
            rw = sb.work / "rw.txt"
            rw.write_text("hello", encoding="utf-8")
            with SavedFds() as saved:
                apply_redirects(
                    [
                        Redirect(fd=3, op="<>", target="rw.txt", line=1, column=1),
                        Redirect(fd=3, op=">&-", target="", line=1, column=1),
                    ],
                    saved,
                    cwd=str(sb.work),
                )

            with self.assertRaises(RedirectError):
                with SavedFds() as saved:
                    apply_redirects([Redirect(fd=1, op=">&", target="badfd", line=1, column=1)], saved, cwd=str(sb.work))

            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)
            ex.state.positional = ["p1", "p2"]
            ex.execute(parse("for p; do echo $p; done"))
            self.assertEqual(out.getvalue(), "p1\np2\n")

            ex.execute(parse("trap 'if true; then' ERR; false; trap - ERR"))
            self.assertIn("trap:", err.getvalue())
            ex.install_signal_trap("USR1", "")
            ex.install_signal_trap("USR1", "-")

    def test_parameter_forms_control_and_executor_redirects(self) -> None:
        """Exercise all parameter forms, control/misc error paths, and compound redirects."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home), "V": "a.b.c"}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(
                parse(
                    "echo ${#V}:${V#*.}:${V##*.}:${V%.*}:${V%%.*}\n"
                    "U=; echo ${U-x}:${U:-y}:${U+z}:${U:+w}:${U=init}\n"
                    "true && false || echo ok\n"
                    "! false | true; set -o pipefail; ! true | false\n"
                    "if true; then echo r1; fi > r1.txt\n"
                    "for z in 1; do echo r2; done > r2.txt\n"
                    "case k in k) echo r3;; esac > r3.txt\n"
                    "while false; do echo w; done > r4.txt\n"
                    "f_rec() { f_rec; }; f_rec\n"
                    "help; history\n"
                    "kill; kill -s TERM 999999; wait 999999\n"
                    "source missing_src.sh\n"
                )
            )
            self.assertIn("5:b.c:c:a.b:a", out.getvalue())
            self.assertIn("ok", out.getvalue())
            self.assertIn("maximum function recursion depth exceeded", err.getvalue())


if __name__ == "__main__":
    unittest.main()
