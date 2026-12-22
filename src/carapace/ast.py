"""Abstract Syntax Tree (AST) node definitions for Carapace."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union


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


@dataclass(frozen=True)
class Subshell:
    """A subshell command group: ( body )."""

    body: CommandList
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class Group:
    """A brace command group: { body; }."""

    body: CommandList
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


CommandNode = Union[
    SimpleCommand,
    Subshell,
    Group,
    "IfClause",
    "WhileClause",
    "UntilClause",
    "ForClause",
    "CaseClause",
    "FunctionDef",
]


@dataclass(frozen=True)
class Pipeline:
    """A sequence of commands connected by | with optional ! negation."""

    commands: list[CommandNode]
    negated: bool = False
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class AndOrList:
    """Pipelines connected by && or ||."""

    first: Pipeline
    rest: list[tuple[str, Pipeline]] = field(default_factory=list)


@dataclass(frozen=True)
class ListItem:
    """A single AndOrList in a CommandList with an optional background flag (&)."""

    and_or: AndOrList
    background: bool = False


@dataclass(frozen=True)
class CommandList:
    """Top-level list of sequential or backgrounded commands."""

    items: list[ListItem] = field(default_factory=list)


@dataclass(frozen=True)
class IfClause:
    """An if/elif/else/fi conditional compound command."""

    branches: list[tuple[CommandList, CommandList]]
    else_body: CommandList | None = None
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class WhileClause:
    """A while condition do body done loop."""

    condition: CommandList
    body: CommandList
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class UntilClause:
    """An until condition do body done loop."""

    condition: CommandList
    body: CommandList
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class ForClause:
    """A for name [in words...] do body done loop."""

    name: str
    words: list[str] | None
    body: CommandList
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class CaseItem:
    """A single pattern) body ;; arm inside a case statement."""

    patterns: list[str]
    body: CommandList


@dataclass(frozen=True)
class CaseClause:
    """A case word in ... esac compound command."""

    word: str
    items: list[CaseItem] = field(default_factory=list)
    redirects: list[Redirect] = field(default_factory=list)
    line: int = 1
    column: int = 1


@dataclass(frozen=True)
class FunctionDef:
    """A shell function definition: name() body."""

    name: str
    body: CommandNode
    line: int = 1
    column: int = 1
