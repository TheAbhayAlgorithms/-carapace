"""Control and script-evaluation builtins: exit, true, false, source/., eval, exec."""

from __future__ import annotations

import os
from collections.abc import Sequence

from carapace.builtins import (
    BuiltinContext,
    FunctionReturn,
    LoopBreak,
    LoopContinue,
    ShellExit,
    register_builtin,
)
from carapace.display import sanitize_display
from carapace.parser import ParseError, parse
from carapace.safe import resolve_safe_path
from carapace.tokens import LexerError


def builtin_true(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Return exit status 0."""
    return 0


def builtin_false(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Return exit status 1."""
    return 1


def builtin_exit(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Exit the shell with the specified status or last_status."""
    if len(args) > 1:
        print("carapace: exit: too many arguments", file=ctx.stderr)
        return 1
    if not args:
        raise ShellExit(ctx.state.last_status)
    try:
        code = int(args[0]) & 0xFF
    except ValueError:
        print(f"carapace: exit: {sanitize_display(args[0])}: numeric argument required", file=ctx.stderr)
        raise ShellExit(2) from None
    raise ShellExit(code)


def builtin_eval(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Parse and execute joined arguments in the current shell using Carapace's parser."""
    if not args:
        return 0
    if ctx.executor is None:
        return 1
    source = " ".join(args)
    try:
        tree = parse(source)
    except (LexerError, ParseError) as exc:
        print(f"carapace: eval: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 2
    if not tree.items:
        return 0
    return ctx.executor.execute(tree)


def builtin_source(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Read and execute a shell script file in the current shell environment."""
    if not args:
        print("carapace: source: filename argument required", file=ctx.stderr)
        return 2
    if ctx.executor is None:
        return 1
    target = args[0]
    path = target
    if "/" not in target and not os.path.isfile(target):
        dirs, _ = resolve_safe_path(ctx.state.get("PATH"), safe_mode=ctx.state.safe_mode)
        for directory in dirs:
            candidate = os.path.join(directory, target)
            if os.path.isfile(candidate):
                path = candidate
                break
    try:
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
    except OSError as exc:
        print(
            f"carapace: source: {sanitize_display(target)}: "
            f"{sanitize_display(exc.strerror or str(exc))}",
            file=ctx.stderr,
        )
        return 1

    old_pos = list(ctx.state.positional)
    if len(args) > 1:
        ctx.state.positional = list(args[1:])
    try:
        tree = parse(content)
        return ctx.executor.execute(tree) if tree.items else 0
    except FunctionReturn as ret:
        return ret.code
    except (LexerError, ParseError) as exc:
        print(f"carapace: {sanitize_display(target)}: {sanitize_display(str(exc))}", file=ctx.stderr)
        return 2
    finally:
        ctx.state.positional = old_pos


def builtin_exec(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Replace the current shell process with an external command via os.execve."""
    if not args:
        return 0
    cmd = args[0]
    exe_path: str | None = None
    if "/" in cmd:
        if os.path.isfile(cmd) and os.access(cmd, os.X_OK):
            exe_path = cmd
    else:
        dirs, _ = resolve_safe_path(ctx.state.get("PATH"), safe_mode=ctx.state.safe_mode)
        for directory in dirs:
            candidate = os.path.join(directory, cmd)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                exe_path = candidate
                break
    if exe_path is None:
        print(f"carapace: exec: {sanitize_display(cmd)}: not found", file=ctx.stderr)
        return 127
    os.execve(exe_path, list(args), ctx.state.export_env())
    return 126


def _parse_loop_levels(name: str, args: Sequence[str], ctx: BuiltinContext) -> int | None:
    """Parse optional positive integer loop count for break/continue."""
    if not args:
        return 1
    try:
        n = int(args[0])
    except ValueError:
        print(f"carapace: {name}: {sanitize_display(args[0])}: numeric argument required", file=ctx.stderr)
        return None
    if n < 1:
        print(f"carapace: {name}: {n}: loop count out of range", file=ctx.stderr)
        return None
    return n


def builtin_break(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Exit N enclosing while/until/for loops."""
    levels = _parse_loop_levels("break", args, ctx)
    if levels is None:
        return 1
    raise LoopBreak(levels)


def builtin_continue(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Continue to the next iteration of N enclosing loops."""
    levels = _parse_loop_levels("continue", args, ctx)
    if levels is None:
        return 1
    raise LoopContinue(levels)


def builtin_return(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Return from a shell function or sourced script with status."""
    if not args:
        raise FunctionReturn(ctx.state.last_status)
    try:
        code = int(args[0]) & 0xFF
    except ValueError:
        print(f"carapace: return: {sanitize_display(args[0])}: numeric argument required", file=ctx.stderr)
        raise FunctionReturn(2) from None
    raise FunctionReturn(code)


def builtin_local(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Declare local variables inside the active shell function."""
    if not ctx.state.local_scopes:
        print("carapace: local: can only be used in a function", file=ctx.stderr)
        return 1
    for arg in args:
        if "=" in arg:
            name, value = arg.split("=", 1)
            ctx.state.declare_local(name, value)
        else:
            ctx.state.declare_local(arg)
    return 0


register_builtin("true", builtin_true)
register_builtin("false", builtin_false)
register_builtin("exit", builtin_exit, special=True)
register_builtin("break", builtin_break, special=True)
register_builtin("continue", builtin_continue, special=True)
register_builtin("return", builtin_return, special=True)
register_builtin("local", builtin_local)
register_builtin("eval", builtin_eval, special=True)
register_builtin(".", builtin_source, special=True)
register_builtin("source", builtin_source)
register_builtin("exec", builtin_exec, special=True)
