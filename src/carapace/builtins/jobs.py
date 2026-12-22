"""Job control builtins: jobs, fg, and bg."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display
from carapace.jobs import JobSpecError, JobStatus


def builtin_jobs(args: Sequence[str], ctx: BuiltinContext) -> int:
    """List active and stopped background jobs (-l for PGID, -p for PGIDs only)."""
    if ctx.executor is None:
        return 0
    long_fmt = False
    pids_only = False
    specs: list[str] = []
    for arg in args:
        if arg == "-l":
            long_fmt = True
        elif arg == "-p":
            pids_only = True
        elif arg.startswith("-") and arg != "-":
            print(f"carapace: jobs: {sanitize_display(arg)}: invalid option", file=ctx.stderr)
            return 2
        else:
            specs.append(arg)

    table = ctx.executor.job_table  # type: ignore[attr-defined]
    table.update_status()

    if specs:
        selected = []
        for spec in specs:
            try:
                selected.append(table.get_job(spec))
            except JobSpecError as exc:
                print(f"carapace: jobs: {sanitize_display(str(exc))}", file=ctx.stderr)
                return 1
    else:
        selected = [table.jobs[jid] for jid in sorted(table.jobs)]

    done_to_prune: list[int] = []
    for job in selected:
        print(table.format_job(job, long_format=long_fmt, pids_only=pids_only), file=ctx.stdout)
        if job.status == JobStatus.DONE:
            done_to_prune.append(job.job_id)

    for jid in done_to_prune:
        table.remove_job(jid)
    return 0


def builtin_fg(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Resume a stopped or background job in the foreground."""
    if ctx.executor is None:
        print("carapace: fg: no job control", file=ctx.stderr)
        return 1
    table = ctx.executor.job_table  # type: ignore[attr-defined]
    ctrl = ctx.executor.job_controller  # type: ignore[attr-defined]
    table.update_status()

    spec = args[0] if args else None
    try:
        job = table.get_job(spec)
    except JobSpecError as exc:
        print(f"carapace: fg: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 1

    print(sanitize_display(job.command), file=ctx.stdout)
    job.background = False
    job.status = JobStatus.RUNNING
    for proc in job.processes:
        proc.stopped = False

    ctrl.give_terminal_to(job.pgid, job.tmodes)
    try:
        ctrl.send_sigcont(job.pgid)
    except ProcessLookupError:
        table.remove_job(job.job_id)
        ctrl.take_terminal_back(None)
        return 1
    return ctx.executor.wait_foreground_job(job)  # type: ignore[attr-defined]


def builtin_bg(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Resume one or more stopped jobs in the background."""
    if ctx.executor is None:
        print("carapace: bg: no job control", file=ctx.stderr)
        return 1
    table = ctx.executor.job_table  # type: ignore[attr-defined]
    ctrl = ctx.executor.job_controller  # type: ignore[attr-defined]
    table.update_status()

    specs = list(args) if args else [None]
    status = 0
    for spec in specs:
        try:
            job = table.get_job(spec)
        except JobSpecError as exc:
            print(f"carapace: bg: {sanitize_display(str(exc))}", file=ctx.stderr)
            status = 1
            continue
        job.background = True
        job.status = JobStatus.RUNNING
        for proc in job.processes:
            proc.stopped = False
        marker = table.marker_for(job.job_id)
        print(f"[{job.job_id}]{marker} {sanitize_display(job.command)} &", file=ctx.stdout)
        try:
            ctrl.send_sigcont(job.pgid)
        except ProcessLookupError:
            table.remove_job(job.job_id)
            status = 1
    return status


register_builtin("jobs", builtin_jobs)
register_builtin("fg", builtin_fg)
register_builtin("bg", builtin_bg)
