"""Unit tests for the Carapace lexer."""

from __future__ import annotations

import unittest

from carapace.lexer import tokenize
from carapace.tokens import LexerError, TokenKind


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


class TestLexerQuoting(unittest.TestCase):
    """Test quotes, backslash escapes, line continuation, and nested $(...)."""

    def test_single_and_double_quotes_and_escapes(self) -> None:
        """Verify quotes and backslash escapes stay grouped in single WORD tokens."""
        tokens = tokenize(r"""echo 'a b' "c\"d" e\ f""")
        words = [t.value for t in tokens if t.kind == TokenKind.WORD]
        self.assertEqual(words, ["echo", "'a b'", r'"c\"d"', r"e\ f"])
        self.assertTrue(all(t.quoted for t in tokens if t.kind == TokenKind.WORD and t.value != "echo"))

    def test_escaped_newline_continuation(self) -> None:
        """Verify backslash-newline is removed both between and inside words."""
        tokens = tokenize("ec\\\nho \\\nhi")
        words = [(t.kind, t.value) for t in tokens]
        self.assertEqual(
            words,
            [(TokenKind.WORD, "echo"), (TokenKind.WORD, "hi"), (TokenKind.EOF, "")],
        )

    def test_nested_command_substitution_inside_double_quotes(self) -> None:
        """Verify inner quotes in "$(echo "*")" do not terminate outer double quotes."""
        tokens = tokenize('echo "$(echo "*")"')
        words = [t.value for t in tokens if t.kind == TokenKind.WORD]
        self.assertEqual(words, ["echo", '"$(echo "*")"'])

    def test_unterminated_quotes_and_command_sub_raise_lexer_error(self) -> None:
        """Verify unterminated constructs raise LexerError with line and column."""
        for bad in ["echo 'oops", 'echo "oops', "echo $(ls"]:
            with self.assertRaises(LexerError) as ctx:
                tokenize(bad)
            self.assertEqual(ctx.exception.line, 1)
            self.assertEqual(ctx.exception.column, 6)


class TestLexerHereDocs(unittest.TestCase):
    """Test here-document markers, quoted delimiters, tab stripping, and errors."""

    def test_unquoted_heredoc_collects_body(self) -> None:
        """Verify <<EOF collects body lines after the newline."""
        src = "cat <<EOF\nhello\nworld\nEOF\n"
        tokens = tokenize(src)
        bodies = [t for t in tokens if t.kind == TokenKind.HEREDOC_BODY]
        self.assertEqual(len(bodies), 1)
        self.assertEqual(bodies[0].value, "hello\nworld\n")
        self.assertFalse(bodies[0].quoted)

    def test_quoted_delimiter_and_tab_stripping(self) -> None:
        """Verify <<-'END' strips leading tabs and marks body as quoted."""
        src = "cat <<-'END'\n\t\tindented\n\tEND\n"
        tokens = tokenize(src)
        bodies = [t for t in tokens if t.kind == TokenKind.HEREDOC_BODY]
        self.assertEqual(len(bodies), 1)
        self.assertEqual(bodies[0].value, "indented\n")
        self.assertTrue(bodies[0].quoted)

    def test_unterminated_heredoc_raises_lexer_error(self) -> None:
        """Verify missing closing delimiter raises LexerError."""
        with self.assertRaises(LexerError):
            tokenize("cat <<EOF\nnever closed\n")


if __name__ == "__main__":
    unittest.main()
