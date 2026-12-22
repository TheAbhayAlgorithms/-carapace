"""POSIX-style lexical analyzer (tokenizer) for Carapace."""

from __future__ import annotations

from carapace.tokens import LexerError, Token, TokenKind


class Lexer:
    """Break shell input text into a stream of typed tokens."""

    def __init__(self, text: str) -> None:
        """Initialize the lexer with source text."""
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.length = len(text)

    def _peek(self, offset: int = 0) -> str:
        """Return character at current position + offset, or empty string at EOF."""
        idx = self.pos + offset
        if idx >= self.length:
            return ""
        return self.text[idx]

    def _advance(self, count: int = 1) -> str:
        """Consume count characters, updating line and column numbers."""
        chunk = self.text[self.pos : self.pos + count]
        for ch in chunk:
            if ch == "\n":
                self.line += 1
                self.col = 1
            else:
                self.col += 1
        self.pos += count
        return chunk

    def _skip_comment(self) -> None:
        """Consume a # comment up to (but not including) the newline or EOF."""
        while self.pos < self.length and self._peek() != "\n":
            self._advance()

    def _read_word(self) -> Token:
        """Read a word token until unquoted whitespace or newline."""
        start_line, start_col = self.line, self.col
        chars: list[str] = []
        while self.pos < self.length:
            ch = self._peek()
            if ch in (" ", "\t", "\n"):
                break
            chars.append(self._advance())
        return Token(TokenKind.WORD, "".join(chars), start_line, start_col)

    def tokenize(self) -> list[Token]:
        """Tokenize the entire input string and append an EOF token."""
        tokens: list[Token] = []
        while self.pos < self.length:
            ch = self._peek()
            if ch in (" ", "\t"):
                self._advance()
                continue
            if ch == "\n":
                line, col = self.line, self.col
                self._advance()
                tokens.append(Token(TokenKind.NEWLINE, "\n", line, col))
                continue
            if ch == "#":
                self._skip_comment()
                continue
            tokens.append(self._read_word())

        tokens.append(Token(TokenKind.EOF, "", self.line, self.col))
        return tokens


def tokenize(text: str) -> list[Token]:
    """Convenience function to tokenize shell source text."""
    return Lexer(text).tokenize()


__all__ = ["Lexer", "LexerError", "tokenize"]
