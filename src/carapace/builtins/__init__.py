"""Builtin command registry separating POSIX special builtins from regular builtins."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, TextIO

from carapace.variables import ShellState

if TYPE_CHECKING:
    from carapace.ast import CommandList


class ShellExit(BaseException):
    """Raised by the exit builtin to terminate the current shell cleanly."""

    def __init__(self, code: int) -> None:
        """Initialize ShellExit with an integer exit status."""
        self.code = code
        super().__init__(f"exit {code}")


class LoopBreak(BaseException):
    """Raised by the break builtin to exit N enclosing loops."""

    def __init__(self, levels: int = 1) -> None:
        """Initialize LoopBreak with positive loop count."""
        self.levels = levels
        super().__init__(f"break {levels}")


class LoopContinue(BaseException):
    """Raised by the continue builtin to advance N enclosing loops."""

    def __init__(self, levels: int = 1) -> None:
        """Initialize LoopContinue with positive loop count."""
        self.levels = levels
        super().__init__(f"continue {levels}")


class FunctionReturn(BaseException):
    """Raised by the return builtin to exit a function or sourced script."""

    def __init__(self, code: int = 0) -> None:
        """Initialize FunctionReturn with an integer exit status."""
        self.code = code
        super().__init__(f"return {code}")


class ExecutorLike(Protocol):
    """Minimal protocol for running AST nodes from builtins like eval/source."""

    def execute(self, cmd_list: CommandList) -> int:
        """Execute a CommandList AST and return its status code."""


@dataclass
class BuiltinContext:
    """Runtime streams and state passed to every builtin invocation."""

    state: ShellState
    stdin: TextIO
    stdout: TextIO
    stderr: TextIO
    executor: ExecutorLike | None = None


BuiltinFn = Callable[[Sequence[str], BuiltinContext], int]

SPECIAL_BUILTIN_NAMES: frozenset[str] = frozenset(
    {
        "exit",
        "export",
        "unset",
        "readonly",
        "set",
        "shift",
        ".",
        "eval",
        "exec",
        "trap",
        "return",
        "break",
        "continue",
    }
)

SPECIAL_BUILTINS: dict[str, BuiltinFn] = {}
REGULAR_BUILTINS: dict[str, BuiltinFn] = {}


def register_builtin(name: str, fn: BuiltinFn, *, special: bool = False) -> None:
    """Register a builtin function as either special or regular."""
    if special or name in SPECIAL_BUILTIN_NAMES:
        SPECIAL_BUILTINS[name] = fn
    else:
        REGULAR_BUILTINS[name] = fn


def is_special_builtin(name: str) -> bool:
    """Return True if name is a registered POSIX special builtin."""
    return name in SPECIAL_BUILTINS


def lookup_builtin(name: str) -> BuiltinFn | None:
    """Look up a builtin by name, checking special builtins first."""
    return SPECIAL_BUILTINS.get(name) or REGULAR_BUILTINS.get(name)


def all_builtin_names() -> list[str]:
    """Return sorted list of all registered builtin names."""
    return sorted(set(SPECIAL_BUILTINS) | set(REGULAR_BUILTINS))
