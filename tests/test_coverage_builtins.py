"""In-process tests for builtins and CLI entry point to boost coverage and harden edge cases."""

from __future__ import annotations

import contextlib
import io
import os
import unittest

from carapace.__main__ import main
from carapace.builtins import BuiltinContext, ShellExit
from carapace.builtins.jobs import builtin_bg, builtin_fg, builtin_jobs
from carapace.executor import Executor
from carapace.jobs import JobStatus
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestBuiltinsAndCLICoverage(unittest.TestCase):
    """In-process tests covering CLI main(), job builtins, and builtin error paths."""

    def test_cli_main_explain_script_and_errors(self) -> None:
        """Exercise main() for --explain, syntax errors, script execution, and missing script."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(main(["--explain", "echo hi"]), 0)
                self.assertIn("Tokens:", out.getvalue())

                self.assertEqual(main(["--explain", "echo 'unterminated"]), 2)
                self.assertIn("syntax error", err.getvalue())

                script = sb.work / "run.sh"
                script.write_text("echo arg:$1\nexit 4\n", encoding="utf-8")
                out.seek(0)
                out.truncate(0)
                self.assertEqual(main([str(script), "val1"]), 4)
                self.assertIn("arg:val1", out.getvalue())

                missing = sb.work / "nope.sh"
                self.assertEqual(main([str(missing)]), 127)

    def test_jobs_fg_bg_wait_kill_in_process(self) -> None:
        """Exercise jobs, fg, bg, wait, and kill builtins directly in-process."""
        out, err = io.StringIO(), io.StringIO()
        ex = Executor(stdout=out, stderr=err)
        ctx = BuiltinContext(state=ex.state, stdin=io.StringIO(), stdout=out, stderr=err, executor=ex)

        self.assertEqual(builtin_jobs(["-z"], ctx), 2)
        self.assertEqual(builtin_jobs(["%99"], ctx), 1)
        self.assertEqual(builtin_fg(["%99"], ctx), 1)
        self.assertEqual(builtin_bg(["%99"], ctx), 1)

        ex.execute(parse("sleep 0.1 &"))
        self.assertEqual(builtin_jobs(["-l"], ctx), 0)
        self.assertEqual(builtin_jobs(["-p"], ctx), 0)
        self.assertEqual(builtin_jobs(["%1"], ctx), 0)
        self.assertEqual(builtin_bg(["%1"], ctx), 0)
        self.assertEqual(builtin_fg(["%1"], ctx), 0)
        self.assertEqual(ex.job_table.jobs, {})

    def test_misc_var_nav_control_introspect_edge_cases(self) -> None:
        """Exercise edge cases across env_misc, vars, nav, control, introspect, and io."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdout=out, stderr=err)

            ex.execute(parse("alias a=echo; alias a; alias missing; unalias a; unalias -a"))
            ex.execute(parse("trap 'echo hi' INT; trap -p; trap - INT; trap INT"))
            ex.execute(parse("umask; umask 077; umask bad"))
            ex.execute(parse("help echo; explain 'echo 1'"))
            ex.execute(parse("export X=1; export -p; readonly R=2; readonly -p; unset X; unset R"))
            ex.execute(parse("set -o; set -o pipefail; set +o pipefail; set -- p1 p2; shift; shift 99"))
            ex.execute(parse("cd; pwd -P; pwd -L; cd -; cd nonexistent_dir"))
            ex.execute(parse("true; false; eval; eval 'echo ev'; eval '('"))
            ex.execute(parse("type echo; type missing_cmd; command -v echo; hash; hash -r"))
            ex.execute(parse("test -z ''; test -n x; test a = a; test 1 -lt 2; test ! -f missing"))
            ex.execute(parse("echo -n -e 'a\\nb\\t'; printf '%s:%d\\n' hi 5; printf '%d\\n' bad"))

            src_file = sb.work / "s.sh"
            src_file.write_text("S_VAL=ok\nreturn 3\n", encoding="utf-8")
            ex.execute(parse(f"source {src_file} arg1; echo $?:$S_VAL"))

            with self.assertRaises(ShellExit):
                ex.execute(parse("exit 9"))


if __name__ == "__main__":
    unittest.main()
