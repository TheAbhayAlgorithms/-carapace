"""Tests for Carapace safe prompt rendering."""

from __future__ import annotations

import unittest

from carapace.privacy import network_guard
from carapace.prompt import render_prompt
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestPromptRenderer(unittest.TestCase):
    """Tests for render_prompt escapes, ~ shortening, and security invariants."""

    def test_prompt_escapes_and_home_shortening(self) -> None:
        """Verify \\u, \\w, \\W, \\?, and \\$ render cleanly without network calls."""
        with Sandbox() as sb:
            sub = sb.home / "proj"
            sub.mkdir()
            state = ShellState(env={"HOME": str(sb.home), "USER": "alice"})
            state.cwd = str(sub)
            state.last_status = 7

            with network_guard():
                rendered = render_prompt(r"\u:\w (\W) [\?]\$ ", state)
            self.assertEqual(rendered, "alice:~/proj (proj) [7]$ ")

    def test_prompt_sanitizes_ansi_and_never_executes_command_sub(self) -> None:
        """Verify malicious cwd/PS1 escapes are neutralized and $(...) is not executed."""
        with Sandbox() as sb:
            marker = sb.work / "pwned"
            evil_dir = sb.work / "dir\x1b[31mred"
            evil_dir.mkdir()
            state = ShellState(env={"HOME": str(sb.home), "USER": "bob\x1b[2J"})
            state.cwd = str(evil_dir)

            rendered = render_prompt(rf"\u \w $(touch {marker.name}) ", state)
            self.assertNotIn("\x1b", rendered)
            self.assertIn(f"$(touch {marker.name})", rendered)
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
