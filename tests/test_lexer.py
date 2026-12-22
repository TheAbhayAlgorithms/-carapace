"""Unit tests for the Carapace lexer."""

from __future__ import annotations

import unittest

from carapace.lexer import tokenize
from carapace.tokens import TokenKind


class TestLexerBasics(unittest.TestCase):
    """Test basic word, comment, newline, and longest-match operator tokenization."""

    def test_words_and_newlines(self) -> None:
        """Verify words, tabs/spaces, and NEWLINE + EOF tokens."""
        tokens = tokenize("echo\thello \n pwd")
        pairs = [(t.kind, t.value) for t in tokens]
        self.assertEqual(
            pairs,
            [
                (TokenKind.WORD, "echo"),
                (TokenKind.WORD, "hello"),
                (TokenKind.NEWLINE, "\n"),
                (TokenKind.WORD, "pwd"),
                (TokenKind.EOF, ""),
            ],
        )

    def test_comments_are_ignored_until_newline(self) -> None:
        """Verify # comments are skipped while preserving the trailing newline."""
        tokens = tokenize("echo ok # ignore this\npwd")
        pairs = [(t.kind, t.value) for t in tokens]
        self.assertEqual(
            pairs,
            [
                (TokenKind.WORD, "echo"),
                (TokenKind.WORD, "ok"),
                (TokenKind.NEWLINE, "\n"),
                (TokenKind.WORD, "pwd"),
                (TokenKind.EOF, ""),
            ],
        )

    def test_longest_match_operators_and_io_number(self) -> None:
        """Verify multi-char operators win over single-char ones and IO_NUMBER is emitted."""
        tokens = tokenize("cat a>>b 2>&1&&echo ok||false;;")
        pairs = [(t.kind, t.value) for t in tokens]
        self.assertEqual(
            pairs,
            [
                (TokenKind.WORD, "cat"),
                (TokenKind.WORD, "a"),
                (TokenKind.OPERATOR, ">>"),
                (TokenKind.WORD, "b"),
                (TokenKind.IO_NUMBER, "2"),
                (TokenKind.OPERATOR, ">&"),
                (TokenKind.WORD, "1"),
                (TokenKind.OPERATOR, "&&"),
                (TokenKind.WORD, "echo"),
                (TokenKind.WORD, "ok"),
                (TokenKind.OPERATOR, "||"),
                (TokenKind.WORD, "false"),
                (TokenKind.OPERATOR, ";;"),
                (TokenKind.EOF, ""),
            ],
        )


if __name__ == "__main__":
    unittest.main()
