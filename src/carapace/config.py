"""Startup configuration file safety checks."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

from carapace.display import sanitize_display
from carapace.parser import ParseError, parse
from carapace.tokens import LexerError

if TYPE_CHECKING:
    from carapace.executor import Executor


def check_rc_file_safety(
    path: Path,
    *,
    current_uid: int | None = None,
) -> tuple[bool, str | None]:
    """Verify an rc file is a regular file owned by the user and not group/world writable.

    Args:
        path: Path to the startup rc file.
        current_uid: Optional UID override for testing; defaults to os.getuid().

    Returns:
        Tuple of (is_safe, warning_message_or_none).
    """
    if not path.exists():
        return False, None

    st = path.stat()
    if not stat.S_ISREG(st.st_mode):
        return (
            False,
            f"carapace: skipping rc file {sanitize_display(str(path))}: not a regular file",
        )

    expected_uid = os.getuid() if current_uid is None else current_uid
    if st.st_uid != expected_uid:
        return (
            False,
            f"carapace: skipping rc file {sanitize_display(str(path))}: "
            "not owned by current user",
        )

    if (stat.S_IMODE(st.st_mode) & 0o022) != 0:
        return (
            False,
            f"carapace: skipping rc file {sanitize_display(str(path))}: "
            "writable by group or others",
        )

    return True, None


def default_rc_path(home: str | Path | None = None) -> Path | None:
    """Return ~/.carapacerc path if HOME is known, else None."""
    if home is not None:
        return Path(home) / ".carapacerc"
    env_home = os.environ.get("HOME")
    if env_home:
        return Path(env_home) / ".carapacerc"
    return None


def load_rc_file(
    executor: Executor,
    path: Path | None = None,
    *,
    stderr: TextIO | None = None,
) -> bool:
    """Load and execute an rc file only if it passes ownership and 0600/0644 safety checks.

    Returns:
        True if the rc file was loaded and executed, False if missing or rejected.
    """
    rc_path = path if path is not None else default_rc_path(executor.state.get("HOME"))
    if rc_path is None:
        return False

    safe, warning = check_rc_file_safety(rc_path)
    if not safe:
        if warning is not None and stderr is not None:
            print(warning, file=stderr)
        return False

    try:
        content = rc_path.read_text(encoding="utf-8")
        tree = parse(content)
        if tree.items:
            executor.execute(tree)
        return True
    except (OSError, LexerError, ParseError) as exc:
        if stderr is not None:
            print(
                f"carapace: {sanitize_display(str(rc_path))}: {sanitize_display(str(exc))}",
                file=stderr,
            )
        return False
