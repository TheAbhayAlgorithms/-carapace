"""Sandboxed tests for the Carapace executor."""

from __future__ import annotations

import io
import os
import unittest

from carapace.ast import SimpleCommand
from carapace.executor import Executor, resolve_executable
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestExecutorBasics(unittest.TestCase):
    """Verify PATH lookup, command hash, fork/execve, and 126/127 exit statuses."""

    def test_resolve_executable_caches_in_command_hash_and_respects_safe_path(self) -> None:
        """Verify PATH lookup caches hits and safe_mode drops relative PATH entries."""
        with Sandbox() as sb:
            err = io.StringIO()
            state = ShellState(env={"PATH": f".:{sb.env['PATH']}"}, safe_mode=True)
            exe, status = resolve_executable("true", state, stderr=err)
            self.assertEqual(status, 0)
            self.assertIsNotNone(exe)
            self.assertIn("true", state.command_hash)
            self.assertIn("ignoring relative PATH entry", err.getvalue())

    def test_command_not_found_127_and_permission_denied_126(self) -> None:
        """Verify missing commands return 127 and non-executable files/dirs return 126."""
        with Sandbox() as sb:
            err = io.StringIO()
            state = ShellState(env=sb.env)
            exe = Executor(state, stderr=err)

            status_127 = exe.execute_simple_command(SimpleCommand(words=["definitely_missing_cmd"]))
            self.assertEqual(status_127, 127)
            self.assertIn("command not found", err.getvalue())

            non_exec = sb.work / "plain.txt"
            non_exec.write_text("hello", encoding="utf-8")
            non_exec.chmod(0o600)
            status_126 = exe.execute_simple_command(SimpleCommand(words=[str(non_exec)]))
            self.assertEqual(status_126, 126)

            dir_status = exe.execute_simple_command(SimpleCommand(words=[str(sb.work)]))
            self.assertEqual(dir_status, 126)

    def test_fork_and_execve_runs_external_command_and_sets_last_status(self) -> None:
        """Verify external commands run via fork/execve and update $?."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state, stderr=io.StringIO())
            out_file = sb.work / "ran.txt"
            status = exe.execute_simple_command(
                SimpleCommand(words=["touch", str(out_file)])
            )
            self.assertEqual(status, 0)
            self.assertEqual(state.get("?"), "0")
            self.assertTrue(out_file.exists())

            false_status = exe.execute_simple_command(SimpleCommand(words=["false"]))
            self.assertNotEqual(false_status, 0)
            self.assertEqual(state.get("?"), str(false_status))
            self.assertEqual(os.getcwd() != "", True)


class TestExecutorListsAndSubshells(unittest.TestCase):
    """Verify assignments, logical lists, negation, groups, and subshells."""

    def test_bare_assignment_persists_and_prefix_assignment_is_temporary(self) -> None:
        """Verify X=1 persists in ShellState while Y=2 cmd does not."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state, stderr=io.StringIO())
            exe.execute(parse("X=1; Y=2 true"))
            self.assertEqual(state.get("X"), "1")
            self.assertIsNone(state.get("Y"))

    def test_negation_and_short_circuit_and_or(self) -> None:
        """Verify ! inverts status and &&/|| short-circuit correctly."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state, stderr=io.StringIO())
            a_file = sb.work / "a.txt"
            b_file = sb.work / "b.txt"
            status = exe.execute(
                parse(f"! false && touch {a_file} || touch {b_file}")
            )
            self.assertEqual(status, 0)
            self.assertTrue(a_file.exists())
            self.assertFalse(b_file.exists())

    def test_group_shares_state_and_subshell_isolates_state(self) -> None:
        """Verify { ...; } mutates parent ShellState while ( ... ) isolates it."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            exe = Executor(state, stderr=io.StringIO())
            exe.execute(parse("{ IN_GROUP=yes; }"))
            self.assertEqual(state.get("IN_GROUP"), "yes")

            sub_file = sb.work / "sub.txt"
            status = exe.execute(parse(f"( IN_SUB=yes; touch {sub_file} )"))
            self.assertEqual(status, 0)
            self.assertTrue(sub_file.exists())
            self.assertIsNone(state.get("IN_SUB"))


if __name__ == "__main__":
    unittest.main()
