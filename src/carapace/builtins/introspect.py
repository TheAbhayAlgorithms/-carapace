"""Introspection and test builtins: test, [, type, command, hash, and getopts."""

from __future__ import annotations

import os
from collections.abc import Sequence

from carapace.builtins import (
    BuiltinContext,
    is_special_builtin,
    lookup_builtin,
    register_builtin,
)
from carapace.display import sanitize_display
from carapace.safe import SAFE_DEFAULT_PATH, resolve_safe_path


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


def _find_in_path(name: str, raw_path: str | None, *, safe_mode: bool) -> str | None:
    """Search PATH for an executable file without implicit CWD lookup."""
    dirs, _ = resolve_safe_path(raw_path, safe_mode=safe_mode)
    for directory in dirs:
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def builtin_type(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Describe how each command name would be interpreted."""
    status = 0
    for name in args:
        safe_name = sanitize_display(name)
        if lookup_builtin(name) is not None:
            kind = "special shell builtin" if is_special_builtin(name) else "shell builtin"
            print(f"{safe_name} is a {kind}", file=ctx.stdout)
        else:
            found = _find_in_path(name, ctx.state.get("PATH"), safe_mode=ctx.state.safe_mode)
            if found is not None:
                print(f"{safe_name} is {sanitize_display(found)}", file=ctx.stdout)
            else:
                print(f"carapace: type: {safe_name}: not found", file=ctx.stderr)
                status = 1
    return status


def builtin_command(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Run or inspect a command bypassing shell functions (-v, -V, -p)."""
    use_default_path = False
    verbose = False
    very_verbose = False
    idx = 0
    while idx < len(args) and args[idx].startswith("-") and args[idx] != "--":
        for ch in args[idx][1:]:
            if ch == "p":
                use_default_path = True
            elif ch == "v":
                verbose = True
            elif ch == "V":
                very_verbose = True
            else:
                print(f"carapace: command: -{ch}: invalid option", file=ctx.stderr)
                return 2
        idx += 1
    if idx < len(args) and args[idx] == "--":
        idx += 1

    rest = args[idx:]
    if not rest:
        return 0
    raw_path = SAFE_DEFAULT_PATH if use_default_path else ctx.state.get("PATH")
    if verbose or very_verbose:
        name = rest[0]
        if lookup_builtin(name) is not None:
            print(
                f"{sanitize_display(name)} is a shell builtin"
                if very_verbose
                else sanitize_display(name),
                file=ctx.stdout,
            )
            return 0
        found = _find_in_path(name, raw_path, safe_mode=ctx.state.safe_mode)
        if found is None:
            return 127
        print(
            f"{sanitize_display(name)} is {sanitize_display(found)}"
            if very_verbose
            else sanitize_display(found),
            file=ctx.stdout,
        )
        return 0
    return builtin_type([rest[0]], ctx) if False else (0 if lookup_builtin(rest[0]) else 127)


def builtin_hash(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Inspect or clear (-r) the remembered command hash table."""
    if not args:
        for name in sorted(ctx.state.command_hash):
            print(
                f"{sanitize_display(name)}={sanitize_display(ctx.state.command_hash[name])}",
                file=ctx.stdout,
            )
        return 0
    if list(args) == ["-r"]:
        ctx.state.command_hash.clear()
        return 0
    status = 0
    for name in args:
        found = _find_in_path(name, ctx.state.get("PATH"), safe_mode=ctx.state.safe_mode)
        if found is not None:
            ctx.state.command_hash[name] = found
        else:
            print(f"carapace: hash: {sanitize_display(name)}: not found", file=ctx.stderr)
            status = 1
    return status


def builtin_getopts(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Parse positional parameters using optstring and varname."""
    if len(args) < 2:
        print("carapace: getopts: usage: getopts optstring name [arg ...]", file=ctx.stderr)
        return 2
    optstring, varname = args[0], args[1]
    params = list(args[2:]) if len(args) > 2 else list(ctx.state.positional)
    optind = int(ctx.state.get("OPTIND", "1") or "1")
    if optind < 1 or optind > len(params):
        ctx.state.set_var(varname, "?")
        return 1
    cur = params[optind - 1]
    if not cur.startswith("-") or cur in ("-", "--"):
        ctx.state.set_var(varname, "?")
        return 1
    optchar = cur[1]
    if optchar not in optstring:
        ctx.state.set_var(varname, "?")
        ctx.state.set_var("OPTIND", str(optind + 1))
        return 0
    pos = optstring.index(optchar)
    needs_arg = pos + 1 < len(optstring) and optstring[pos + 1] == ":"
    if needs_arg:
        if len(cur) > 2:
            ctx.state.set_var("OPTARG", cur[2:])
            ctx.state.set_var("OPTIND", str(optind + 1))
        elif optind < len(params):
            ctx.state.set_var("OPTARG", params[optind])
            ctx.state.set_var("OPTIND", str(optind + 2))
        else:
            ctx.state.set_var(varname, "?")
            ctx.state.set_var("OPTIND", str(optind + 1))
            return 0
    else:
        ctx.state.set_var("OPTIND", str(optind + 1))
    ctx.state.set_var(varname, optchar)
    return 0


register_builtin("type", builtin_type)
register_builtin("command", builtin_command)
register_builtin("hash", builtin_hash)
register_builtin("getopts", builtin_getopts)
