"""Tests for export, unset, readonly, set, and shift builtins."""

from __future__ import annotations

import io
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.vars import (
    builtin_export,
    builtin_readonly,
    builtin_set,
    builtin_shift,
    builtin_unset,
)
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestVarBuiltins(unittest.TestCase):
    """Verify export, unset, readonly, set, and shift."""

    def test_export_unset_and_readonly(self) -> None:
        """Verify export, unset, and readonly protect locked variables."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            out = io.StringIO()
            err = io.StringIO()
            ctx = BuiltinContext(state, io.StringIO(), out, err)

            self.assertEqual(builtin_export(["FOO=bar"], ctx), 0)
            self.assertEqual(state.export_env()["FOO"], "bar")
            self.assertEqual(builtin_unset(["FOO"], ctx), 0)
            self.assertNotIn("FOO", state.vars)

            self.assertEqual(builtin_readonly(["CONST=42"], ctx), 0)
            self.assertEqual(builtin_unset(["CONST"], ctx), 1)
            self.assertEqual(builtin_export(["CONST=99"], ctx), 1)

    def test_set_options_and_shift(self) -> None:
        """Verify set -e/-o pipefail/+e/-- args and shift."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            ctx = BuiltinContext(state, io.StringIO(), io.StringIO(), io.StringIO())

            self.assertEqual(builtin_set(["-eu", "-o", "pipefail"], ctx), 0)
            self.assertTrue({"e", "u", "pipefail"} <= state.options)
            self.assertEqual(builtin_set(["+e", "--", "a", "b", "c"], ctx), 0)
            self.assertNotIn("e", state.options)
            self.assertEqual(state.positional, ["a", "b", "c"])

            self.assertEqual(builtin_shift(["2"], ctx), 0)
            self.assertEqual(state.positional, ["c"])
            self.assertEqual(builtin_shift(["5"], ctx), 1)


if __name__ == "__main__":
    unittest.main()
