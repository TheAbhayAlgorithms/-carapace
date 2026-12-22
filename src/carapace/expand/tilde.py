"""Tilde expansion (~ and ~/path)."""

from __future__ import annotations

from carapace.variables import ShellState


def expand_tilde(word: str, state: ShellState) -> str:
    """Expand a leading unquoted ~ or ~/path using state's HOME."""
    if not word.startswith("~"):
        return word
    home = state.get("HOME")
    if not home:
        return word
    if word == "~":
        return home
    if word.startswith("~/"):
        return f"{home}{word[1:]}"
    return word
