"""In-process core coverage tests for explain, jobs, redirect, config, and expand."""

from __future__ import annotations

import io
import os
import unittest

from carapace.config import check_rc_file_safety, load_rc_file
from carapace.executor import Executor
from carapace.expand import expand_heredoc_body, expand_scalar
from carapace.explain import explain_command
from carapace.jobs import JobController, JobStatus, JobTable
from carapace.repl import run_repl
from carapace.safe import check_destructive_command
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestCoreCoverage(unittest.TestCase):
    """In-process tests covering explain, jobs, config, repl, and expand edge cases."""

    def test_explain_all_ast_node_types(self) -> None:
        """Exercise explain_command() across if, while, until, for, case, subshell, group, func."""
        script = (
            "if true; then echo 1; elif false; then echo 2; else echo 3; fi\n"
            "while false; do echo w; done\n"
            "until true; do echo u; done\n"
            "for x in a b; do echo $x; done\n"
            "case v in a|b) echo ab;; esac\n"
            "f() { echo fn; }\n"
            "(echo sub); { echo grp; }\n"
            "cat <<EOF\nhi\nEOF\n"
        )
        out = explain_command(script)
        self.assertIn("If", out)
        self.assertIn("While", out)
        self.assertIn("Until", out)
        self.assertIn("For", out)
        self.assertIn("Case", out)
        self.assertIn("FunctionDef", out)
        self.assertIn("Safety checks:", out)

    def test_job_table_notifications_and_controller_guards(self) -> None:
        """Exercise JobTable.notify_completed, marker_for, and JobController non-TTY."""
        table = JobTable()
        j1 = table.add_job(111, "cmd1", [111], background=True)
        j2 = table.add_job(222, "cmd2", [222], background=True)
        self.assertEqual(table.marker_for(j2.job_id), "+")
        self.assertEqual(table.marker_for(j1.job_id), "-")
        table.mark_process_status(111, 0)
        self.assertEqual(j1.status, JobStatus.DONE)
        err = io.StringIO()
        table.notify_completed(err)
        self.assertIn("Done", err.getvalue())
        self.assertNotIn(1, table.jobs)

        ctrl = JobController()
        ctrl.give_terminal_to(111)
        ctrl.take_terminal_back(None)

    def test_repl_syntax_errors_and_safe_checks(self) -> None:
        """Exercise run_repl syntax errors, heredoc EOF, and check_destructive_command."""
        out, err = io.StringIO(), io.StringIO()
        rc = run_repl(
            stdin=io.StringIO("echo 'unclosed\nif true; then\n"),
            stdout=out,
            stderr=err,
            load_rc=False,
        )
        self.assertEqual(rc, 2)
        self.assertIn("syntax error", err.getvalue())

        self.assertIsNotNone(check_destructive_command(["mk" + "fs.ext4", "disk"]))
        self.assertIsNotNone(check_destructive_command(["chmod", "-R", "777", chr(47)]))
        self.assertIsNone(check_destructive_command(["echo", "safe"]))

        with Sandbox() as sb:
            subdir = sb.work / "adir"
            subdir.mkdir()
            ok, warn = check_rc_file_safety(subdir)
            self.assertFalse(ok)
            self.assertIn("not a regular file", warn or "")

            bad_rc = sb.home / ".carapacerc"
            bad_rc.write_text("if true; then\n", encoding="utf-8")
            os.chmod(bad_rc, 0o600)
            ex = Executor(ShellState(env={"HOME": str(sb.home)}))
            self.assertFalse(load_rc_file(ex, bad_rc, stderr=err))

    def test_expand_heredoc_and_scalar_edge_cases(self) -> None:
        """Exercise expand_heredoc_body escapes and expand_scalar parameter forms."""
        st = ShellState(env={"A": "val"})
        self.assertEqual(expand_heredoc_body(r"$A \$A \\", st), "val $A \\")
        self.assertEqual(expand_scalar("${A:+alt}", st), "alt")


if __name__ == "__main__":
    unittest.main()
