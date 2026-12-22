"""Token definitions and lexer error types for Carapace."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class TokenKind(Enum):
    """Kinds of lexical tokens produced by the Carapace lexer."""

    WORD = auto()
    IO_NUMBER = auto()
    OPERATOR = auto()
    NEWLINE = auto()
    HEREDOC_BODY = auto()
    EOF = auto()


@dataclass(frozen=True)
class Token:
    """A single lexical token with source position metadata."""

    kind: TokenKind
    value: str
    line: int
    column: int
    quoted: bool = False


class LexerError(ValueError):
    """Raised when the lexer encounters invalid or unterminated input."""

    def __init__(self, message: str, line: int, column: int) -> None:
        """Initialize LexerError with source line and column."""
        self.line = line
        self.column = column
        super().__init__(f"{message} (line {line}, column {column})")
