"""Command-line entry point for Carapace."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from carapace import __version__
from carapace.display import sanitize_display
from carapace.executor import Executor
from carapace.explain import explain_command
from carapace.parser import ParseError
from carapace.repl import run_repl
from carapace.safe import RootRefusalError, check_root_refusal
from carapace.tokens import LexerError
from carapace.variables import ShellState


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser for Carapace.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        prog="carapace",
        description="Carapace: a safe, POSIX-style command shell.",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"carapace {__version__}",
    )
    parser.add_argument(
        "--allow-root",
        action="store_true",
        help="Allow starting Carapace when running as root (UID 0).",
    )
    parser.add_argument(
        "--safe",
        action="store_true",
        help="Enable strict safe mode (PATH filtering, noclobber, destructive guards).",
    )
    parser.add_argument(
        "--norc",
        action="store_true",
        help="Do not load ~/.carapacerc on interactive startup.",
    )
    parser.add_argument(
        "--explain",
        metavar="COMMAND",
        help="Print tokens/parse/expansions for COMMAND without executing it.",
    )
    parser.add_argument(
        "script",
        nargs="?",
        help="Optional Carapace script file to execute.",
    )
    parser.add_argument(
        "script_args",
        nargs=argparse.REMAINDER,
        help="Positional parameters passed to the script ($1, $2, ...).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Carapace CLI entry point.

    Args:
        argv: Optional argument list; defaults to sys.argv[1:].

    Returns:
        Process exit status code.
    """
    parser = build_parser()
    ns = parser.parse_args(argv)
    try:
        check_root_refusal(allow_root=bool(ns.allow_root))
    except RootRefusalError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if ns.explain is not None:
        try:
            explain_state = ShellState(safe_mode=bool(ns.safe))
            print(explain_command(str(ns.explain), state=explain_state))
            return 0
        except (LexerError, ParseError) as exc:
            print(f"carapace: syntax error: {sanitize_display(str(exc))}", file=sys.stderr)
            return 2
    if ns.script is not None:
        script_path = str(ns.script)
        state = ShellState(safe_mode=bool(ns.safe), shell_name=script_path)
        state.positional = list(ns.script_args)
        try:
            with open(script_path, encoding="utf-8") as fh:
                return run_repl(stdin=fh, executor=Executor(state=state))
        except OSError as exc:
            print(
                f"carapace: {sanitize_display(script_path)}: "
                f"{sanitize_display(exc.strerror or str(exc))}",
                file=sys.stderr,
            )
            return 127 if isinstance(exc, FileNotFoundError) else 126
    state = ShellState(safe_mode=bool(ns.safe))
    return run_repl(executor=Executor(state=state), load_rc=not bool(ns.norc))


if __name__ == "__main__":
    sys.exit(main())
