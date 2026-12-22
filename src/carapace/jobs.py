"""Job table and process group tracking for Carapace job control."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, TextIO

from carapace.display import sanitize_display


class JobStatus(str, Enum):
    """Lifecycle state of a shell job."""

    RUNNING = "Running"
    STOPPED = "Stopped"
    DONE = "Done"


class JobSpecError(ValueError):
    """Raised when a %jobspec lookup fails or is ambiguous."""


@dataclass
class ProcessEntry:
    """Tracks a single process belonging to a job."""

    pid: int
    status: int | None = None
    completed: bool = False
    stopped: bool = False


@dataclass
class Job:
    """Represents a pipeline/command running in its own process group."""

    job_id: int
    pgid: int
    command: str
    processes: list[ProcessEntry] = field(default_factory=list)
    status: JobStatus = JobStatus.RUNNING
    background: bool = False
    tmodes: list[Any] | None = None
    notified: bool = False

    def is_completed(self) -> bool:
        """Return True when every process in the job has exited or been signaled."""
        return bool(self.processes) and all(p.completed for p in self.processes)

    def is_stopped(self) -> bool:
        """Return True when all unfinished processes are stopped and at least one is stopped."""
        if not self.processes:
            return False
        any_stopped = any(p.stopped and not p.completed for p in self.processes)
        all_stopped_or_done = all(p.completed or p.stopped for p in self.processes)
        return any_stopped and all_stopped_or_done

    def exit_status(self) -> int:
        """Return the shell exit code of the job's last process."""
        if not self.processes:
            return 0
        raw = self.processes[-1].status
        if raw is None:
            return 0
        if os.WIFEXITED(raw):
            return os.WEXITSTATUS(raw)
        if os.WIFSIGNALED(raw):
            return 128 + os.WTERMSIG(raw)
        if os.WIFSTOPPED(raw):
            return 128 + os.WSTOPSIG(raw)
        return 1


