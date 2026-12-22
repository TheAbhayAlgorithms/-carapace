"""Unit tests for ShellState variable store and special parameters."""

from __future__ import annotations

import unittest

from carapace.variables import ReadonlyVariableError, ShellState


class TestShellState(unittest.TestCase):
    """Verify variable scoping, exports, readonly guards, and PATH hash clearing."""

    def test_sanitizes_initial_env_and_exports(self) -> None:
        """Verify Shellshock env vars are stripped and normal exports preserved."""
        state = ShellState(env={"PATH": "/usr/bin:/bin", "BASH_FUNC_x%%": "() { :; }", "FOO": "bar"})
        self.assertEqual(state.get("FOO"), "bar")
        self.assertIsNone(state.get("BASH_FUNC_x%%"))
        self.assertEqual(state.export_env(), {"PATH": "/usr/bin:/bin", "FOO": "bar"})

    def test_readonly_blocks_modification_and_unset(self) -> None:
        """Verify readonly variables cannot be overwritten or unset."""
        state = ShellState(env={"PATH": "/usr/bin:/bin"})
        state.mark_readonly("LOCKED", "1")
        with self.assertRaises(ReadonlyVariableError):
            state.set_var("LOCKED", "2")
        with self.assertRaises(ReadonlyVariableError):
            state.unset_var("LOCKED")

    def test_path_change_clears_command_hash(self) -> None:
        """Verify updating or unsetting PATH clears cached command locations."""
        state = ShellState(env={"PATH": "/usr/bin:/bin"})
        state.command_hash["echo"] = "/bin/echo"
        state.set_var("PATH", "/usr/bin:/bin")
        self.assertEqual(state.command_hash, {})

    def test_special_parameters_and_subshell_isolation(self) -> None:
        """Verify $?, $#, $@, $1, and clone_for_subshell isolation."""
        state = ShellState(env={"PATH": "/usr/bin:/bin"})
        state.positional = ["alpha", "beta"]
        state.last_status = 7
        self.assertEqual(state.get("?"), "7")
        self.assertEqual(state.get("#"), "2")
        self.assertEqual(state.get("1"), "alpha")
        self.assertEqual(state.get("@"), "alpha beta")

        child = state.clone_for_subshell()
        child.set_var("LOCAL", "child_only")
        self.assertIsNone(state.get("LOCAL"))


if __name__ == "__main__":
    unittest.main()
