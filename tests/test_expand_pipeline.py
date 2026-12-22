"""Tests for IFS field splitting, pathname globbing, and quote removal."""

from __future__ import annotations

import unittest

from carapace.executor import Executor
from carapace.expand import expand_words, remove_quotes
from carapace.parser import parse
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestExpansionPipeline(unittest.TestCase):
    """Verify POSIX expansion order: splitting, globbing, and quote removal."""

    def test_field_splitting_respects_quotes(self) -> None:
        """Verify unquoted $X splits on IFS while "$X" stays a single argument."""
        with Sandbox() as sb:
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            state.set_var("X", "one  two\tthree")

            unquoted, _ = expand_words(["$X"], state)
            quoted, _ = expand_words(['"$X"'], state)
            self.assertEqual(unquoted, ["one", "two", "three"])
            self.assertEqual(quoted, ["one  two\tthree"])

    def test_globbing_and_nested_command_sub_quoting(self) -> None:
        """Verify *.txt globs, set -f disables globbing, and "$(echo "*")" stays literal."""
        with Sandbox() as sb:
            (sb.work / "a.txt").write_text("1", encoding="utf-8")
            (sb.work / "b.txt").write_text("2", encoding="utf-8")
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)

            def runner(cmd_text: str, sub_state: ShellState) -> int:
                return Executor(sub_state).execute(parse(cmd_text))

            args, _ = expand_words(["*.txt"], state, cmd_runner=runner)
            self.assertEqual(args, ["a.txt", "b.txt"])

            nested, _ = expand_words(['"$(/bin/echo "*")"'], state, cmd_runner=runner)
            self.assertEqual(nested, ["*"])

            state.options.add("f")
            noglob_args, _ = expand_words(["*.txt"], state, cmd_runner=runner)
            self.assertEqual(noglob_args, ["*.txt"])

    def test_quote_removal_helper(self) -> None:
        """Verify remove_quotes strips quotes and backslash escapes."""
        self.assertEqual(remove_quotes(r'''"a\"b" 'c\d' e\ f'''), 'a"b c\\d e f')

    def test_end_to_end_expansion_in_sandboxed_carapace(self) -> None:
        """Verify variables, $((...)), $(...), and globs work end-to-end in Sandbox."""
        with Sandbox() as sb:
            (sb.work / "one.log").write_text("1", encoding="utf-8")
            (sb.work / "two.log").write_text("2", encoding="utf-8")
            res = sb.run_carapace(
                stdin_data=(
                    "A=3; B=4\n"
                    "echo $((A + B * 2))\n"
                    'echo "$(echo "*")"\n'
                    "echo *.log\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "11\n*\none.log two.log\n")

    def test_heredoc_expansion_unquoted_vs_quoted(self) -> None:
        """Verify <<EOF expands parameter/arithmetic substitutions while <<'EOF' stays literal."""
        with Sandbox() as sb:
            res = sb.run_carapace(
                stdin_data=(
                    "X=world\n"
                    "cat <<EOF\n"
                    "hello $X $((1 + 2)) \\$X\n"
                    "EOF\n"
                    "cat <<'EOF'\n"
                    "literal $X $((1 + 2))\n"
                    "EOF\n"
                )
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "hello world 3 $X\nliteral $X $((1 + 2))\n")


if __name__ == "__main__":
    unittest.main()
