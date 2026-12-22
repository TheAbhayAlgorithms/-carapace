"""Privacy-preserving command history store for Carapace."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from carapace.privacy import is_owner_only, open_owner_only

DEFAULT_HISTORY_MAX = 1000

DEFAULT_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|auth[_-]?token)\s*="),
    re.compile(r"(?i)--(password|token|secret|api-key)[= ]"),
    re.compile(r"\b(ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})\b"),
    re.compile(r"(?i)authorization:\s*(bearer|basic)\s+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


class HistoryStore:
    """Stores command history with 0600 permissions and secret/space filtering."""

    def __init__(
        self,
        path: Path | None = None,
        *,
        max_entries: int = DEFAULT_HISTORY_MAX,
        ignore_patterns: Sequence[re.Pattern[str]] = DEFAULT_SECRET_PATTERNS,
    ) -> None:
        """Initialize an in-memory and optional owner-only file-backed HistoryStore."""
        self.path = path
        self.max_entries = max_entries
        self.ignore_patterns = tuple(ignore_patterns)
        self.entries: list[str] = []

    def should_ignore(self, line: str) -> bool:
        """Return True if line is blank, starts with a space, or matches a secret pattern."""
        stripped = line.rstrip("\r\n")
        if not stripped or not stripped.strip():
            return True
        if stripped[0] in (" ", "\t"):
            return True
        return any(pat.search(stripped) for pat in self.ignore_patterns)

    def load(self) -> list[str]:
        """Load history from disk only if the file exists and is owner-only (0600)."""
        if self.path is None or not self.path.exists():
            return list(self.entries)
        if not is_owner_only(self.path):
            return list(self.entries)
        loaded: list[str] = []
        with self.path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                entry = raw.rstrip("\r\n")
                if not self.should_ignore(entry):
                    loaded.append(entry)
        if len(loaded) > self.max_entries:
            loaded = loaded[-self.max_entries :]
        self.entries = loaded
        return list(self.entries)

    def record(self, line: str, *, state_history: list[str] | None = None) -> bool:
        """Record line if allowed by privacy rules; returns True if recorded."""
        entry = line.rstrip("\r\n")
        if self.should_ignore(entry):
            return False
        if self.entries and self.entries[-1] == entry:
            return False
        self.entries.append(entry)
        if len(self.entries) > self.max_entries:
            self.entries = self.entries[-self.max_entries :]
        if state_history is not None:
            state_history.append(entry)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open_owner_only(self.path, append=True) as fh:
                fh.write(entry + "\n")
        return True

    def clear(self, *, state_history: list[str] | None = None) -> None:
        """Clear in-memory entries and truncate the backing file with 0600 permissions."""
        self.entries.clear()
        if state_history is not None:
            state_history.clear()
        if self.path is not None and self.path.exists():
            with open_owner_only(self.path, append=False) as fh:
                fh.write("")

    def search_reverse(self, query: str) -> str | None:
        """Return the most recent history entry containing query, or None."""
        if not query:
            return self.entries[-1] if self.entries else None
        for entry in reversed(self.entries):
            if query in entry:
                return entry
        return None
