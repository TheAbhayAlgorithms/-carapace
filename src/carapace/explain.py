"""Explain mode: inspect tokens (and later parse trees/expansions) without execution."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.display import sanitize_display
from carapace.lexer import tokenize
from carapace.tokens import Token


def format_tokens(tokens: Sequence[Token]) -> str:
    """Format a token sequence for human inspection with sanitized values."""
    lines: list[str] = ["Tokens:"]
    for idx, tok in enumerate(tokens):
        safe_val = sanitize_display(tok.value)
        quoted_tag = " [quoted]" if tok.quoted else ""
        lines.append(
            f"  {idx}: {tok.kind.name:<12} {safe_val!r} "
            f"(line {tok.line}, col {tok.column}){quoted_tag}"
        )
    return "\n".join(lines)


def explain_command(text: str) -> str:
    """Tokenize shell input and return the explain report without executing anything."""
    tokens = tokenize(text)
    return format_tokens(tokens)
