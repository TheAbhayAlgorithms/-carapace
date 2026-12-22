"""Core safety policies: root refusal, environment sanitization, and PATH policy."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from carapace.display import sanitize_display

SAFE_DEFAULT_PATH = "/usr/bin:/bin"
_DANGEROUS_ENV_KEYS = frozenset({"BASH_ENV", "ENV"})
_DANGEROUS_ENV_PREFIXES = ("BASH_FUNC_",)


class RootRefusalError(PermissionError):
    """Raised when Carapace is launched as root without --allow-root."""


def check_root_refusal(*, allow_root: bool, euid: int | None = None) -> None:
    """Refuse to start as root (UID 0) unless allow_root is explicitly True.

    Args:
        allow_root: Whether --allow-root was passed on the command line.
        euid: Optional effective UID override for testing; defaults to os.geteuid().

    Raises:
        RootRefusalError: If effective UID is 0 and allow_root is False.
    """
    effective_uid = os.geteuid() if euid is None else euid
    if effective_uid == 0 and not allow_root:
        raise RootRefusalError(
            "carapace: refusing to start as root without --allow-root"
        )


def sanitize_environment(raw_env: Mapping[str, str]) -> dict[str, str]:
    """Return a clean copy of environment variables as plain data only.

    Drops Shellshock-style function exports (BASH_FUNC_*), startup script hooks
    (ENV, BASH_ENV), and entries containing NUL bytes.

    Args:
        raw_env: Incoming environment mapping.

    Returns:
        Sanitized dictionary of plain string environment variables.
    """
    clean: dict[str, str] = {}
    for key, value in raw_env.items():
        if "\x00" in key or "\x00" in value:
            continue
        if key in _DANGEROUS_ENV_KEYS:
            continue
        if any(key.startswith(prefix) for prefix in _DANGEROUS_ENV_PREFIXES):
            continue
        clean[key] = value
    return clean


def resolve_safe_path(
    raw_path: str | None,
    *,
    safe_mode: bool = True,
) -> tuple[list[str], list[str]]:
    """Parse PATH into search directories according to Carapace's PATH policy.

    If PATH is unset, falls back to SAFE_DEFAULT_PATH (/usr/bin:/bin).
    In safe_mode, empty entries (which mean CWD in POSIX) and relative entries
    are ignored and produce sanitized warnings.

    Args:
        raw_path: Value of the PATH environment variable, or None if unset.
        safe_mode: Whether to strip empty and relative PATH entries.

    Returns:
        Tuple of (accepted_directories, warning_messages).
    """
    if raw_path is None:
        return SAFE_DEFAULT_PATH.split(":"), []

    entries = raw_path.split(":")
    accepted: list[str] = []
    warnings: list[str] = []

    for entry in entries:
        if entry == "":
            if safe_mode:
                warnings.append("carapace: ignoring empty PATH entry (current directory)")
            continue
        if not Path(entry).is_absolute():
            if safe_mode:
                warnings.append(
                    f"carapace: ignoring relative PATH entry {sanitize_display(entry)!r}"
                )
                continue
        accepted.append(entry)

    return accepted, warnings


_BROAD_TARGETS = frozenset({"/", "/*", "~", ".", "..", "*"})


def check_destructive_command(words: Sequence[str]) -> str | None:
    """Detect high-risk destructive command patterns for --safe confirmation."""
    if not words:
        return None
    cmd = os.path.basename(words[0])
    args = list(words[1:])

    if cmd == "rm":
        has_recursive = any(
            a == "--recursive" or (a.startswith("-") and not a.startswith("--") and ("r" in a or "R" in a))
            for a in args
        )
        targets = [a for a in args if not a.startswith("-")]
        if has_recursive and any(t in _BROAD_TARGETS or t.startswith("/dev/") for t in targets):
            return "recursive removal on broad or system target"

    if cmd.startswith("mkfs"):
        return "filesystem format command"

    if cmd == "dd" and any(a.startswith("of=/dev/") for a in args):
        return "raw block-device write"

    if cmd == "chmod" and "-R" in args and any(t == "/" for t in args):
        return "recursive chmod on root"

    return None
