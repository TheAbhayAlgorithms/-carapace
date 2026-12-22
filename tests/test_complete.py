"""Tests for Carapace command, path, and variable tab completion."""

from __future__ import annotations

import os
import unittest

import carapace.builtins.nav  # noqa: F401
from carapace.complete import CarapaceCompleter
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestCompleter(unittest.TestCase):
    """Tests for CarapaceCompleter command, path, and variable completion."""

    def test_command_variable_and_path_completion(self) -> None:
        """Verify builtins, aliases, PATH binaries, $VAR, and file paths complete."""
        with Sandbox() as sb:
            bin_dir = sb.work / "bin"
            bin_dir.mkdir()
            tool = bin_dir / "mytool"
            tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(tool, 0o755)
            (sb.work / "notes.txt").write_text("hi", encoding="utf-8")
            (sb.work / "subdir").mkdir()

            state = ShellState(env={"HOME": str(sb.home), "PATH": str(bin_dir), "MY_VAR": "1"})
            state.cwd = str(sb.work)
            state.aliases["myalias"] = "echo"
            comp = CarapaceCompleter(state)

            cmds = comp.candidates("my", "my")
            self.assertIn("mytool", cmds)
            self.assertIn("myalias", cmds)
            self.assertIn("cd", comp.candidates("c", "c"))
            self.assertIn("cd", comp.candidates("c", "echo hi | c"))

            vars_list = comp.candidates("$MY_", "echo $MY_")
            self.assertEqual(vars_list, ["$MY_VAR"])
            self.assertEqual(comp.candidates("${MY_", "echo ${MY_"), ["${MY_VAR}"])

            paths = comp.candidates("", "cat ")
            self.assertIn("notes.txt", paths)
            self.assertIn("subdir/", paths)
            self.assertEqual(comp.complete("$MY_", 0), "$MY_VAR")
            self.assertIsNone(comp.complete("$MY_", 1))

    def test_completion_sanitizes_ansi_filenames_and_ignores_relative_path(self) -> None:
        """Verify ANSI escape filenames are sanitized and relative PATH entries are dropped."""
        with Sandbox() as sb:
            (sb.work / "evil\x1b[31mfile").write_text("x", encoding="utf-8")
            rel_bin = sb.work / "relbin"
            rel_bin.mkdir()
            rogue = rel_bin / "roguetool"
            rogue.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(rogue, 0o755)

            state = ShellState(env={"HOME": str(sb.home), "PATH": "relbin"}, safe_mode=True)
            state.cwd = str(sb.work)
            comp = CarapaceCompleter(state)

            paths = comp.candidates("evil", "cat evil")
            self.assertEqual(len(paths), 1)
            self.assertNotIn("\x1b", paths[0])

            cmds = comp.candidates("rogue", "rogue")
            self.assertEqual(cmds, [])


if __name__ == "__main__":
    unittest.main()