class JobTable:
    """Maintains active, stopped, and recently completed jobs."""

    def __init__(self) -> None:
        """Initialize an empty JobTable."""
        self.jobs: dict[int, Job] = {}
        self.current_job_id: int | None = None
        self.previous_job_id: int | None = None

    def _next_job_id(self) -> int:
        """Return the lowest available positive job ID."""
        job_id = 1
        while job_id in self.jobs:
            job_id += 1
        return job_id

    def _promote_current(self, job_id: int) -> None:
        """Update %+ (current) and %- (previous) job markers."""
        if self.current_job_id != job_id:
            if self.current_job_id is not None and self.current_job_id in self.jobs:
                self.previous_job_id = self.current_job_id
            self.current_job_id = job_id

    def _repair_markers(self) -> None:
        """Ensure current/previous job IDs point to existing jobs."""
        if self.current_job_id not in self.jobs:
            self.current_job_id = self.previous_job_id if self.previous_job_id in self.jobs else None
        if self.previous_job_id not in self.jobs or self.previous_job_id == self.current_job_id:
            self.previous_job_id = None
        if self.current_job_id is None and self.jobs:
            self.current_job_id = max(self.jobs)
        if self.previous_job_id is None and len(self.jobs) > 1:
            candidates = [jid for jid in self.jobs if jid != self.current_job_id]
            if candidates:
                self.previous_job_id = max(candidates)

    def add_job(
        self,
        pgid: int,
        command: str,
        pids: Sequence[int],
        *,
        background: bool = False,
        status: JobStatus = JobStatus.RUNNING,
        tmodes: list[Any] | None = None,
    ) -> Job:
        """Register a new job and return its Job instance."""
        job_id = self._next_job_id()
        entries = [
            ProcessEntry(pid=p, stopped=(status == JobStatus.STOPPED))
            for p in pids
        ]
        job = Job(
            job_id=job_id,
            pgid=pgid,
            command=command,
            processes=entries,
            status=status,
            background=background,
            tmodes=tmodes,
        )
        self.jobs[job_id] = job
        self._promote_current(job_id)
        return job

    def remove_job(self, job_id: int) -> Job | None:
        """Remove a job from the table and repair %+/%- markers."""
        job = self.jobs.pop(job_id, None)
        self._repair_markers()
        return job

    def find_by_pgid(self, pgid: int) -> Job | None:
        """Find a job by its process group ID."""
        for job in self.jobs.values():
            if job.pgid == pgid:
                return job
        return None

    def get_job(self, spec: str | None = None) -> Job:
        """Resolve a job specification (None/%+/%%/%%/%-/%N/N/%prefix) to a Job."""
        if not self.jobs:
            raise JobSpecError("no current job")
        if spec is None or spec in ("%", "%+", "%%"):
            if self.current_job_id is not None and self.current_job_id in self.jobs:
                return self.jobs[self.current_job_id]
            return self.jobs[max(self.jobs)]
        if spec == "%-":
            if self.previous_job_id is not None and self.previous_job_id in self.jobs:
                return self.jobs[self.previous_job_id]
            raise JobSpecError("no previous job")

        raw = spec[1:] if spec.startswith("%") else spec
        if raw.isdigit():
            jid = int(raw)
            if jid in self.jobs:
                return self.jobs[jid]
            raise JobSpecError(f"{spec}: no such job")

        if spec.startswith("%?"):
            needle = spec[2:]
            matches = [j for j in self.jobs.values() if needle in j.command]
        elif spec.startswith("%"):
            prefix = spec[1:]
            matches = [j for j in self.jobs.values() if j.command.startswith(prefix)]
        else:
            raise JobSpecError(f"{spec}: no such job")

        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise JobSpecError(f"{spec}: ambiguous job spec")
        raise JobSpecError(f"{spec}: no such job")

    def mark_process_status(self, pid: int, wait_status: int) -> Job | None:
        """Update process state from waitpid() status and recompute its Job's state."""
        for job in self.jobs.values():
            for proc in job.processes:
                if proc.pid != pid:
                    continue
                proc.status = wait_status
                if os.WIFSTOPPED(wait_status):
                    proc.stopped = True
                    proc.completed = False
                elif os.WIFCONTINUED(wait_status):
                    proc.stopped = False
                    proc.completed = False
                else:
                    proc.stopped = False
                    proc.completed = True

                if job.is_completed():
                    job.status = JobStatus.DONE
                    job.notified = False
                elif job.is_stopped():
                    job.status = JobStatus.STOPPED
                    job.notified = False
                    self._promote_current(job.job_id)
                else:
                    job.status = JobStatus.RUNNING
                return job
        return None

    def update_status(self) -> list[Job]:
        """Poll waitpid(WNOHANG|WUNTRACED|WCONTINUED) and return jobs whose status changed."""
        changed: dict[int, Job] = {}
        flags = os.WNOHANG | os.WUNTRACED | getattr(os, "WCONTINUED", 0)
        while True:
            try:
                pid, status = os.waitpid(-1, flags)
            except ChildProcessError:
                break
            if pid == 0:
                break
            job = self.mark_process_status(pid, status)
            if job is not None:
                changed[job.job_id] = job
        return list(changed.values())

    def marker_for(self, job_id: int) -> str:
        """Return '+', '-', or ' ' for a job's current/previous status."""
        if job_id == self.current_job_id:
            return "+"
        if job_id == self.previous_job_id:
            return "-"
        return " "

    def format_job(
        self,
        job: Job,
        *,
        long_format: bool = False,
        pids_only: bool = False,
    ) -> str:
        """Format a job line for display with sanitized command text."""
        if pids_only:
            return str(job.pgid)
        marker = self.marker_for(job.job_id)
        safe_cmd = sanitize_display(job.command)
        if long_format:
            return f"[{job.job_id}]{marker} {job.pgid} {job.status.value:<12} {safe_cmd}"
        return f"[{job.job_id}]{marker}  {job.status.value:<12} {safe_cmd}"

    def notify_completed(self, stderr: TextIO) -> None:
        """Print completion notices for finished background jobs and prune them."""
        self.update_status()
        done_ids = [
            jid
            for jid, job in sorted(self.jobs.items())
            if job.status == JobStatus.DONE and not job.notified
        ]
        for jid in done_ids:
            job = self.jobs[jid]
            print(self.format_job(job), file=stderr)
            job.notified = True
            self.remove_job(jid)
