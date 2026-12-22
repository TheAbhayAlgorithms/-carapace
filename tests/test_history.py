"""Tests for privacy-preserving HistoryStore and history -c."""

from __future__ import annotations

import os
import stat
import unittest

from carapace.executor import Executor
from carapace.history import HistoryStore
from carapace.parser import parse
from tests.sandbox import Sandbox


class TestHistoryStore(unittest.TestCase):
    """Tests for 0600 history files, space/secret filtering, and clearing."""

    def test_creates_0600_file_and_ignores_spaces_and_secrets(self) -> None:
        """Verify leading-space commands and secret patterns are never stored."""
        with Sandbox() as sb:
            hist_path = sb.home / ".carapace_history"
            store = HistoryStore(hist_path)

            self.assertTrue(store.record("echo hello"))
            self.assertFalse(store.record("   echo secret_space"))
            self.assertFalse(store.record("export API_KEY=supersecret123"))
            self.assertFalse(store.record("curl --token=ghp_abcdefghijklmnopqrstuvwxyz1234"))
            self.assertTrue(store.record("ls -la"))

            self.assertEqual(store.entries, ["echo hello", "ls -la"])
            self.assertEqual(store.search_reverse("echo"), "echo hello")

            mode = stat.S_IMODE(hist_path.stat().st_mode)
            self.assertEqual(mode, 0o600)

            reloaded = HistoryStore(hist_path)
            self.assertEqual(reloaded.load(), ["echo hello", "ls -la"])

    def test_refuses_to_load_group_or_world_readable_history(self) -> None:
        """Verify HistoryStore ignores history files with loose permissions."""
        with Sandbox() as sb:
            hist_path = sb.home / ".carapace_history"
            hist_path.write_text("echo leaked\n", encoding="utf-8")
            os.chmod(hist_path, 0o644)

            store = HistoryStore(hist_path)
            self.assertEqual(store.load(), [])

    def test_clear_truncates_file_and_memory(self) -> None:
        """Verify HistoryStore.clear() empties both memory and backing file."""
        with Sandbox() as sb:
            hist_path = sb.home / ".carapace_history"
            state_hist: list[str] = []
            store = HistoryStore(hist_path)
            store.record("pwd", state_history=state_hist)
            self.assertEqual(len(state_hist), 1)

            store.clear(state_history=state_hist)
            self.assertEqual(store.entries, [])
            self.assertEqual(state_hist, [])
            self.assertEqual(hist_path.read_text(encoding="utf-8"), "")

    def test_builtin_history_c_clears_backing_file(self) -> None:
        """Verify running history -c via Executor clears HistoryStore and 0600 file."""
        with Sandbox() as sb:
            hist_path = sb.home / ".carapace_history"
            store = HistoryStore(hist_path)
            ex = Executor(history_store=store)
            store.record("echo one", state_history=ex.state.history_entries)
            self.assertEqual(hist_path.read_text(encoding="utf-8"), "echo one\n")

            status = ex.execute(parse("history -c"))
            self.assertEqual(status, 0)
            self.assertEqual(store.entries, [])
            self.assertEqual(ex.state.history_entries, [])
            self.assertEqual(hist_path.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
