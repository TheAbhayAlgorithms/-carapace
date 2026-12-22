"""Stdlib readline integration with bracketed paste, reverse search, and completion."""

from __future__ import annotations

import os
import readline
import signal
import sys
from collections.abc import Callable
from typing import TextIO

from carapace.complete import CarapaceCompleter
from carapace.history import HistoryStore
from carapace.jobs import JOB_CONTROL_SIGNALS
from carapace.variables import ShellState

BRACKETED_PASTE_ENABLE = "\x1b[?2004h"
BRACKETED_PASTE_DISABLE = "\x1b[?2004l"
BRACKETED_PASTE_START = "\x1b[200~"
BRACKETED_PASTE_END = "\x1b[201~"


def strip_bracketed_paste(text: str) -> str:
    """Remove bracketed paste start/end markers from pasted text."""
    return text.replace(BRACKETED_PASTE_START, "").replace(BRACKETED_PASTE_END, "")


class ReadlineSession:
    """Configures Python stdlib readline for Carapace interactive editing."""

    def __init__(
        self,
        state: ShellState,
        history_store: HistoryStore,
        *,
        rl_module: object | None = None,
    ) -> None:
        """Initialize a ReadlineSession bound to ShellState and HistoryStore."""
        self.state = state
        self.history_store = history_store
        self.rl = rl_module if rl_module is not None else readline
        self.completer = CarapaceCompleter(
            state,
            line_buffer_fn=getattr(self.rl, "get_line_buffer", None),
        )
        self.configured = False
        self.bracketed_paste_enabled = False
        self.applied_bindings: list[str] = []

    def configure(self) -> None:
        """Enable bracketed paste, reverse search, completion, and history entries."""
        if self.configured:
            return
        rl = self.rl
        doc = getattr(rl, "__doc__", "") or ""
        is_libedit = "libedit" in doc.lower()

        bindings = [
            "set enable-bracketed-paste on",
            r'"\C-r": reverse-search-history',
            "bind ^I rl_complete" if is_libedit else "tab: complete",
        ]
        for rule in bindings:
            try:
                rl.parse_and_bind(rule)  # type: ignore[attr-defined]
                self.applied_bindings.append(rule)
            except Exception:
                pass
        self.bracketed_paste_enabled = True

        try:
            rl.set_completer_delims(" \t\n;|&()<>")  # type: ignore[attr-defined]
            rl.set_completer(self.completer.complete)  # type: ignore[attr-defined]
        except Exception:
            pass

        try:
            rl.clear_history()  # type: ignore[attr-defined]
            for entry in self.history_store.load():
                rl.add_history(entry)  # type: ignore[attr-defined]
        except Exception:
            pass

        self.configured = True

    def add_history_entry(self, line: str) -> None:
        """Add an accepted non-ignored line to readline's in-memory history."""
        entry = line.rstrip("\r\n")
        if self.history_store.should_ignore(entry):
            return
        try:
            self.rl.add_history(entry)  # type: ignore[attr-defined]
        except Exception:
            pass

    def read_line(
        self,
        prompt: str,
        in_stream: TextIO,
        out_stream: TextIO,
        *,
        input_fn: Callable[[str], str] = input,
    ) -> str:
        """Read one line using readline when attached to sys.stdin, else stream.readline()."""
        if in_stream is sys.stdin and in_stream.isatty() and os.environ.get("TERM", "") != "dumb":
            self.configure()
            out_stream.write(BRACKETED_PASTE_ENABLE)
            out_stream.flush()
            saved_sigs = {sig: signal.getsignal(sig) for sig in JOB_CONTROL_SIGNALS}
            try:
                line = input_fn(prompt)
                return strip_bracketed_paste(line) + "\n"
            except EOFError:
                return ""
            finally:
                for sig, handler in saved_sigs.items():
                    signal.signal(sig, handler)
                out_stream.write(BRACKETED_PASTE_DISABLE)
                out_stream.flush()
        out_stream.write(prompt)
        out_stream.flush()
        return in_stream.readline()
