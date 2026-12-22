"""Startup configuration file safety checks."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from carapace.display import sanitize_display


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
