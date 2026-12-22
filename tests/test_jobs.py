"""Unit tests for Carapace JobTable and job-control primitives."""

from __future__ import annotations

import fcntl
import os
import pty
import signal
import termios
import unittest

from carapace.jobs import (
    JOB_CONTROL_SIGNALS,
    JobController,
    JobSpecError,
    JobStatus,
    JobTable,
    restore_child_signals,
)


class TestJobTable(unittest.TestCase):
    """Tests for JobTable registration, %jobspec resolution, and formatting."""

    def test_add_remove_and_jobspec_lookup(self) -> None:
        """Verify %+, %-, %N, %prefix, %?substr, and error handling."""
        table = JobTable()
        j1 = table.add_job(101, "sleep 10", [101], background=True)
        j2 = table.add_job(102, "cat notes.txt", [102], background=True)

        self.assertEqual(j1.job_id, 1)
        self.assertEqual(j2.job_id, 2)
        self.assertEqual(table.get_job(), j2)
        self.assertEqual(table.get_job("%+"), j2)
        self.assertEqual(table.get_job("%%"), j2)
        self.assertEqual(table.get_job("%-"), j1)
        self.assertEqual(table.get_job("%1"), j1)
        self.assertEqual(table.get_job("2"), j2)
        self.assertEqual(table.get_job("%sleep"), j1)
        self.assertEqual(table.get_job("%?notes"), j2)

        with self.assertRaises(JobSpecError):
            table.get_job("%99")
        with self.assertRaises(JobSpecError):
            table.get_job("%missing")

        table.remove_job(2)
        self.assertEqual(table.get_job(), j1)
        with self.assertRaises(JobSpecError):
            table.get_job("%-")

    def test_mark_process_status_and_sanitize_format(self) -> None:
        """Verify waitpid exit status updates and ANSI-sanitized job formatting."""
        table = JobTable()
        job = table.add_job(205, "echo \x1b[31mhi\x1b[0m", [205], background=True)

        table.mark_process_status(205, os.waitstatus_to_exitcode(0) if hasattr(os, "waitstatus_to_exitcode") else 0)
        # Status 0 encodes WIFEXITED with code 0 on POSIX.
        self.assertEqual(job.status, JobStatus.DONE)
        self.assertEqual(job.exit_status(), 0)

        formatted = table.format_job(job, long_format=True)
        self.assertNotIn("\x1b", formatted)
        self.assertIn("205", formatted)
        self.assertIn("Done", formatted)


class TestJobController(unittest.TestCase):
    """Tests for JobController terminal ownership and interactive signals."""

    def test_non_tty_init_returns_false(self) -> None:
        """Verify non-TTY fds disable interactive job control."""
        r_fd, w_fd = os.pipe()
        try:
            ctrl = JobController()
            self.assertFalse(ctrl.init_interactive(r_fd))
            self.assertFalse(ctrl.interactive)
        finally:
            os.close(r_fd)
            os.close(w_fd)

    def test_interactive_pty_takes_terminal_and_ignores_signals(self) -> None:
        """Verify init_interactive claims pty, ignores job signals, and restores in child."""
        master_fd, slave_fd = pty.openpty()
        pid = os.fork()
        if pid == 0:
            try:
                os.close(master_fd)
                os.setsid()
                fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
                ctrl = JobController()
                ok = ctrl.init_interactive(slave_fd)
                if not ok:
                    os._exit(2)
                for sig in JOB_CONTROL_SIGNALS:
                    if signal.getsignal(sig) != signal.SIG_IGN:
                        os._exit(3)
                if os.tcgetpgrp(slave_fd) != os.getpgrp():
                    os._exit(4)
                restore_child_signals()
                for sig in JOB_CONTROL_SIGNALS:
                    if signal.getsignal(sig) != signal.SIG_DFL:
                        os._exit(5)
                os._exit(0)
            except BaseException:
                os._exit(9)
        os.close(slave_fd)
        try:
            _, status = os.waitpid(pid, 0)
            self.assertTrue(os.WIFEXITED(status))
            self.assertEqual(os.WEXITSTATUS(status), 0)
        finally:
            os.close(master_fd)


if __name__ == "__main__":
    unittest.main()
