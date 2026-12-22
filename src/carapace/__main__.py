"""Command-line entry point for Carapace."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from carapace import __version__
from carapace.repl import run_repl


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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Carapace CLI entry point.

    Args:
        argv: Optional argument list; defaults to sys.argv[1:].

    Returns:
        Process exit status code.
    """
    parser = build_parser()
    parser.parse_args(argv)
    return run_repl()


if __name__ == "__main__":
    sys.exit(main())
