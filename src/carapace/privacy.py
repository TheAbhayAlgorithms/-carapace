"""Privacy helpers: owner-only file creation, zero-network guard, and safe logging."""

from __future__ import annotations

import os
import socket
import stat
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any

OWNER_ONLY_FILE_MODE = 0o600
RESTRICTIVE_UMASK = 0o077


class NetworkAccessError(RuntimeError):
    """Raised when code attempts a network call under the test-time network guard."""


def open_owner_only(
    path: Path,
    *,
    append: bool = True,
    encoding: str = "utf-8",
) -> IO[str]:
    """Open or create a file with strict 0600 permissions under a 0077 umask.

    Args:
        path: Target file path.
        append: If True, open for appending; otherwise truncate/write.
        encoding: Text encoding for the returned file object.

    Returns:
        Opened writable text stream.
    """
    flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if append else os.O_TRUNC)
    prev_umask = os.umask(RESTRICTIVE_UMASK)
    try:
        fd = os.open(path, flags, OWNER_ONLY_FILE_MODE)
    finally:
        os.umask(prev_umask)
    os.chmod(path, OWNER_ONLY_FILE_MODE)
    return os.fdopen(fd, "a" if append else "w", encoding=encoding)


def is_owner_only(path: Path) -> bool:
    """Return True if path is owned by current uid and inaccessible to group/others."""
    st = path.stat()
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        return False
    return (stat.S_IMODE(st.st_mode) & 0o077) == 0


def format_safe_log(code: str, count: int = 1) -> str:
    """Format a log entry containing only an event code and count (never env values)."""
    return f"event={code} count={count}"


@contextmanager
def network_guard() -> Iterator[None]:
    """Block socket and HTTP client calls to prove Carapace makes zero network calls."""

    def _blocked(*args: Any, **kwargs: Any) -> Any:
        raise NetworkAccessError("Carapace itself must never make network calls")

    orig_socket = socket.socket
    orig_create_conn = socket.create_connection
    orig_urlopen = urllib.request.urlopen
    socket.socket = _blocked  # type: ignore[misc]
    socket.create_connection = _blocked
    urllib.request.urlopen = _blocked
    try:
        yield
    finally:
        socket.socket = orig_socket  # type: ignore[misc]
        socket.create_connection = orig_create_conn
        urllib.request.urlopen = orig_urlopen
