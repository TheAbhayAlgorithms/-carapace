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
    func_mode = False
    idx = 0
    if idx < len(args) and args[idx] in ("-v", "-f"):
        func_mode = args[idx] == "-f"
        idx += 1
    for name in args[idx:]:
        if func_mode:
            ctx.state.functions.pop(name, None)
            continue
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

_SET_SHORT_FLAGS = frozenset("euxfCnv")


def builtin_set(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Set or unset shell options (-e, -u, -x, -f, -C, -n, -v, -o pipefail) and positional args."""
    if not args:
        for name in sorted(ctx.state.vars):
            print(f"{sanitize_display(name)}={sanitize_display(ctx.state.vars[name])!r}", file=ctx.stdout)
        return 0

    idx = 0
    while idx < len(args):
        arg = args[idx]
        if arg == "--":
            ctx.state.positional = list(args[idx + 1 :])
            return 0
        if arg in ("-o", "+o"):
            enable = arg == "-o"
            if idx + 1 >= len(args):
                print(
                    f"pipefail\t{'on' if 'pipefail' in ctx.state.options else 'off'}",
                    file=ctx.stdout,
                )
                return 0
            opt_name = args[idx + 1]
            if opt_name != "pipefail":
                print(
                    f"carapace: set: {sanitize_display(opt_name)}: invalid option name",
                    file=ctx.stderr,
                )
                return 2
            if enable:
                ctx.state.options.add("pipefail")
            else:
                ctx.state.options.discard("pipefail")
            idx += 2
            continue
        if (arg.startswith("-") or arg.startswith("+")) and len(arg) > 1:
            enable = arg[0] == "-"
            for ch in arg[1:]:
                if ch not in _SET_SHORT_FLAGS:
                    print(
                        f"carapace: set: {sanitize_display(arg)}: invalid option",
                        file=ctx.stderr,
                    )
                    return 2
                if enable:
                    ctx.state.options.add(ch)
                else:
                    ctx.state.options.discard(ch)
            idx += 1
            continue
        ctx.state.positional = list(args[idx:])
        return 0
    return 0


def builtin_shift(args: Sequence[str], ctx: BuiltinContext) -> int:
    """Shift positional parameters left by n (default 1)."""
    if len(args) > 1:
        print("carapace: shift: too many arguments", file=ctx.stderr)
        return 1
    try:
        n = int(args[0]) if args else 1
    except ValueError:
        print(f"carapace: shift: {sanitize_display(args[0])}: numeric argument required", file=ctx.stderr)
        return 2
    if n < 0 or n > len(ctx.state.positional):
        print("carapace: shift: shift count out of range", file=ctx.stderr)
        return 1
    ctx.state.positional = ctx.state.positional[n:]
    return 0


register_builtin("set", builtin_set, special=True)
register_builtin("shift", builtin_shift, special=True)
