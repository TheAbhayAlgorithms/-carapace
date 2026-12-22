"""Parser fuzz tests proving no unhandled crashes on arbitrary input."""

from __future__ import annotations

import random
import unittest

from carapace.ast import CommandList
from carapace.parser import ParseError, parse
from carapace.tokens import LexerError

_FRAGMENTS = [
    "echo",
    "a=1",
    "if",
    "then",
    "elif",
    "else",
    "fi",
    "while",
    "until",
    "for",
    "in",
    "do",
    "done",
    "case",
    "esac",
    "|",
    "||",
    "&&",
    ";",
    ";;",
    "&",
    "(",
    ")",
    "{",
    "}",
    "!",
    ">",
    ">>",
    "<",
    "<<",
    "<<-",
    "2>&1",
    "\n",
    "'q'",
    '"dq"',
    "$(x)",
    "#c\n",
    "\\",
    "\x00",
    "\x1b",
]


class TestParserFuzz(unittest.TestCase):
    """Fuzz the lexer + parser with random token sequences and raw bytes."""

    def test_parser_never_crashes_on_random_fragment_sequences(self) -> None:
        """Feed 1500 seeded random shell inputs and allow only CommandList or syntax errors."""
        rng = random.Random(20261222)
        for _ in range(1500):
            length = rng.randint(0, 16)
            src = " ".join(rng.choice(_FRAGMENTS) for _ in range(length))
            try:
                result = parse(src)
                self.assertIsInstance(result, CommandList)
            except (LexerError, ParseError):
                pass

    def test_parser_never_crashes_on_random_ascii_strings(self) -> None:
        """Feed 500 random printable/control ASCII strings into parse()."""
        rng = random.Random(42)
        alphabet = "abc123 \t\n;|&<>()'\"\\$#!{}[]"
        for _ in range(500):
            src = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
            try:
                result = parse(src)
                self.assertIsInstance(result, CommandList)
            except (LexerError, ParseError):
                pass


if __name__ == "__main__":
    unittest.main()
