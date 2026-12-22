"""Miscellaneous builtins: alias, unalias, history, trap, wait, kill, umask, help, explain."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display


def builtin_alias(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Define or display command aliases."""
    if not args:
        for name in sorted(ctx.state.aliases):
            print(
                f"alias {sanitize_display(name)}={sanitize_display(ctx.state.aliases[name])!r}",
                file=ctx.stdout,
            )
        return 0
    status = 0
    for arg in args:
        if "=" in arg:
            name, val = arg.split("=", 1)
            ctx.state.aliases[name] = val
        elif arg in ctx.state.aliases:
            print(
                f"alias {sanitize_display(arg)}={sanitize_display(ctx.state.aliases[arg])!r}",
                file=ctx.stdout,
            )
        else:
            print(f"carapace: alias: {sanitize_display(arg)}: not found", file=ctx.stderr)
            status = 1
    return status


def builtin_unalias(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Remove command aliases (-a removes all)."""
    if list(args) == ["-a"]:
        ctx.state.aliases.clear()
        return 0
    status = 0
    for name in args:
        if name in ctx.state.aliases:
            del ctx.state.aliases[name]
        else:
            print(f"carapace: unalias: {sanitize_display(name)}: not found", file=ctx.stderr)
            status = 1
    return status


def builtin_history(args: Sequence[str], ctx: BuiltinContext) -> int:
    """List history entries or clear them with -c."""
    if list(args) == ["-c"]:
        ctx.state.history_entries.clear()
        return 0
    for idx, entry in enumerate(ctx.state.history_entries, start=1):
        print(f"  {idx:4d}  {sanitize_display(entry)}", file=ctx.stdout)
    return 0


register_builtin("alias", builtin_alias)
register_builtin("unalias", builtin_unalias)
register_builtin("history", builtin_history)
