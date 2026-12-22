"""Interactive PTY tests for Carapace readline editing, bracketed paste, and history."""

from __future__ import annotations

import fcntl
import os
import pty
import select
import stat
import sys
import termios
import time
import unittest

from tests.sandbox import SRC_ROOT, Sandbox


def _read_until(master_fd: int, needle: str, timeout: float = 3.0) -> str:
    """Read from master_fd until needle appears or timeout expires."""
    deadline = time.monotonic() + timeout
    buf = bytearray()
    while time.monotonic() < deadline:
        remaining = max(0.01, deadline - time.monotonic())
        ready, _, _ = select.select([master_fd], [], [], min(0.1, remaining))
        if ready:
            try:
                chunk = os.read(master_fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            text = buf.decode("utf-8", errors="replace")
            if needle in text:
                return text
    return buf.decode("utf-8", errors="replace")


def _spawn_editing_pty(sb: Sandbox, extra_env: dict[str, str] | None = None) -> tuple[int, int]:
    """Spawn interactive Carapace with TERM=xterm-256color inside Sandbox."""
    master_fd, slave_fd = pty.openpty()
    env = sb.env
    env["PYTHONPATH"] = str(SRC_ROOT)
    env["TERM"] = "xterm-256color"
    if extra_env:
        env.update(extra_env)
    pid = os.fork()
    if pid == 0:
        try:
            os.close(master_fd)
            os.setsid()
            fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
            os.dup2(slave_fd, 0)
            os.dup2(slave_fd, 1)
            os.dup2(slave_fd, 2)
            if slave_fd > 2:
                os.close(slave_fd)
            os.chdir(sb.work)
            os.execve(sys.executable, [sys.executable, "-m", "carapace"], env)
        except BaseException:
            os._exit(126)
    os.close(slave_fd)
    return master_fd, pid


class TestEditingPTY(unittest.TestCase):
    """Interactive PTY tests for bracketed paste, completion, and history privacy."""

    def test_pty_bracketed_paste_and_tab_completion(self) -> None:
        """Verify bracketed paste sequences are emitted and tab completes filenames."""
        with Sandbox() as sb:
            (sb.work / "unique_target_file.txt").write_text("ok", encoding="utf-8")
            master_fd, pid = _spawn_editing_pty(sb)
            try:
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("\x1b[?2004h", out)
                self.assertIn("carapace$ ", out)

                os.write(master_fd, b"cat unique_tar\t")
                time.sleep(0.15)
                os.write(master_fd, b"\r")
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("unique_target_file.txt", out)
                self.assertIn("ok", out)

                os.write(master_fd, b"exit 0\r")
                _read_until(master_fd, "\x1b[?2004l", timeout=2.0)
                _, status = os.waitpid(pid, 0)
                self.assertTrue(os.WIFEXITED(status))
                self.assertEqual(os.WEXITSTATUS(status), 0)
            finally:
                os.close(master_fd)

    def test_pty_prompt_no_command_sub_and_history_privacy(self) -> None:
        """Verify PS1 never executes $(...) and history ignores spaces/secrets with 0600 mode."""
        with Sandbox() as sb:
            marker = sb.work / "should_not_exist"
            master_fd, pid = _spawn_editing_pty(
                sb,
                extra_env={"PS1": f"$(touch {marker.name}) carapace$ "},
            )
            try:
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn(f"$(touch {marker.name})", out)
                self.assertFalse(marker.exists())

                os.write(master_fd, b"echo visible_cmd\r")
                _read_until(master_fd, "carapace$ ")
                os.write(master_fd, b"  echo hidden_space\r")
                _read_until(master_fd, "carapace$ ")
                os.write(master_fd, b"export API_KEY=secret123\r")
                _read_until(master_fd, "carapace$ ")

                os.write(master_fd, b"exit 0\r")
                _read_until(master_fd, "\x1b[?2004l", timeout=2.0)
                _, status = os.waitpid(pid, 0)
                self.assertEqual(os.WEXITSTATUS(status), 0)

                hist_file = sb.home / ".carapace_history"
                self.assertTrue(hist_file.exists())
                self.assertEqual(stat.S_IMODE(hist_file.stat().st_mode), 0o600)
                contents = hist_file.read_text(encoding="utf-8")
                self.assertIn("echo visible_cmd", contents)
                self.assertNotIn("hidden_space", contents)
                self.assertNotIn("secret123", contents)
            finally:
                os.close(master_fd)

    def test_pty_history_c_clears_file_and_memory(self) -> None:
        """Verify history -c in an interactive PTY wipes the 0600 history file."""
        with Sandbox() as sb:
            master_fd, pid = _spawn_editing_pty(sb)
            try:
                _read_until(master_fd, "carapace$ ")
                os.write(master_fd, b"echo before_clear\r")
                _read_until(master_fd, "carapace$ ")
                os.write(master_fd, b"history -c\r")
                _read_until(master_fd, "carapace$ ")
                os.write(master_fd, b" exit 0\r")
                _read_until(master_fd, "\x1b[?2004l", timeout=2.0)
                _, status = os.waitpid(pid, 0)
                self.assertEqual(os.WEXITSTATUS(status), 0)

                hist_file = sb.home / ".carapace_history"
                self.assertTrue(hist_file.exists())
                self.assertEqual(hist_file.read_text(encoding="utf-8"), "")
            finally:
                os.close(master_fd)


if __name__ == "__main__":
    unittest.main()
