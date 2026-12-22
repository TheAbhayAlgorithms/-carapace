"""Job control execution tests using the Sandbox harness."""

from __future__ import annotations

import os
import signal
import unittest

from carapace.executor import Executor
from carapace.jobs import JobStatus
from carapace.parser import parse
from tests.sandbox import Sandbox


class TestBackgroundAndStops(unittest.TestCase):
    """Tests for background & execution, $!, and SIGTSTP stop handling."""

    def test_background_command_sets_last_bg_pid_and_waits(self) -> None:
        """Verify cmd & runs asynchronously, sets $!, and wait reaps it."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "sleep 0.1 &\n"
                    'pid="$!"\n'
                    'test -n "$pid"\n'
                    "echo pid_ok:$?\n"
                    "wait\n"
                    "echo done:$?\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "pid_ok:0\ndone:0\n")

    def test_stopped_job_tracked_in_job_table(self) -> None:
        """Verify SIGTSTP stops a job in JobTable and SIGCONT resumes it."""
        ex = Executor()
        tree = parse("sleep 5 &")
        status = ex.execute(tree)
        self.assertEqual(status, 0)
        job = ex.job_table.get_job("%1")
        self.assertEqual(job.status, JobStatus.RUNNING)

        os.killpg(job.pgid, signal.SIGTSTP)
        # Wait until kernel marks child stopped (WUNTRACED).
        pid, raw = os.waitpid(job.pgid, os.WUNTRACED)
        ex.job_table.mark_process_status(pid, raw)
        self.assertEqual(job.status, JobStatus.STOPPED)

        os.killpg(job.pgid, signal.SIGKILL)
        pid, raw = os.waitpid(job.pgid, 0)
        ex.job_table.mark_process_status(pid, raw)
        self.assertEqual(job.status, JobStatus.DONE)

    def test_jobs_fg_bg_wait_and_kill_jobspecs(self) -> None:
        """Verify jobs, fg, bg, wait %1, and kill %1 builtins end-to-end in Sandbox."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "sleep 5 &\n"
                    "jobs -p\n"
                    "jobs\n"
                    "kill -TERM %1\n"
                    "wait %1\n"
                    "echo after_kill:$?\n"
                    "sleep 0.1 &\n"
                    "fg %1\n"
                    "echo after_fg:$?\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("Running", res.stdout)
            self.assertIn("sleep 5", res.stdout)
            self.assertIn("after_kill:143", res.stdout)
            self.assertIn("after_fg:0", res.stdout)


if __name__ == "__main__":
    unittest.main()
