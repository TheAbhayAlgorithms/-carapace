"""Navigation builtins: cd (with - and CDPATH) and pwd (-L, -P)."""

from __future__ import annotations

import os
from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display


def builtin_pwd(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Print the current working directory (-L logical or -P physical)."""
    physical = False
    for arg in args:
        if arg == "-P":
            physical = True
        elif arg == "-L":
            physical = False
        elif arg == "--":
            break
        elif arg.startswith("-"):
            print(f"carapace: pwd: {sanitize_display(arg)}: invalid option", file=ctx.stderr)
            return 2
    path = os.path.realpath(ctx.state.cwd) if physical else ctx.state.cwd
    print(sanitize_display(path), file=ctx.stdout)
    return 0


def builtin_cd(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Change the shell working directory, supporting -, OLDPWD, and CDPATH."""
    physical = False
    pos_args: list[str] = []
    parsing_opts = True
    for arg in args:
        if parsing_opts and arg == "--":
            parsing_opts = False
            continue
        if parsing_opts and arg in ("-L", "-P"):
            physical = arg == "-P"
            continue
        if parsing_opts and arg.startswith("-") and arg != "-":
            print(f"carapace: cd: {sanitize_display(arg)}: invalid option", file=ctx.stderr)
            return 2
        parsing_opts = False
        pos_args.append(arg)

    if len(pos_args) > 1:
        print("carapace: cd: too many arguments", file=ctx.stderr)
        return 1

    print_new = False
    if not pos_args:
        target = ctx.state.get("HOME")
        if not target:
            print("carapace: cd: HOME not set", file=ctx.stderr)
            return 1
    elif pos_args[0] == "-":
        target = ctx.state.get("OLDPWD")
        if not target:
            print("carapace: cd: OLDPWD not set", file=ctx.stderr)
            return 1
        print_new = True
    else:
        target = pos_args[0]
        if not target.startswith("/") and not target.startswith("."):
            cdpath = ctx.state.get("CDPATH", "") or ""
            for base in cdpath.split(":"):
                if not base:
                    continue
                candidate = os.path.join(base, target)
                if os.path.isdir(candidate):
                    target = candidate
                    print_new = True
                    break

    resolved = target if os.path.isabs(target) else os.path.normpath(os.path.join(ctx.state.cwd, target))
    if physical:
        resolved = os.path.realpath(resolved)

    try:
        os.chdir(resolved)
    except OSError as exc:
        print(
            f"carapace: cd: {sanitize_display(target)}: {sanitize_display(exc.strerror or str(exc))}",
            file=ctx.stderr,
        )
        return 1

    old_pwd = ctx.state.cwd
    ctx.state.cwd = resolved
    ctx.state.set_var("OLDPWD", old_pwd, export=True)
    ctx.state.set_var("PWD", resolved, export=True)
    if print_new:
        print(sanitize_display(resolved), file=ctx.stdout)
    return 0


register_builtin("cd", builtin_cd)
register_builtin("pwd", builtin_pwd)
