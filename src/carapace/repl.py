"""Minimal read loop for Carapace Phase 1."""

from __future__ import annotations

import sys
from typing import TextIO

DEFAULT_PROMPT = "carapace$ "


def run_repl(
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    prompt: str = DEFAULT_PROMPT,
) -> int:
    """Read lines in a loop until EOF (Ctrl-D) and exit cleanly.

    Args:
        stdin: Input text stream; defaults to sys.stdin.
        stdout: Output text stream; defaults to sys.stdout.
        prompt: Prompt string written before reading each line.

    Returns:
        Exit status code (0 on clean EOF).
    """
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    interactive = in_stream.isatty()

    while True:
        if interactive:
            out_stream.write(prompt)
            out_stream.flush()
        try:
            line = in_stream.readline()
        except KeyboardInterrupt:
            out_stream.write("\n")
            out_stream.flush()
            continue

        if line == "":
            if interactive:
                out_stream.write("\n")
                out_stream.flush()
            return 0
