"""Recursive-descent parser for Carapace."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.ast import (
    AndOrList,
    CommandList,
    ListItem,
    Pipeline,
    SimpleCommand,
)
from carapace.lexer import tokenize
from carapace.tokens import Token, TokenKind


class ParseError(ValueError):
    """Raised when the parser encounters invalid shell syntax."""

    def __init__(self, message: str, line: int, column: int) -> None:
        """Initialize ParseError with source line and column."""
        self.line = line
        self.column = column
        super().__init__(f"{message} (line {line}, column {column})")


class Parser:
    """Recursive-descent parser turning tokens into a Carapace AST."""

    def __init__(self, tokens: Sequence[Token]) -> None:
        """Initialize the parser with a token stream ending in EOF."""
        self.tokens = list(tokens)
        self.pos = 0

    def _peek(self, offset: int = 0) -> Token:
        """Return token at current position + offset, clamped to EOF."""
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _advance(self) -> Token:
        """Consume and return the current token."""
        tok = self._peek()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _skip_newlines(self) -> None:
        """Skip any NEWLINE tokens at the current position."""
        while self._peek().kind == TokenKind.NEWLINE:
            self._advance()

    def _parse_simple_command(self) -> SimpleCommand:
        """Parse a simple command of word tokens."""
        first = self._peek()
        words: list[str] = []
        while self._peek().kind == TokenKind.WORD:
            words.append(self._advance().value)
        if not words:
            tok = self._peek()
            raise ParseError(f"unexpected token {tok.value or tok.kind.name!r}", tok.line, tok.column)
        return SimpleCommand(words=words, line=first.line, column=first.column)

    def parse(self) -> CommandList:
        """Parse the token stream into a top-level CommandList."""
        self._skip_newlines()
        if self._peek().kind == TokenKind.EOF:
            return CommandList()
        cmd = self._parse_simple_command()
        self._skip_newlines()
        if self._peek().kind != TokenKind.EOF:
            tok = self._peek()
            raise ParseError(f"unexpected token {tok.value or tok.kind.name!r}", tok.line, tok.column)
        pipeline = Pipeline(commands=[cmd], line=cmd.line, column=cmd.column)
        return CommandList(items=[ListItem(and_or=AndOrList(first=pipeline))])


def parse(text: str) -> CommandList:
    """Lex and parse shell source text into a CommandList AST."""
    return Parser(tokenize(text)).parse()


__all__ = ["ParseError", "Parser", "parse"]
