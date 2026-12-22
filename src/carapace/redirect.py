"""File descriptor redirections, noclobber, and pipe-based here-documents."""

from __future__ import annotations

import fcntl
import os
from collections.abc import Sequence

from carapace.ast import Redirect
from carapace.display import sanitize_display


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


def _resolve_target(target: str, cwd: str | None) -> str:
    """Resolve a redirection target path relative to cwd if not absolute."""
    if cwd is not None and not os.path.isabs(target):
        return os.path.join(cwd, target)
    return target


def _open_file_for_op(op: str, path: str, *, noclobber: bool) -> int:
    """Open a redirection target file and return a new close-on-exec fd."""
    if op == ">":
        if noclobber and os.path.isfile(path):
            raise RedirectError(
                f"{sanitize_display(path)}: cannot overwrite existing file (noclobber)"
            )
        flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if noclobber and not os.path.exists(path) else os.O_TRUNC)
        return os.open(path, flags, 0o666)
    if op == ">>":
        return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o666)
    if op == "<":
        return os.open(path, os.O_RDONLY)
    if op == "<>":
        return os.open(path, os.O_RDWR | os.O_CREAT, 0o666)
    raise RedirectError(f"unsupported redirection operator: {op}")


_PIPE_INLINE_LIMIT = 65536


def _open_heredoc_pipe(body: str) -> int:
    """Create a pipe containing body without using temporary files, returning read fd."""
    payload = body.encode("utf-8")
    r_fd, w_fd = os.pipe()
    os.set_inheritable(r_fd, False)
    os.set_inheritable(w_fd, False)
    if len(payload) <= _PIPE_INLINE_LIMIT:
        try:
            view = memoryview(payload)
            written = 0
            while written < len(payload):
                written += os.write(w_fd, view[written:])
        finally:
            os.close(w_fd)
        return r_fd

    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        try:
            view = memoryview(payload)
            written = 0
            while written < len(payload):
                written += os.write(w_fd, view[written:])
        except OSError:
            pass
        finally:
            os.close(w_fd)
            os._exit(0)
    os.close(w_fd)
    return r_fd


def apply_redirects(
    redirects: Sequence[Redirect],
    saved: SavedFds,
    *,
    noclobber: bool = False,
    cwd: str | None = None,
) -> None:
    """Apply AST redirections to the current process, recording originals in saved."""
    for redir in redirects:
        default_fd = 0 if redir.op in ("<", "<>", "<<", "<<-", "<&") else 1
        target_fd = default_fd if redir.fd is None else redir.fd
        if redir.op in (">", ">>", "<", "<>"):
            path = _resolve_target(redir.target, cwd)
            try:
                opened = _open_file_for_op(redir.op, path, noclobber=noclobber)
            except OSError as exc:
                if isinstance(exc, RedirectError):
                    raise
                raise RedirectError(
                    f"{sanitize_display(redir.target)}: {sanitize_display(exc.strerror or str(exc))}"
                ) from exc
            try:
                saved.save(target_fd)
                if opened != target_fd:
                    os.dup2(opened, target_fd)
            finally:
                if opened != target_fd:
                    os.close(opened)
        elif redir.op in (">&", "<&"):
            saved.save(target_fd)
            if redir.target == "-":
                try:
                    os.close(target_fd)
                except OSError:
                    pass
                continue
            try:
                src_fd = int(redir.target)
            except ValueError as exc:
                raise RedirectError(
                    f"{sanitize_display(redir.target)}: ambiguous redirect"
                ) from exc
            try:
                os.dup2(src_fd, target_fd)
            except OSError as exc:
                raise RedirectError(
                    f"{src_fd}: {sanitize_display(exc.strerror or 'Bad file descriptor')}"
                ) from exc
        elif redir.op == "&>":
            path = _resolve_target(redir.target, cwd)
            try:
                opened = _open_file_for_op(">", path, noclobber=noclobber)
            except OSError as exc:
                if isinstance(exc, RedirectError):
                    raise
                raise RedirectError(
                    f"{sanitize_display(redir.target)}: {sanitize_display(exc.strerror or str(exc))}"
                ) from exc
            try:
                saved.save(1)
                saved.save(2)
                os.dup2(opened, 1)
                os.dup2(opened, 2)
            finally:
                if opened not in (1, 2):
                    os.close(opened)
        elif redir.op in ("<<", "<<-"):
            body = redir.heredoc_body or ""
            r_fd = _open_heredoc_pipe(body)
            try:
                saved.save(target_fd)
                if r_fd != target_fd:
                    os.dup2(r_fd, target_fd)
            finally:
                if r_fd != target_fd:
                    os.close(r_fd)
