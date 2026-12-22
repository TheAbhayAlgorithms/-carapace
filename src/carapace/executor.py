"""Command execution engine for Carapace (single-threaded, fork/execve)."""

from __future__ import annotations

import os
import signal
import sys
from collections.abc import Mapping, Sequence
from typing import TextIO

from carapace.display import sanitize_display
from carapace.safe import resolve_safe_path
from carapace.variables import ShellState

_CHILD_SIGNALS = (
    signal.SIGINT,
    signal.SIGQUIT,
    signal.SIGTSTP,
    signal.SIGTTIN,
    signal.SIGTTOU,
    signal.SIGPIPE,
)


def set_cloexec(fd: int) -> None:
    """Mark a file descriptor close-on-exec so it does not leak to children."""
    os.set_inheritable(fd, False)


def _restore_child_signals() -> None:
    """Restore default signal handlers inside a forked child before exec."""
    for sig in _CHILD_SIGNALS:
        signal.signal(sig, signal.SIG_DFL)


def _is_executable_file(path: str) -> bool:
    """Return True if path exists, is not a directory, and is executable."""
    return os.path.isfile(path) and os.access(path, os.X_OK)


def resolve_executable(
    name: str,
    state: ShellState,
    stderr: TextIO | None = None,
) -> tuple[str | None, int]:
    """Resolve a command name via direct path, command hash, or safe PATH lookup.

    Returns:
        Tuple of (resolved_path_or_none, error_status_if_failed).
    """
    err = stderr if stderr is not None else sys.stderr
    if not name:
        return None, 127

    if "/" in name:
        if not os.path.exists(name):
            print(f"carapace: {sanitize_display(name)}: No such file or directory", file=err)
            return None, 127
        if os.path.isdir(name):
            print(f"carapace: {sanitize_display(name)}: Is a directory", file=err)
            return None, 126
        if not os.access(name, os.X_OK):
            print(f"carapace: {sanitize_display(name)}: Permission denied", file=err)
            return None, 126
        return name, 0

    cached = state.command_hash.get(name)
    if cached is not None and _is_executable_file(cached):
        return cached, 0

    dirs, warnings = resolve_safe_path(state.get("PATH"), safe_mode=state.safe_mode)
    for warn in warnings:
        print(sanitize_display(warn), file=err)

    for directory in dirs:
        candidate = os.path.join(directory, name)
        if _is_executable_file(candidate):
            state.command_hash[name] = candidate
            return candidate, 0

    print(f"carapace: {sanitize_display(name)}: command not found", file=err)
    return None, 127


def spawn_external(
    exe_path: str,
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    cwd: str | None = None,
) -> int:
    """Fork and execve an external program with an argument list only.

    Returns:
        Child process PID in the parent.
    """
    pid = os.fork()
    if pid == 0:
        try:
            _restore_child_signals()
            if cwd is not None:
                os.chdir(cwd)
            os.execve(exe_path, list(argv), dict(env))
        except OSError:
            os._exit(126)
    return pid
