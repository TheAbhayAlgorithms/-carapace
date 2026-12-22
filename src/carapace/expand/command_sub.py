"""Command substitution $(...) via pipes and forked subshells."""

from __future__ import annotations

import os
from collections.abc import Callable

from carapace.variables import ShellState


def run_command_substitution(
    command_text: str,
    state: ShellState,
    runner: Callable[[str, ShellState], int],
) -> tuple[str, int]:
    """Execute command_text in a forked subshell, capturing stdout via an OS pipe.

    Args:
        command_text: Shell source inside $(...).
        state: Current ShellState (cloned for isolation).
        runner: Callable taking (command_text, subshell_state) -> exit_code.

    Returns:
        Tuple of (stdout_without_trailing_newlines, exit_status).
    """
    r_fd, w_fd = os.pipe()
    os.set_inheritable(r_fd, False)
    os.set_inheritable(w_fd, False)

    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        try:
            if w_fd != 1:
                os.dup2(w_fd, 1)
                os.close(w_fd)
            sub_state = state.clone_for_subshell()
            code = runner(command_text, sub_state)
            os._exit(code)
        except BaseException:
            os._exit(1)

    os.close(w_fd)
    chunks: list[bytes] = []
    try:
        while True:
            data = os.read(r_fd, 4096)
            if not data:
                break
            chunks.append(data)
    finally:
        os.close(r_fd)

    _, raw_status = os.waitpid(pid, 0)
    exit_code = (
        os.WEXITSTATUS(raw_status)
        if os.WIFEXITED(raw_status)
        else 128 + os.WTERMSIG(raw_status)
    )
    output = b"".join(chunks).decode("utf-8", errors="replace").rstrip("\n")
    return output, exit_code
