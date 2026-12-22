"""Tests for privacy helpers and the zero-network guard."""

from __future__ import annotations

import io
import socket
import stat
import unittest

from carapace.privacy import (
    NetworkAccessError,
    format_safe_log,
    is_owner_only,
    network_guard,
    open_owner_only,
)
from carapace.repl import run_repl
from tests.sandbox import Sandbox


class TestPrivacy(unittest.TestCase):
    """Verify owner-only file permissions, safe logging, and network guard."""

    def test_open_owner_only_sets_0600_mode(self) -> None:
        """Verify files created with open_owner_only have strict 0600 permissions."""
        with Sandbox() as sb:
            secret_file = sb.home / "history"
            with open_owner_only(secret_file) as fh:
                fh.write("echo hello\n")
            mode = stat.S_IMODE(secret_file.stat().st_mode)
            self.assertEqual(mode, 0o600)
            self.assertTrue(is_owner_only(secret_file))

    def test_is_owner_only_rejects_group_or_world_readable(self) -> None:
        """Verify is_owner_only returns False if group or other permissions are set."""
        with Sandbox() as sb:
            shared = sb.work / "shared.txt"
            shared.write_text("data", encoding="utf-8")
            shared.chmod(0o644)
            self.assertFalse(is_owner_only(shared))

    def test_format_safe_log_contains_only_code_and_count(self) -> None:
        """Verify safe log formatting outputs structured code and count."""
        self.assertEqual(format_safe_log("history_skip", 3), "event=history_skip count=3")

    def test_network_guard_blocks_sockets_and_allows_repl(self) -> None:
        """Verify network_guard blocks socket creation while REPL runs with zero network."""
        with network_guard():
            with self.assertRaises(NetworkAccessError):
                socket.socket()
            code = run_repl(stdin=io.StringIO("echo ok\n"), stdout=io.StringIO())
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
