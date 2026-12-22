"""File descriptor redirections, noclobber, and pipe-based here-documents."""

from __future__ import annotations

import fcntl
import os


class RedirectError(OSError):
    """Raised when opening or duplicating a redirection target fails."""


class SavedFds:
    """Context manager that saves, redirects, and restores OS file descriptors."""

    def __init__(self) -> None:
        """Initialize an empty saved-descriptor map."""
        self._saved: dict[int, int | None] = {}

    def save(self, fd: int) -> None:
        """Save the current binding of fd if not already saved."""
        if fd in self._saved:
            return
        try:
            dup_fd = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
            self._saved[fd] = dup_fd
        except OSError:
            self._saved[fd] = None

    def restore(self) -> None:
        """Restore all saved file descriptors and close backup descriptors."""
        for fd, backup in reversed(list(self._saved.items())):
            if backup is None:
                try:
                    os.close(fd)
                except OSError:
                    pass
            else:
                try:
                    os.dup2(backup, fd)
                finally:
                    os.close(backup)
        self._saved.clear()

    def __enter__(self) -> SavedFds:
        """Enter the redirection context."""
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """Restore all saved file descriptors on exit."""
        self.restore()
