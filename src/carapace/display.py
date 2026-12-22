"""Display sanitization helpers to prevent terminal escape injection."""

from __future__ import annotations

import unicodedata

_NAMED_ESCAPES: dict[str, str] = {
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


def sanitize_display(
    text: str,
    *,
    allow_newline: bool = False,
    allow_tab: bool = False,
) -> str:
    """Escape control, ANSI, and invisible format characters for safe terminal output.

    Args:
        text: Raw string (such as a filename, prompt, or error message).
        allow_newline: If True, keep literal newline characters unescaped.
        allow_tab: If True, keep literal tab characters unescaped.

    Returns:
        Sanitized string with all unsafe control/format characters rendered visibly.
    """
    out: list[str] = []
    for ch in text:
        if ch == "\n" and allow_newline:
            out.append(ch)
            continue
        if ch == "\t" and allow_tab:
            out.append(ch)
            continue
        if ch in _NAMED_ESCAPES:
            out.append(_NAMED_ESCAPES[ch])
            continue

        code = ord(ch)
        cat = unicodedata.category(ch)
        if code < 0x20 or code == 0x7F or 0x80 <= code <= 0x9F or cat in ("Cc", "Cf"):
            if code <= 0xFF:
                out.append(f"\\x{code:02x}")
            elif code <= 0xFFFF:
                out.append(f"\\u{code:04x}")
            else:
                out.append(f"\\U{code:08x}")
        else:
            out.append(ch)
    return "".join(out)
