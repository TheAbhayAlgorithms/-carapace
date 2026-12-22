"""Miscellaneous builtins: alias, unalias, history, trap, wait, kill, umask, help, explain."""

from __future__ import annotations

import os
import signal
from collections.abc import Sequence

from carapace.builtins import (
    BuiltinContext,
    all_builtin_names,
    is_special_builtin,
    register_builtin,
)
from carapace.display import sanitize_display
from carapace.explain import explain_command
from carapace.jobs import JobSpecError
from carapace.parser import ParseError
from carapace.tokens import LexerError


def builtin_alias(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Define or display command aliases."""
    if not args:
        for name in sorted(ctx.state.aliases):
            print(
                f"alias {sanitize_display(name)}={sanitize_display(ctx.state.aliases[name])!r}",
                file=ctx.stdout,
            )
        return 0
    status = 0
    for arg in args:
        if "=" in arg:
            name, val = arg.split("=", 1)
            ctx.state.aliases[name] = val
        elif arg in ctx.state.aliases:
            print(
                f"alias {sanitize_display(arg)}={sanitize_display(ctx.state.aliases[arg])!r}",
                file=ctx.stdout,
            )
        else:
            print(f"carapace: alias: {sanitize_display(arg)}: not found", file=ctx.stderr)
            status = 1
    return status


def builtin_unalias(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Remove command aliases (-a removes all)."""
    if list(args) == ["-a"]:
        ctx.state.aliases.clear()
        return 0
    status = 0
    for name in args:
        if name in ctx.state.aliases:
            del ctx.state.aliases[name]
        else:
            print(f"carapace: unalias: {sanitize_display(name)}: not found", file=ctx.stderr)
            status = 1
    return status


def builtin_history(args: Sequence[str], ctx: BuiltinContext) -> int:
    """List history entries or clear them with -c."""
    store = getattr(ctx.executor, "history_store", None)
    if list(args) == ["-c"]:
        if store is not None:
            store.clear(state_history=ctx.state.history_entries)
        else:
            ctx.state.history_entries.clear()
        try:
            import readline

            readline.clear_history()
        except ImportError:
            pass
        return 0
    entries = (
        store.entries
        if store is not None and store.entries
        else ctx.state.history_entries
    )
    for idx, entry in enumerate(entries, start=1):
        print(f"  {idx:4d}  {sanitize_display(entry)}", file=ctx.stdout)
    return 0


register_builtin("alias", builtin_alias)
register_builtin("unalias", builtin_unalias)
register_builtin("history", builtin_history)


def builtin_trap(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Register or list signal trap actions."""
    if not args or list(args) == ["-p"]:
        for sig_name in sorted(ctx.state.traps):
            print(
                f"trap -- {sanitize_display(ctx.state.traps[sig_name])!r} {sanitize_display(sig_name)}",
                file=ctx.stdout,
            )
        return 0
    if len(args) == 1:
        ctx.state.traps.pop(args[0].upper(), None)
        return 0
    action = args[0]
    install_fn = getattr(ctx.executor, "install_signal_trap", None)
    for sig in args[1:]:
        key = sig.upper().removeprefix("SIG")
        if action == "-":
            ctx.state.traps.pop(key, None)
        else:
            ctx.state.traps[key] = action
        if install_fn is not None and key not in ("EXIT", "ERR"):
            install_fn(key, action)
    return 0


def builtin_wait(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Wait for child processes or %jobspecs and return exit status."""
    table = getattr(ctx.executor, "job_table", None)
    if not args:
        while True:
            try:
                pid, status = os.waitpid(-1, 0)
                if pid == 0:
                    break
                if table is not None:
                    table.mark_process_status(pid, status)
            except ChildProcessError:
                break
        if table is not None:
            for jid in [k for k, j in table.jobs.items() if j.is_completed()]:
                table.remove_job(jid)
        return 0
    last = 0
    for target in args:
        if target.startswith("%") and table is not None:
            try:
                job = table.get_job(target)
            except JobSpecError as exc:
                print(f"carapace: wait: {sanitize_display(str(exc))}", file=ctx.stderr)
                last = 127
                continue
            for proc in job.processes:
                if not proc.completed:
                    try:
                        _, status = os.waitpid(proc.pid, 0)
                        table.mark_process_status(proc.pid, status)
                    except ChildProcessError:
                        proc.completed = True
            last = job.exit_status()
            table.remove_job(job.job_id)
            continue
        try:
            pid = int(target)
            _, status = os.waitpid(pid, 0)
            if table is not None:
                table.mark_process_status(pid, status)
            last = os.WEXITSTATUS(status) if os.WIFEXITED(status) else 128 + os.WTERMSIG(status)
        except (ValueError, ChildProcessError):
            last = 127
    return last


def builtin_kill(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Send a signal to a process ID or %jobspec (default SIGTERM)."""
    if not args:
        print("carapace: kill: usage: kill [-s sigspec] pid ...", file=ctx.stderr)
        return 2
    sig = signal.SIGTERM
    idx = 0
    if args[0].startswith("-") and len(args[0]) > 1 and args[0][1:].isdigit():
        sig = signal.Signals(int(args[0][1:]))
        idx = 1
    elif args[0].startswith("-") and len(args[0]) > 1 and not args[0].startswith("-s"):
        sig_name = args[0][1:].upper()
        if not sig_name.startswith("SIG"):
            sig_name = "SIG" + sig_name
        if hasattr(signal, sig_name):
            sig = getattr(signal, sig_name)
            idx = 1
    elif args[0] == "-s" and len(args) >= 2:
        sig_name = args[1].upper()
        if not sig_name.startswith("SIG"):
            sig_name = "SIG" + sig_name
        sig = getattr(signal, sig_name, signal.SIGTERM)
        idx = 2

    table = getattr(ctx.executor, "job_table", None)
    status = 0
    for target in args[idx:]:
        try:
            if target.startswith("%") and table is not None:
                job = table.get_job(target)
                os.killpg(job.pgid, sig)
            else:
                os.kill(int(target), sig)
        except (ValueError, OSError, JobSpecError) as exc:
            print(
                f"carapace: kill: ({sanitize_display(target)}): "
                f"{sanitize_display(getattr(exc, 'strerror', None) or str(exc))}",
                file=ctx.stderr,
            )
            status = 1
    return status


def builtin_umask(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Display or set the file mode creation mask."""
    cur = os.umask(0)
    os.umask(cur)
    if not args:
        print(f"{cur:04o}", file=ctx.stdout)
        return 0
    try:
        new_mask = int(args[0], 8) & 0o777
    except ValueError:
        print(f"carapace: umask: {sanitize_display(args[0])}: octal number out of range", file=ctx.stderr)
        return 1
    os.umask(new_mask)
    return 0


def builtin_help(args: Sequence[str], ctx: BuiltinContext) -> int:
    """List available builtins and their special/regular status."""
    names = list(args) if args else all_builtin_names()
    for name in names:
        kind = "special" if is_special_builtin(name) else "regular"
        print(f"  {sanitize_display(name):<12} ({kind} builtin)", file=ctx.stdout)
    return 0


def builtin_explain(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Print tokens and AST for a command string without executing it."""
    if not args:
        print("carapace: explain: usage: explain COMMAND", file=ctx.stderr)
        return 2
    try:
        print(explain_command(" ".join(args)), file=ctx.stdout)
        return 0
    except (LexerError, ParseError) as exc:
        print(f"carapace: explain: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 2


register_builtin("trap", builtin_trap, special=True)
register_builtin("wait", builtin_wait)
register_builtin("kill", builtin_kill)
register_builtin("umask", builtin_umask)
register_builtin("help", builtin_help)
register_builtin("explain", builtin_explain)
