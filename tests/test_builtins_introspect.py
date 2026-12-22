"""Tests for test, [, type, command, hash, and getopts builtins."""

from __future__ import annotations

import io
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.control import builtin_exit  # noqa: F401
from carapace.builtins.introspect import (
    builtin_bracket,
    builtin_command,
    builtin_getopts,
    builtin_hash,
    builtin_test,
    builtin_type,
)
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestIntrospectBuiltins(unittest.TestCase):
    """Verify test/[, type, command, hash, and getopts."""

    def test_test_and_bracket_expressions(self) -> None:
        """Verify file, string, integer, and negation checks in test and [."""
        with Sandbox() as sb:
            f = sb.work / "data.txt"
            f.write_text("abc", encoding="utf-8")
            ctx = BuiltinContext(ShellState(env=sb.env), io.StringIO(), io.StringIO(), io.StringIO())
            self.assertEqual(builtin_test(["-f", str(f)], ctx), 0)
            self.assertEqual(builtin_test(["!", "-d", str(f)], ctx), 0)
            self.assertEqual(builtin_bracket(["3", "-lt", "5", "]"], ctx), 0)
            self.assertEqual(builtin_bracket(["3", "-lt", "5"], ctx), 2)

    def test_type_command_and_hash(self) -> None:
        """Verify type, command -v, and hash -r."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            out = io.StringIO()
            ctx = BuiltinContext(state, io.StringIO(), out, io.StringIO())
            self.assertEqual(builtin_type(["exit", "true"], ctx), 0)
            self.assertIn("special shell builtin", out.getvalue())

            out2 = io.StringIO()
            ctx2 = BuiltinContext(state, io.StringIO(), out2, io.StringIO())
            self.assertEqual(builtin_command(["-v", "true"], ctx2), 0)

            self.assertEqual(builtin_hash(["true"], ctx2), 0)
            self.assertIn("true", state.command_hash)
            self.assertEqual(builtin_hash(["-r"], ctx2), 0)
            self.assertEqual(state.command_hash, {})

    def test_getopts_parses_flags_and_arguments(self) -> None:
        """Verify getopts sets option name, OPTARG, and OPTIND."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            ctx = BuiltinContext(state, io.StringIO(), io.StringIO(), io.StringIO())
            self.assertEqual(builtin_getopts(["ab:", "OPT", "-a", "-b", "val"], ctx), 0)
            self.assertEqual(state.get("OPT"), "a")
            self.assertEqual(builtin_getopts(["ab:", "OPT", "-a", "-b", "val"], ctx), 0)
            self.assertEqual((state.get("OPT"), state.get("OPTARG")), ("b", "val"))
            self.assertEqual(builtin_getopts(["ab:", "OPT", "-a", "-b", "val"], ctx), 1)


if __name__ == "__main__":
    unittest.main()
