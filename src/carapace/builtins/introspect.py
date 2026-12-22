"""Introspection and test builtins: test, [, type, command, hash, and getopts."""

from __future__ import annotations

import os
from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display


def _eval_unary_test(op: str, arg: str) -> bool | None:
    """Evaluate a unary test operator, or return None if op is unknown."""
    if op == "-n":
        return len(arg) > 0
    if op == "-z":
        return len(arg) == 0
    if op == "-e":
        return os.path.exists(arg)
    if op == "-f":
        return os.path.isfile(arg)
    if op == "-d":
        return os.path.isdir(arg)
    if op == "-L":
        return os.path.islink(arg)
    if op == "-r":
        return os.access(arg, os.R_OK)
    if op == "-w":
        return os.access(arg, os.W_OK)
    if op == "-x":
        return os.access(arg, os.X_OK)
    if op == "-s":
        return os.path.isfile(arg) and os.path.getsize(arg) > 0
    return None


def _eval_binary_test(left: str, op: str, right: str) -> bool | None:
    """Evaluate a binary test operator, or return None if op is unknown."""
    if op in ("=", "=="):
        return left == right
    if op == "!=":
        return left != right
    if op in ("-eq", "-ne", "-lt", "-le", "-gt", "-ge"):
        a, b = int(left), int(right)
        return {
            "-eq": a == b,
            "-ne": a != b,
            "-lt": a < b,
            "-le": a <= b,
            "-gt": a > b,
            "-ge": a >= b,
        }[op]
    return None


def _eval_test_expr(args: Sequence[str]) -> bool:
    """Evaluate a POSIX test expression list."""
    if not args:
        return False
    if args[0] == "!":
        return not _eval_test_expr(args[1:])
    if len(args) == 1:
        return len(args[0]) > 0
    if len(args) == 2:
        res = _eval_unary_test(args[0], args[1])
        if res is None:
            raise ValueError(f"unknown unary operator: {args[0]}")
        return res
    if len(args) == 3:
        if args[1] == "-a":
            return _eval_test_expr([args[0]]) and _eval_test_expr([args[2]])
        if args[1] == "-o":
            return _eval_test_expr([args[0]]) or _eval_test_expr([args[2]])
        res = _eval_binary_test(args[0], args[1], args[2])
        if res is None:
            raise ValueError(f"unknown binary operator: {args[1]}")
        return res
    if "-a" in args:
        idx = list(args).index("-a")
        return _eval_test_expr(args[:idx]) and _eval_test_expr(args[idx + 1 :])
    if "-o" in args:
        idx = list(args).index("-o")
        return _eval_test_expr(args[:idx]) or _eval_test_expr(args[idx + 1 :])
    raise ValueError("too many arguments")


def builtin_test(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Evaluate conditional expression (test)."""
    try:
        return 0 if _eval_test_expr(args) else 1
    except ValueError as exc:
        print(f"carapace: test: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 2


def builtin_bracket(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Evaluate conditional expression ([ ... ])."""
    if not args or args[-1] != "]":
        print("carapace: [: missing ']'", file=ctx.stderr)
        return 2
    try:
        return 0 if _eval_test_expr(args[:-1]) else 1
    except ValueError as exc:
        print(f"carapace: [: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 2


register_builtin("test", builtin_test)
register_builtin("[", builtin_bracket)
