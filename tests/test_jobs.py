"""Unit tests for Carapace JobTable and job-control primitives."""

from __future__ import annotations

import os
import unittest

from carapace.jobs import JobSpecError, JobStatus, JobTable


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


if __name__ == "__main__":
    unittest.main()
