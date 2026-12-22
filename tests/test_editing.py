"""Unit tests for Carapace readline editing session and bracketed paste."""

from __future__ import annotations

import io
import unittest

from carapace.editing import (
    BRACKETED_PASTE_END,
    BRACKETED_PASTE_START,
    ReadlineSession,
    strip_bracketed_paste,
)
from carapace.history import HistoryStore
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class _FakeReadline:
    """Minimal mock of stdlib readline for deterministic unit testing."""

    __doc__ = "GNU readline mock"

    def __init__(self) -> None:
        self.bindings: list[str] = []
        self.delims: str = ""
        self.completer: object = None
        self.history: list[str] = []

    def parse_and_bind(self, rule: str) -> None:
        self.bindings.append(rule)

    def set_completer_delims(self, delims: str) -> None:
        self.delims = delims

    def set_completer(self, fn: object) -> None:
        self.completer = fn

    def clear_history(self) -> None:
        self.history.clear()

    def add_history(self, item: str) -> None:
        self.history.append(item)

    def get_line_buffer(self) -> str:
        return ""


class TestEditing(unittest.TestCase):
    """Tests for ReadlineSession configuration, history sync, and bracketed paste."""

    def test_configure_enables_bracketed_paste_and_reverse_search(self) -> None:
        """Verify configure() binds bracketed paste, Ctrl-R, tab completion, and loads history."""
        with Sandbox() as sb:
            hist_path = sb.home / ".carapace_history"
            store = HistoryStore(hist_path)
            store.record("echo first")
            store.record("   echo ignored")

            fake_rl = _FakeReadline()
            session = ReadlineSession(ShellState(), store, rl_module=fake_rl)
            session.configure()

            self.assertTrue(session.bracketed_paste_enabled)
            self.assertIn("set enable-bracketed-paste on", fake_rl.bindings)
            self.assertIn(r'"\C-r": reverse-search-history', fake_rl.bindings)
            self.assertIn("tab: complete", fake_rl.bindings)
            self.assertEqual(fake_rl.history, ["echo first"])
            self.assertEqual(fake_rl.completer, session.completer.complete)

            session.add_history_entry("   secret")
            session.add_history_entry("pwd")
            self.assertEqual(fake_rl.history, ["echo first", "pwd"])

    def test_strip_bracketed_paste_and_stream_fallback(self) -> None:
        """Verify bracketed paste markers are stripped and non-TTY streams fall back."""
        raw = f"{BRACKETED_PASTE_START}echo pasted{BRACKETED_PASTE_END}"
        self.assertEqual(strip_bracketed_paste(raw), "echo pasted")

        session = ReadlineSession(ShellState(), HistoryStore())
        out = io.StringIO()
        inp = io.StringIO("echo ok\n")
        self.assertEqual(session.read_line("carapace$ ", inp, out), "echo ok\n")
        self.assertEqual(out.getvalue(), "carapace$ ")


if __name__ == "__main__":
    unittest.main()
