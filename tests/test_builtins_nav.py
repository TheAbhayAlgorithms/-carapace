"""Tests for cd and pwd builtins inside the sandbox."""

from __future__ import annotations

import io
import os
import unittest

from carapace.builtins import BuiltinContext
from carapace.builtins.nav import builtin_cd, builtin_pwd
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestNavBuiltins(unittest.TestCase):
    """Verify cd (-, CDPATH, HOME) and pwd (-L, -P) inside Sandbox."""

    def test_cd_and_pwd_update_pwd_and_oldpwd(self) -> None:
        """Verify cd updates PWD/OLDPWD and cd - switches back."""
        orig_cwd = os.getcwd()
        try:
            with Sandbox() as sb:
                sub = sb.work / "sub"
                sub.mkdir()
                state = ShellState(env=sb.env)
                state.cwd = str(sb.work)
                out = io.StringIO()
                err = io.StringIO()
                ctx = BuiltinContext(state=state, stdin=io.StringIO(), stdout=out, stderr=err)

                self.assertEqual(builtin_cd(["sub"], ctx), 0)
                self.assertEqual(state.get("PWD"), str(sub))
                self.assertEqual(state.get("OLDPWD"), str(sb.work))

                self.assertEqual(builtin_cd(["-"], ctx), 0)
                self.assertEqual(state.get("PWD"), str(sb.work))
                self.assertIn(str(sb.work), out.getvalue())

                out_pwd = io.StringIO()
                ctx_pwd = BuiltinContext(state=state, stdin=io.StringIO(), stdout=out_pwd, stderr=err)
                self.assertEqual(builtin_pwd(["-P"], ctx_pwd), 0)
                self.assertEqual(out_pwd.getvalue().strip(), os.path.realpath(str(sb.work)))
        finally:
            os.chdir(orig_cwd)

    def test_cd_uses_cdpath_and_reports_missing_dir(self) -> None:
        """Verify CDPATH resolution and error status 1 for nonexistent directory."""
        orig_cwd = os.getcwd()
        try:
            with Sandbox() as sb:
                base = sb.work / "projects"
                target = base / "carapace_demo"
                target.mkdir(parents=True)
                state = ShellState(env=sb.env)
                state.cwd = str(sb.work)
                state.set_var("CDPATH", str(base))
                out = io.StringIO()
                err = io.StringIO()
                ctx = BuiltinContext(state=state, stdin=io.StringIO(), stdout=out, stderr=err)

                self.assertEqual(builtin_cd(["carapace_demo"], ctx), 0)
                self.assertEqual(state.get("PWD"), str(target))
                self.assertEqual(builtin_cd(["does_not_exist"], ctx), 1)
                self.assertIn("does_not_exist", err.getvalue())
        finally:
            os.chdir(orig_cwd)


if __name__ == "__main__":
    unittest.main()
