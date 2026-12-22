"""Tests for echo, printf, and read builtins."""

from __future__ import annotations

import io
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.io import builtin_echo, builtin_printf, builtin_read
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestIOBuiltins(unittest.TestCase):
    """Verify echo, printf, and read (-r, -s)."""

    def test_echo_flags(self) -> None:
        """Verify echo -n suppresses newline and -e interprets escapes."""
        with Sandbox() as sb:
            out = io.StringIO()
            ctx = BuiltinContext(ShellState(env=sb.env), io.StringIO(), out, io.StringIO())
            self.assertEqual(builtin_echo(["-ne", r"hi\tthere"], ctx), 0)
            self.assertEqual(out.getvalue(), "hi\tthere")

    def test_printf_formatting(self) -> None:
        """Verify printf formats strings and integers and rejects invalid numbers."""
        with Sandbox() as sb:
            out = io.StringIO()
            err = io.StringIO()
            ctx = BuiltinContext(ShellState(env=sb.env), io.StringIO(), out, err)
            self.assertEqual(builtin_printf([r"%s=%03d\n", "x", "7"], ctx), 0)
            self.assertEqual(out.getvalue(), "x=007\n")
            self.assertEqual(builtin_printf(["%d", "not_a_num"], ctx), 1)

    def test_read_raw_silent_and_field_splitting(self) -> None:
        """Verify read -r keeps backslashes, -s works non-TTY, and multi-var splits."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            ctx_r = BuiltinContext(
                state, io.StringIO("a\\nb\n"), io.StringIO(), io.StringIO()
            )
            self.assertEqual(builtin_read(["-r", "LINE"], ctx_r), 0)
            self.assertEqual(state.get("LINE"), "a\\nb")

            ctx_s = BuiltinContext(
                state, io.StringIO("secret_pass\n"), io.StringIO(), io.StringIO()
            )
            self.assertEqual(builtin_read(["-s", "PW"], ctx_s), 0)
            self.assertEqual(state.get("PW"), "secret_pass")

            ctx_split = BuiltinContext(
                state, io.StringIO("one two three\n"), io.StringIO(), io.StringIO()
            )
            self.assertEqual(builtin_read(["A", "B"], ctx_split), 0)
            self.assertEqual(state.get("A"), "one")
            self.assertEqual(state.get("B"), "two three")

            ctx_eof = BuiltinContext(state, io.StringIO(""), io.StringIO(), io.StringIO())
            self.assertEqual(builtin_read(["X"], ctx_eof), 1)


if __name__ == "__main__":
    unittest.main()
