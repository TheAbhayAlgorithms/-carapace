"""POSIX-style lexical analyzer (tokenizer) for Carapace."""

from __future__ import annotations

from carapace.tokens import LexerError, Token, TokenKind

OPERATORS: tuple[str, ...] = (
    "<<-",
    "&&",
    "||",
    ";;",
    "<<",
    ">>",
    "<&",
    ">&",
    "<>",
    "&>",
    "|",
    ";",
    "&",
    "<",
    ">",
    "(",
    ")",
)
OPERATOR_STARTS = frozenset(op[0] for op in OPERATORS)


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

    def _match_operator(self) -> str | None:
        """Return the longest matching operator at the current position, or None."""
        for op in OPERATORS:
            if self.text.startswith(op, self.pos):
                return op
        return None

    def _read_operator(self, op: str) -> Token:
        """Consume a matched operator and return an OPERATOR token."""
        start_line, start_col = self.line, self.col
        self._advance(len(op))
        return Token(TokenKind.OPERATOR, op, start_line, start_col)

    def _read_single_quoted(self, chars: list[str]) -> None:
        """Consume a single-quoted span into chars, raising LexerError if unterminated."""
        q_line, q_col = self.line, self.col
        chars.append(self._advance())
        while self.pos < self.length:
            ch = self._advance()
            chars.append(ch)
            if ch == "'":
                return
        raise LexerError("unterminated single quote", q_line, q_col)

    def _read_command_sub(self, chars: list[str]) -> None:
        """Consume $(...) tracking nested quotes and parentheses."""
        s_line, s_col = self.line, self.col
        chars.append(self._advance(2))  # consume "$("
        depth = 1
        while self.pos < self.length and depth > 0:
            ch = self._peek()
            if ch == "'":
                self._read_single_quoted(chars)
                continue
            if ch == '"':
                self._read_double_quoted(chars)
                continue
            if ch == "$" and self._peek(1) == "(":
                self._read_command_sub(chars)
                continue
            if ch == "\\":
                nxt = self._peek(1)
                if nxt == "\n":
                    self._advance(2)
                    continue
                chars.append(self._advance())
                if nxt != "":
                    chars.append(self._advance())
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            chars.append(self._advance())
        if depth != 0:
            raise LexerError("unterminated command substitution", s_line, s_col)

    def _read_double_quoted(self, chars: list[str]) -> None:
        """Consume a double-quoted span into chars, raising LexerError if unterminated."""
        q_line, q_col = self.line, self.col
        chars.append(self._advance())
        while self.pos < self.length:
            ch = self._peek()
            if ch == "$" and self._peek(1) == "(":
                self._read_command_sub(chars)
                continue
            if ch == "\\":
                nxt = self._peek(1)
                if nxt == "\n":
                    self._advance(2)
                    continue
                chars.append(self._advance())
                if nxt != "":
                    chars.append(self._advance())
                continue
            chars.append(self._advance())
            if ch == '"':
                return
        raise LexerError("unterminated double quote", q_line, q_col)

    def _read_word(self) -> Token:
        """Read a word token until unquoted whitespace, newline, or operator."""
        start_line, start_col = self.line, self.col
        chars: list[str] = []
        quoted = False
        while self.pos < self.length:
            ch = self._peek()
            if ch == "'":
                quoted = True
                self._read_single_quoted(chars)
                continue
            if ch == '"':
                quoted = True
                self._read_double_quoted(chars)
                continue
            if ch == "$" and self._peek(1) == "(":
                self._read_command_sub(chars)
                continue
            if ch == "\\":
                nxt = self._peek(1)
                if nxt == "\n":
                    self._advance(2)
                    continue
                quoted = True
                chars.append(self._advance())
                if nxt != "":
                    chars.append(self._advance())
                continue
            if ch in (" ", "\t", "\n") or ch in OPERATOR_STARTS:
                break
            chars.append(self._advance())
        word = "".join(chars)
        if not quoted and word.isdigit() and self._peek() in ("<", ">"):
            return Token(TokenKind.IO_NUMBER, word, start_line, start_col)
        return Token(TokenKind.WORD, word, start_line, start_col, quoted=quoted)

    def tokenize(self) -> list[Token]:
        """Tokenize the entire input string and append an EOF token."""
        tokens: list[Token] = []
        while self.pos < self.length:
            ch = self._peek()
            if ch == "\\" and self._peek(1) == "\n":
                self._advance(2)
                continue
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
            op = self._match_operator()
            if op is not None:
                tokens.append(self._read_operator(op))
                continue
            tokens.append(self._read_word())

        tokens.append(Token(TokenKind.EOF, "", self.line, self.col))
        return tokens


def tokenize(text: str) -> list[Token]:
    """Convenience function to tokenize shell source text."""
    return Lexer(text).tokenize()


__all__ = ["Lexer", "LexerError", "tokenize"]
