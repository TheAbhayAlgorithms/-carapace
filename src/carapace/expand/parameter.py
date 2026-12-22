"""POSIX parameter expansion (${x:-d}, ${#x}, ${x%p}, ${x#p}, etc.)."""

from __future__ import annotations

import re

from carapace.display import sanitize_display
from carapace.variables import ReadonlyVariableError, ShellState


class ExpansionError(ValueError):
    """Raised when parameter, arithmetic, or command expansion fails."""


def _glob_to_regex(pattern: str, *, greedy: bool) -> str:
    """Convert a POSIX glob pattern into a regex string."""
    out: list[str] = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\" and i + 1 < len(pattern):
            out.append(re.escape(pattern[i + 1]))
            i += 2
        elif ch == "*":
            out.append(".*" if greedy else ".*?")
            i += 1
        elif ch == "?":
            out.append(".")
            i += 1
        elif ch == "[":
            end = pattern.find("]", i + 1)
            if end == -1:
                out.append(r"\[")
                i += 1
            else:
                body = pattern[i + 1 : end]
                if body.startswith("!"):
                    body = "^" + body[1:]
                out.append(f"[{body}]")
                i = end + 1
        else:
            out.append(re.escape(ch))
            i += 1
    return "".join(out)


def _strip_prefix(value: str, pattern: str, *, longest: bool) -> str:
    """Strip shortest (#) or longest (##) matching glob prefix from value."""
    regex = "^" + _glob_to_regex(pattern, greedy=longest)
    match = re.match(regex, value, re.DOTALL)
    return value[match.end() :] if match else value


def _strip_suffix(value: str, pattern: str, *, longest: bool) -> str:
    """Strip shortest (%) or longest (%%) matching glob suffix from value."""
    regex = _glob_to_regex(pattern, greedy=longest) + "$"
    best: int | None = None
    for idx in range(len(value) + 1):
        if re.fullmatch(regex, value[idx:], re.DOTALL):
            best = idx
            if longest:
                break
    return value[:best] if best is not None else value


def expand_braced_param(expr: str, state: ShellState) -> str:
    """Evaluate the inner expression of ${...} against ShellState."""
    if expr.startswith("#") and len(expr) > 1 and ":" not in expr and "%" not in expr:
        name = expr[1:]
        val = state.get(name)
        if val is None and "u" in state.options:
            raise ExpansionError(f"{sanitize_display(name)}: unbound variable")
        return str(len(val or ""))

    for op in (":-", ":=", ":?", ":+", "-", "=", "?", "+"):
        if op in expr:
            name, word = expr.split(op, 1)
            if name and (name.isalnum() or "_" in name or name in "?$!#*@-"):
                val = state.get(name)
                colon = op.startswith(":")
                is_unset_or_null = val is None or (colon and val == "")
                base_op = op[1:] if colon else op
                if base_op == "-":
                    return word if is_unset_or_null else (val or "")
                if base_op == "=":
                    if is_unset_or_null:
                        try:
                            state.set_var(name, word)
                        except ReadonlyVariableError as exc:
                            raise ExpansionError(f"{sanitize_display(name)}: readonly variable") from exc
                        return word
                    return val or ""
                if base_op == "?":
                    if is_unset_or_null:
                        msg = word or "parameter null or not set"
                        raise ExpansionError(f"{sanitize_display(name)}: {sanitize_display(msg)}")
                    return val or ""
                if base_op == "+":
                    return "" if is_unset_or_null else word

    for op, fn, longest in (
        ("##", _strip_prefix, True),
        ("#", _strip_prefix, False),
        ("%%", _strip_suffix, True),
        ("%", _strip_suffix, False),
    ):
        if op in expr:
            name, pattern = expr.split(op, 1)
            val = state.get(name)
            if val is None and "u" in state.options:
                raise ExpansionError(f"{sanitize_display(name)}: unbound variable")
            return fn(val or "", pattern, longest=longest)

    val = state.get(expr)
    if val is None:
        if "u" in state.options:
            raise ExpansionError(f"{sanitize_display(expr)}: unbound variable")
        return ""
    return val


def read_simple_var_name(text: str, pos: int) -> tuple[str, int]:
    """Read a variable or special parameter name starting right after '$'."""
    if pos >= len(text):
        return "", pos
    ch = text[pos]
    if ch in "?$!#*@-0123456789":
        return ch, pos + 1
    if ch.isalpha() or ch == "_":
        end = pos + 1
        while end < len(text) and (text[end].isalnum() or text[end] == "_"):
            end += 1
        return text[pos:end], end
    return "", pos
