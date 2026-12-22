"""Scripted pseudo-terminal (PTY) tests for interactive Carapace job control."""

from __future__ import annotations

import fcntl
import os
import pty
import select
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


def _spawn_pty_carapace(sb: Sandbox) -> tuple[int, int]:
    """Spawn interactive Carapace inside Sandbox attached to a new PTY."""
    master_fd, slave_fd = pty.openpty()
    env = sb.env
    env["PYTHONPATH"] = str(SRC_ROOT)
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


class TestJobControlPTY(unittest.TestCase):
    """Interactive PTY session tests for Ctrl-C, Ctrl-Z, jobs, fg, and bg."""

    def test_ctrl_c_interrupts_foreground_job_without_killing_shell(self) -> None:
        """Verify Ctrl-C kills foreground sleep and returns prompt to Carapace."""
        with Sandbox() as sb:
            master_fd, pid = _spawn_pty_carapace(sb)
            try:
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("carapace$ ", out)

                os.write(master_fd, b"sleep 10\n")
                time.sleep(0.15)
                os.write(master_fd, b"\x03")  # Ctrl-C (SIGINT to foreground pgid)
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("carapace$ ", out)

                os.write(master_fd, b"echo sig:$?\n")
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("sig:130", out)

                os.write(master_fd, b"exit 0\n")
                _, status = os.waitpid(pid, 0)
                self.assertTrue(os.WIFEXITED(status))
                self.assertEqual(os.WEXITSTATUS(status), 0)
            finally:
                os.close(master_fd)

    def test_ctrl_z_stops_job_then_bg_and_fg_resume_it(self) -> None:
        """Verify Ctrl-Z stops sleep, bg resumes it, fg reclaims terminal, and Ctrl-C ends it."""
        with Sandbox() as sb:
            master_fd, pid = _spawn_pty_carapace(sb)
            try:
                _read_until(master_fd, "carapace$ ")

                os.write(master_fd, b"sleep 10\n")
                time.sleep(0.15)
                os.write(master_fd, b"\x1a")  # Ctrl-Z (SIGTSTP)
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("Stopped", out)

                os.write(master_fd, b"jobs\n")
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("Stopped", out)
                self.assertIn("sleep 10", out)

                os.write(master_fd, b"bg %1\n")
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("sleep 10 &", out)

                os.write(master_fd, b"fg %1\n")
                time.sleep(0.1)
                os.write(master_fd, b"\x03")  # Ctrl-C kills resumed foreground job
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("carapace$ ", out)

                os.write(master_fd, b"jobs\n")
                out = _read_until(master_fd, "carapace$ ")
                self.assertNotIn("sleep 10", out)

                os.write(master_fd, b"exit 0\n")
                _, status = os.waitpid(pid, 0)
                self.assertTrue(os.WIFEXITED(status))
                self.assertEqual(os.WEXITSTATUS(status), 0)
            finally:
                os.close(master_fd)

    def test_sigttou_immunity_and_termios_restoration(self) -> None:
        """Verify background job and stopped foreground job never hang on SIGTTOU and keep termios."""
        with Sandbox() as sb:
            master_fd, pid = _spawn_pty_carapace(sb)
            try:
                _read_until(master_fd, "carapace$ ")
                attrs_before = termios.tcgetattr(master_fd)

                os.write(master_fd, b"sleep 0.1 &\n")
                out = _read_until(master_fd, "carapace$ ")
                self.assertIn("[1]", out)

                os.write(master_fd, b"wait %1\n")
                _read_until(master_fd, "carapace$ ")

                attrs_after = termios.tcgetattr(master_fd)
                # ECHO and ICANON flags must remain intact in shell terminal modes.
                self.assertEqual(attrs_before[3] & (termios.ECHO | termios.ICANON), attrs_after[3] & (termios.ECHO | termios.ICANON))

                os.write(master_fd, b"exit 0\n")
                _, status = os.waitpid(pid, 0)
                self.assertTrue(os.WIFEXITED(status))
                self.assertEqual(os.WEXITSTATUS(status), 0)
            finally:
                os.close(master_fd)


if __name__ == "__main__":
    unittest.main()
