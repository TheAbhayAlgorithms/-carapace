"""Variable and option builtins: export, unset, readonly, set, and shift."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.builtins import BuiltinContext, register_builtin
from carapace.display import sanitize_display
from carapace.variables import ReadonlyVariableError


def builtin_export(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Export variables to the child process environment."""
    if not args or list(args) == ["-p"]:
        for name in sorted(ctx.state.exported):
            if name in ctx.state.vars:
                print(
                    f"export {sanitize_display(name)}={sanitize_display(ctx.state.vars[name])!r}",
                    file=ctx.stdout,
                )
            else:
                print(f"export {sanitize_display(name)}", file=ctx.stdout)
        return 0

    for arg in args:
        if "=" in arg:
            name, value = arg.split("=", 1)
            try:
                ctx.state.export_var(name, value)
            except ReadonlyVariableError:
                print(f"carapace: export: {sanitize_display(name)}: readonly variable", file=ctx.stderr)
                return 1
        else:
            ctx.state.export_var(arg)
    return 0


def builtin_unset(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Unset shell variables (or functions with -f)."""
    idx = 0
    if idx < len(args) and args[idx] in ("-v", "-f"):
        idx += 1
    for name in args[idx:]:
        try:
            ctx.state.unset_var(name)
        except ReadonlyVariableError:
            print(f"carapace: unset: {sanitize_display(name)}: readonly variable", file=ctx.stderr)
            return 1
    return 0


def builtin_readonly(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Mark shell variables as readonly."""
    if not args or list(args) == ["-p"]:
        for name in sorted(ctx.state.readonly):
            print(f"readonly {sanitize_display(name)}", file=ctx.stdout)
        return 0

    for arg in args:
        if "=" in arg:
            name, value = arg.split("=", 1)
            try:
                ctx.state.mark_readonly(name, value)
            except ReadonlyVariableError:
                print(f"carapace: readonly: {sanitize_display(name)}: readonly variable", file=ctx.stderr)
                return 1
        else:
            ctx.state.mark_readonly(arg)
    return 0


register_builtin("export", builtin_export, special=True)
register_builtin("unset", builtin_unset, special=True)
register_builtin("readonly", builtin_readonly, special=True)
