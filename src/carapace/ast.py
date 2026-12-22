"""Abstract Syntax Tree (AST) node definitions for Carapace."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Assignment:
    """A variable assignment prefix such as FOO=bar."""

    name: str
    value: str
    line: int
    column: int


@dataclass(frozen=True)
class Redirect:
    """An I/O redirection attached to a command or compound construct."""

    fd: int | None
    op: str
    target: str
    line: int
    column: int
    heredoc_body: str | None = None
    heredoc_quoted: bool = False


@dataclass(frozen=True)
class SimpleCommand:
    """A simple command with optional assignments, words, and redirections."""

    words: list[str] = field(default_factory=list)
    assignments: list[Assignment] = field(default_factory=list)
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1
