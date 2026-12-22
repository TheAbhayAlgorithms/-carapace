"""Tests for display sanitization against terminal escape injection."""

from __future__ import annotations

import unittest

from carapace.display import sanitize_display


class TestDisplaySanitizer(unittest.TestCase):
    """Verify sanitize_display escapes all dangerous terminal characters."""

    def test_escapes_ansi_sequence_and_newlines(self) -> None:
        """Verify ANSI CSI escape and newline/carriage-return are rendered visibly."""
        raw = "bad\x1b[31mfile\r\nname"
        self.assertEqual(sanitize_display(raw), r"bad\x1b[31mfile\r\nname")

    def test_preserves_safe_ascii_and_unicode(self) -> None:
        """Verify normal printable characters pass through unchanged."""
        safe = "report-2026_final (copy) café.txt"
        self.assertEqual(sanitize_display(safe), safe)

    def test_allow_newline_and_tab_flags(self) -> None:
        """Verify optional allow_newline and allow_tab preserve only those characters."""
        raw = "a\tb\nc\x1bd"
        self.assertEqual(sanitize_display(raw, allow_newline=True), "a\\tb\nc\\x1bd")
        self.assertEqual(sanitize_display(raw, allow_tab=True), "a\tb\\nc\\x1bd")

    def test_escapes_bidi_format_characters(self) -> None:
        """Verify Unicode bidirectional override characters are escaped."""
        raw = "evil\u202egnp.exe"
        self.assertEqual(sanitize_display(raw), r"evil\u202egnp.exe")

    def test_all_c0_del_and_c1_controls_are_escaped(self) -> None:
        """Property check: no C0, DEL, or C1 control codepoint passes through raw."""
        control_points = list(range(0x00, 0x20)) + [0x7F] + list(range(0x80, 0xA0))
        for cp in control_points:
            ch = chr(cp)
            result = sanitize_display(f"x{ch}y")
            self.assertNotIn(ch, result, f"Control codepoint U+{cp:04X} leaked")


if __name__ == "__main__":
    unittest.main()
