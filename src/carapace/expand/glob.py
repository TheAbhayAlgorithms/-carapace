"""Pathname expansion (globbing) with noglob and safe-mode dash warnings."""

from __future__ import annotations

import glob as _py_glob
import os

from carapace.display import sanitize_display
from carapace.expand.split import WordSegment

_GLOB_CHARS = frozenset("*?[")


def _build_glob_pattern(segments: list[WordSegment]) -> tuple[str, bool]:
    """Build a glob pattern string, escaping quoted metacharacters."""
    parts: list[str] = []
    has_unquoted_glob = False
    for seg in segments:
        if seg.quoted:
            parts.append(_py_glob.escape(seg.text))
        else:
            for ch in seg.text:
                if ch in _GLOB_CHARS:
                    has_unquoted_glob = True
            parts.append(seg.text)
    return "".join(parts), has_unquoted_glob


def expand_glob_field(
    segments: list[WordSegment],
    *,
    cwd: str,
    noglob: bool = False,
    safe_mode: bool = False,
) -> tuple[list[str], list[str]]:
    """Expand a field via pathname globbing, keeping each match as one argument.

    Returns:
        Tuple of (expanded_arguments, safe_mode_warnings).
    """
    literal = "".join(seg.text for seg in segments)
    pattern, has_glob = _build_glob_pattern(segments)
    if noglob or not has_glob:
        return [literal], []

    is_abs = os.path.isabs(pattern)
    search_pat = pattern if is_abs else os.path.join(cwd, pattern)
    raw_matches = sorted(_py_glob.glob(search_pat))
    if not raw_matches:
        return [literal], []

    if not is_abs:
        prefix = cwd.rstrip(os.sep) + os.sep
        matches = [m[len(prefix) :] if m.startswith(prefix) else m for m in raw_matches]
    else:
        matches = raw_matches

    warnings: list[str] = []
    if safe_mode:
        dash_names = [m for m in matches if os.path.basename(m).startswith("-")]
        if dash_names:
            shown = ", ".join(sanitize_display(name) for name in dash_names[:3])
            warnings.append(
                f"carapace: warning: wildcard expanded to dash-leading name(s): {shown}"
            )
    return matches, warnings
