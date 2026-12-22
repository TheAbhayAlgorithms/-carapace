"""Shell variable store, environment exports, readonly guards, and special parameters."""

from __future__ import annotations

import os
from collections.abc import Mapping

from carapace.safe import SAFE_DEFAULT_PATH, sanitize_environment


class ReadonlyVariableError(PermissionError):
    """Raised when attempting to modify or unset a readonly shell variable."""


class ShellState:
    """Holds mutable runtime state for a Carapace shell instance."""

    def __init__(
        self,
        env: Mapping[str, str] | None = None,
        *,
        safe_mode: bool = False,
        shell_name: str = "carapace",
    ) -> None:
        """Initialize shell variables from a sanitized environment mapping."""
        raw = os.environ if env is None else env
        clean = sanitize_environment(raw)
        if "PATH" not in clean:
            clean["PATH"] = SAFE_DEFAULT_PATH

        self.vars: dict[str, str] = dict(clean)
        self.exported: set[str] = set(clean.keys())
        self.readonly: set[str] = set()
        self.safe_mode = safe_mode
        self.shell_name = shell_name
        self.positional: list[str] = []
        self.last_status: int = 0
        self.shell_pid: int = os.getpid()
        self.last_bg_pid: int | None = None
        self.options: set[str] = set()
        self.command_hash: dict[str, str] = {}
        self.aliases: dict[str, str] = {}
        self.traps: dict[str, str] = {}
        self.history_entries: list[str] = []
        self.cwd: str = os.getcwd()
        self.functions: dict[str, object] = {}
        self.local_scopes: list[dict[str, tuple[bool, str | None, bool]]] = []

    def get(self, name: str, default: str | None = None) -> str | None:
        """Return a shell or special parameter value, or default if unset."""
        if name == "?":
            return str(self.last_status)
        if name == "$":
            return str(self.shell_pid)
        if name == "!":
            return "" if self.last_bg_pid is None else str(self.last_bg_pid)
        if name == "#":
            return str(len(self.positional))
        if name == "0":
            return self.shell_name
        if name in ("@", "*"):
            return " ".join(self.positional)
        if name == "-":
            return "".join(sorted(self.options))
        if name.isdigit():
            idx = int(name)
            if 1 <= idx <= len(self.positional):
                return self.positional[idx - 1]
            return default
        return self.vars.get(name, default)

    def set_var(self, name: str, value: str, *, export: bool = False) -> None:
        """Set a shell variable, enforcing readonly protection and clearing hash on PATH."""
        if name in self.readonly:
            raise ReadonlyVariableError(f"{name}: readonly variable")
        if name == "PATH":
            self.command_hash.clear()
        self.vars[name] = value
        if export:
            self.exported.add(name)

    def export_var(self, name: str, value: str | None = None) -> None:
        """Mark a variable for export, optionally setting its value first."""
        if value is not None:
            self.set_var(name, value, export=True)
        else:
            self.exported.add(name)

    def unset_var(self, name: str) -> None:
        """Remove a variable unless it is marked readonly."""
        if name in self.readonly:
            raise ReadonlyVariableError(f"{name}: readonly variable")
        if name == "PATH":
            self.command_hash.clear()
        self.vars.pop(name, None)
        self.exported.discard(name)

    def push_local_scope(self) -> None:
        """Push a new local-variable frame for a function call."""
        self.local_scopes.append({})

    def pop_local_scope(self) -> None:
        """Restore variables shadowed in the current local-variable frame."""
        if not self.local_scopes:
            return
        frame = self.local_scopes.pop()
        for name, (existed, old_val, was_exported) in frame.items():
            if existed and old_val is not None:
                self.vars[name] = old_val
                if was_exported:
                    self.exported.add(name)
                else:
                    self.exported.discard(name)
            else:
                self.vars.pop(name, None)
                self.exported.discard(name)
            if name == "PATH":
                self.command_hash.clear()

    def declare_local(self, name: str, value: str | None = None) -> None:
        """Declare a variable local to the active function scope."""
        if not self.local_scopes:
            raise RuntimeError("local: can only be used in a function")
        frame = self.local_scopes[-1]
        if name not in frame:
            existed = name in self.vars
            old_val = self.vars.get(name)
            was_exported = name in self.exported
            frame[name] = (existed, old_val, was_exported)
        if value is not None:
            self.set_var(name, value)

    def mark_readonly(self, name: str, value: str | None = None) -> None:
        """Mark a variable as readonly, optionally assigning a value first."""
        if value is not None:
            self.set_var(name, value)
        self.readonly.add(name)

    def export_env(self, overrides: Mapping[str, str] | None = None) -> dict[str, str]:
        """Build a plain-data environment dictionary for child processes."""
        env = {k: self.vars[k] for k in self.exported if k in self.vars}
        if overrides:
            env.update(overrides)
        return env

    def clone_for_subshell(self) -> ShellState:
        """Return an isolated copy of ShellState for subshell execution."""
        child = ShellState(
            env={},
            safe_mode=self.safe_mode,
            shell_name=self.shell_name,
        )
        child.vars = dict(self.vars)
        child.exported = set(self.exported)
        child.readonly = set(self.readonly)
        child.positional = list(self.positional)
        child.last_status = self.last_status
        child.shell_pid = self.shell_pid
        child.last_bg_pid = self.last_bg_pid
        child.options = set(self.options)
        child.command_hash = dict(self.command_hash)
        child.aliases = dict(self.aliases)
        child.traps = dict(self.traps)
        child.history_entries = list(self.history_entries)
        child.cwd = self.cwd
        child.functions = dict(self.functions)
        child.local_scopes = []
        return child
