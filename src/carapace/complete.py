"""Tab completion for Carapace commands, filesystem paths, and variables."""

from __future__ import annotations

import os
from collections.abc import Callable

from carapace.builtins import all_builtin_names
from carapace.display import sanitize_display
from carapace.safe import resolve_safe_path
from carapace.variables import ShellState

_CMD_SEPARATORS = (";", "|", "&&", "||", "&", "(")


def _is_command_position(line_buffer: str, text: str) -> bool:
    """Return True if the token being completed is in command position."""
    prefix = line_buffer[: len(line_buffer) - len(text)] if text and line_buffer.endswith(text) else line_buffer
    stripped = prefix.rstrip()
    if not stripped:
        return True
    return any(stripped.endswith(sep) for sep in _CMD_SEPARATORS)


class CarapaceCompleter:
    """Provides readline-compatible tab completion for commands, paths, and variables."""

    def __init__(
        self,
        state: ShellState,
        *,
        line_buffer_fn: Callable[[], str] | None = None,
    ) -> None:
        """Initialize completer bound to a ShellState."""
        self.state = state
        self._line_buffer_fn = line_buffer_fn
        self._matches: list[str] = []

    def _complete_variable(self, text: str) -> list[str]:
        """Complete $VAR or ${VAR names from ShellState."""
        braced = text.startswith("${")
        prefix = text[2:] if braced else text[1:]
        names = sorted(set(self.state.vars.keys()) | {"PATH", "HOME", "PWD", "OLDPWD", "IFS"})
        results: list[str] = []
        for name in names:
            if name.startswith(prefix):
                candidate = f"${{{name}}}" if braced else f"${name}"
                results.append(candidate)
        return results

    def _complete_command(self, text: str) -> list[str]:
        """Complete builtins, aliases, and executable names from safe PATH."""
        if "/" in text:
            return self._complete_path(text, executable_only=True)
        seen: set[str] = set()
        results: list[str] = []

        for name in all_builtin_names():
            if name.startswith(text) and name not in seen:
                seen.add(name)
                results.append(name)

        for alias in sorted(self.state.aliases):
            if alias.startswith(text) and alias not in seen:
                seen.add(alias)
                results.append(alias)

        dirs, _ = resolve_safe_path(self.state.get("PATH"), safe_mode=self.state.safe_mode)
        for directory in dirs:
            try:
                entries = os.listdir(directory)
            except OSError:
                continue
            for entry in sorted(entries):
                if not entry.startswith(text) or entry in seen:
                    continue
                full = os.path.join(directory, entry)
                if os.path.isfile(full) and os.access(full, os.X_OK):
                    seen.add(entry)
                    results.append(sanitize_display(entry))
        return sorted(results)

    def _complete_path(self, text: str, *, executable_only: bool = False) -> list[str]:
        """Complete relative or ~/-prefixed filesystem paths safely."""
        if text.startswith("~/"):
            home = self.state.get("HOME") or ""
            dir_part, base_prefix = os.path.split(text[2:])
            search_dir = os.path.join(home, dir_part) if dir_part else home
            display_dir = "~/" + dir_part + ("/" if dir_part else "")
        else:
            dir_part, base_prefix = os.path.split(text)
            if os.path.isabs(dir_part):
                search_dir = dir_part
                display_dir = dir_part.rstrip("/") + "/"
            else:
                search_dir = os.path.join(self.state.cwd, dir_part) if dir_part else self.state.cwd
                display_dir = (dir_part.rstrip("/") + "/") if dir_part else ""

        try:
            entries = sorted(os.listdir(search_dir))
        except OSError:
            return []

        results: list[str] = []
        for entry in entries:
            if not base_prefix and entry.startswith("."):
                continue
            if not entry.startswith(base_prefix):
                continue
            full = os.path.join(search_dir, entry)
            is_dir = os.path.isdir(full)
            if executable_only and not is_dir and not (os.path.isfile(full) and os.access(full, os.X_OK)):
                continue
            safe_name = sanitize_display(entry)
            suffix = "/" if is_dir else ""
            results.append(f"{display_dir}{safe_name}{suffix}")
        return results

    def candidates(self, text: str, line_buffer: str | None = None) -> list[str]:
        """Return all completion candidates for text given the current line buffer."""
        buf = line_buffer if line_buffer is not None else (
            self._line_buffer_fn() if self._line_buffer_fn is not None else text
        )
        if text.startswith("$"):
            return self._complete_variable(text)
        if _is_command_position(buf, text):
            return self._complete_command(text)
        return self._complete_path(text)

    def complete(self, text: str, state_idx: int) -> str | None:
        """Readline completer callback returning match[state_idx] or None."""
        if state_idx == 0:
            self._matches = self.candidates(text)
        if state_idx < len(self._matches):
            return self._matches[state_idx]
        return None
