"""Safe prompt rendering for Carapace (no command execution, sanitized output)."""

from __future__ import annotations

import os
import pwd

from carapace.display import sanitize_display
from carapace.variables import ShellState

DEFAULT_PS1 = r"\u@\h:\w\$ "
DEFAULT_PS2 = "> "


def _safe_user(state: ShellState) -> str:
    """Return sanitized username from state or passwd database."""
    user = state.get("USER")
    if not user:
        try:
            user = pwd.getpwuid(os.getuid()).pw_name
        except (KeyError, AttributeError):
            user = "user"
    return sanitize_display(user)


def _safe_host() -> str:
    """Return sanitized short hostname via os.uname() without network calls."""
    try:
        host = os.uname().nodename.split(".", 1)[0]
    except AttributeError:
        host = "localhost"
    return sanitize_display(host or "localhost")


def _safe_cwd(state: ShellState, *, basename_only: bool = False) -> str:
    """Return sanitized working directory, shortening HOME prefix to ~."""
    cwd = state.cwd or os.getcwd()
    home = state.get("HOME") or ""
    display_cwd = cwd
    if home and (cwd == home or cwd.startswith(home.rstrip("/") + "/")):
        suffix = cwd[len(home.rstrip("/")) :]
        display_cwd = "~" + suffix
    if basename_only:
        if display_cwd == "~":
            return "~"
        base = os.path.basename(display_cwd.rstrip("/")) or "/"
        return sanitize_display(base)
    return sanitize_display(display_cwd)


def render_prompt(template: str | None, state: ShellState, *, fallback: str = "carapace$ ") -> str:
    """Render a PS1/PS2 prompt string safely without executing $(...) or backticks.

    Every expanded value and literal character is routed through sanitize_display()
    so malicious directory names or environment values cannot inject ANSI escapes.
    """
    if not template:
        return sanitize_display(fallback)

    out: list[str] = []
    i = 0
    n = len(template)
    while i < n:
        ch = template[i]
        if ch == "\\" and i + 1 < n:
            code = template[i + 1]
            if code == "u":
                out.append(_safe_user(state))
            elif code == "h":
                out.append(_safe_host())
            elif code == "w":
                out.append(_safe_cwd(state, basename_only=False))
            elif code == "W":
                out.append(_safe_cwd(state, basename_only=True))
            elif code == "$":
                is_root = hasattr(os, "geteuid") and os.geteuid() == 0
                out.append("#" if is_root else "$")
            elif code == "?":
                out.append(str(state.last_status))
            elif code == "n":
                out.append("\n")
            elif code == "\\":
                out.append("\\")
            else:
                out.append(sanitize_display("\\" + code))
            i += 2
            continue
        out.append(sanitize_display(ch, allow_newline=True))
        i += 1
    return "".join(out)
