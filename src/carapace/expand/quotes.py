"""Quote removal helper for shell words."""

from __future__ import annotations


def remove_quotes(word: str) -> str:
    """Remove unescaped single/double quote delimiters and backslash escapes."""
    out: list[str] = []
    i = 0
    n = len(word)
    in_sq = False
    in_dq = False
    while i < n:
        ch = word[i]
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            i += 1
            continue
        if ch == "\\" and not in_sq and i + 1 < n:
            nxt = word[i + 1]
            if not in_dq or nxt in ('"', "\\", "$", "`"):
                out.append(nxt)
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)
