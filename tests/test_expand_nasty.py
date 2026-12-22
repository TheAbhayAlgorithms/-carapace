"""Nasty filename tests for globbing and display sanitization inside Sandbox."""

from __future__ import annotations

import unittest

from carapace.expand import expand_words
from carapace.privacy import network_guard
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestNastyFilenames(unittest.TestCase):
    """Verify wildcards keep nasty filenames as single arguments and sanitize warnings."""

    def test_nasty_filenames_stay_single_arguments_and_warn_on_dash(self) -> None:
        """Verify leading dash, newline, ANSI escape, and space filenames are never re-split."""
        nasty_names = [
            "-rf",
            "line1\nline2",
            "bad\x1b[31mname",
            "two words",
        ]
        with Sandbox() as sb:
            for name in nasty_names:
                (sb.work / name).write_text("x", encoding="utf-8")

            state = ShellState(env=sb.env, safe_mode=True)
            state.cwd = str(sb.work)
            args, warnings = expand_words(["*"], state)

            self.assertEqual(sorted(args), sorted(nasty_names))
            self.assertEqual(len(args), 4)
            self.assertEqual(len(warnings), 1)
            self.assertIn("-rf", warnings[0])
            self.assertNotIn("\x1b", warnings[0])

    def test_expansion_makes_zero_network_calls_and_treats_env_as_plain_data(self) -> None:
        """Verify expansion runs under network_guard and never executes env values."""
        with Sandbox() as sb:
            marker = sb.work / "should_not_run"
            state = ShellState(env=sb.env)
            state.cwd = str(sb.work)
            state.set_var("PAYLOAD", f"$(touch {marker})")
            with network_guard():
                args, _ = expand_words(["$PAYLOAD"], state)
            self.assertEqual(args, [f"$(touch", f"{marker})"])
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
