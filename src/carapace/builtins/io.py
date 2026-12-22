"""I/O builtins: echo, printf, and read."""

from __future__ import annotations

import re
from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display

_ESCAPE_MAP: dict[str, str] = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "v": "\v",
    "\\": "\\",
}


def _unescape_c(text: str) -> tuple[str, bool]:
    """Decode C-style backslash escapes; returns (decoded, stop_on_c)."""
    out: list[str] = []
    i = 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt == "c":
                return "".join(out), True
            if nxt in _ESCAPE_MAP:
                out.append(_ESCAPE_MAP[nxt])
                i += 2
                continue
        out.append(text[i])
        i += 1
    return "".join(out), False


def builtin_echo(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Write arguments separated by spaces, supporting -n, -e, and -E."""
    newline = True
    interpret = False
    idx = 0
    while idx < len(args) and args[idx].startswith("-") and len(args[idx]) > 1:
        flags = args[idx][1:]
        if not all(ch in "neE" for ch in flags):
            break
        for ch in flags:
            if ch == "n":
                newline = False
            elif ch == "e":
                interpret = True
            elif ch == "E":
                interpret = False
        idx += 1

    parts = list(args[idx:])
    if interpret:
        decoded: list[str] = []
        for part in parts:
            text, stop = _unescape_c(part)
            decoded.append(text)
            if stop:
                ctx.stdout.write(" ".join(decoded))
                ctx.stdout.flush()
                return 0
        parts = decoded

    output = " ".join(parts) + ("\n" if newline else "")
    ctx.stdout.write(output)
    ctx.stdout.flush()
    return 0


_FMT_TOKEN = re.compile(r"%([-#+ 0]*)(\d*)(?:\.(\d+))?([%sdioxXufc])")


def builtin_printf(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Format and print arguments using a POSIX-style format string."""
    if not args:
        print("carapace: printf: missing format operand", file=ctx.stderr)
        return 1
    fmt, _ = _unescape_c(args[0])
    params = list(args[1:])
    p_idx = 0
    out: list[str] = []
    pos = 0
    while pos < len(fmt):
        if fmt[pos] != "%":
            out.append(fmt[pos])
            pos += 1
            continue
        match = _FMT_TOKEN.match(fmt, pos)
        if not match:
            out.append(fmt[pos])
            pos += 1
            continue
        flags, width, prec, conv = match.groups()
        pos = match.end()
        if conv == "%":
            out.append("%")
            continue
        arg = params[p_idx] if p_idx < len(params) else ""
        p_idx += 1
        spec = f"%{flags}{width}{('.' + prec) if prec else ''}{conv}"
        try:
            if conv in ("d", "i", "o", "x", "X", "u"):
                val = int(arg, 0) if arg else 0
                out.append(spec.replace("u", "d") % val)
            elif conv == "f":
                out.append(spec % (float(arg) if arg else 0.0))
            elif conv == "c":
                out.append(arg[0] if arg else "\x00")
            else:
                out.append(spec % arg)
        except (ValueError, TypeError):
            print(f"carapace: printf: {sanitize_display(arg)}: invalid number", file=ctx.stderr)
            return 1
    ctx.stdout.write("".join(out))
    ctx.stdout.flush()
    return 0


register_builtin("echo", builtin_echo)
register_builtin("printf", builtin_printf)
