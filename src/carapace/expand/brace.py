"""Brace expansion (optional, documented shell extension)."""

from __future__ import annotations

import re

_RANGE_RE = re.compile(r"^(-?\d+)\.\.(-?\d+)$")


def _find_top_level_braces(word: str) -> tuple[int, int, list[str]] | None:
    """Find the first unquoted, unescaped {a,b} or {1..5} group in word."""
    i = 0
    n = len(word)
    in_sq = False
    in_dq = False
    while i < n:
        ch = word[i]
        if ch == "\\" and not in_sq and i + 1 < n:
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            i += 1
            continue
        if ch == "{" and not in_sq and not in_dq and (i == 0 or word[i - 1] != "$"):
            depth = 1
            j = i + 1
            parts: list[str] = []
            cur: list[str] = []
            has_comma = False
            inner_sq = False
            inner_dq = False
            while j < n and depth > 0:
                c = word[j]
                if c == "\\" and not inner_sq and j + 1 < n:
                    cur.append(c)
                    cur.append(word[j + 1])
                    j += 2
                    continue
                if c == "'" and not inner_dq:
                    inner_sq = not inner_sq
                    cur.append(c)
                    j += 1
                    continue
                if c == '"' and not inner_sq:
                    inner_dq = not inner_dq
                    cur.append(c)
                    j += 1
                    continue
                if not inner_sq and not inner_dq:
                    if c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            parts.append("".join(cur))
                            break
                    elif c == "," and depth == 1:
                        has_comma = True
                        parts.append("".join(cur))
                        cur = []
                        j += 1
                        continue
                cur.append(c)
                j += 1
            if depth == 0:
                body = "".join(parts) if not has_comma else ""
                if has_comma:
                    return i, j, parts
                match = _RANGE_RE.match(body)
                if match:
                    start_v, end_v = int(match.group(1)), int(match.group(2))
                    step = 1 if start_v <= end_v else -1
                    return i, j, [str(v) for v in range(start_v, end_v + step, step)]
        i += 1
    return None


def expand_braces(word: str) -> list[str]:
    """Expand unquoted {a,b} lists and {m..n} integer ranges in word."""
    found = _find_top_level_braces(word)
    if found is None:
        return [word]
    start, end, items = found
    prefix = word[:start]
    suffix = word[end + 1 :]
    results: list[str] = []
    for item in items:
        results.extend(expand_braces(f"{prefix}{item}{suffix}"))
    return results
