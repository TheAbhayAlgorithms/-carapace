"""Read-eval-print loop for Carapace."""

from __future__ import annotations

import io
import sys
from typing import TextIO

from carapace.builtins import ShellExit
from carapace.display import sanitize_display
from carapace.executor import Executor
from carapace.parser import ParseError, parse
from carapace.tokens import LexerError

DEFAULT_PROMPT = "carapace$ "


def run_repl(
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    prompt: str = DEFAULT_PROMPT,
    executor: Executor | None = None,
) -> int:
    """Read lines in a loop, parse and execute them, and exit on EOF (Ctrl-D).

    Args:
        stdin: Input text stream; defaults to sys.stdin.
        stdout: Output text stream; defaults to sys.stdout.
        stderr: Error text stream; defaults to sys.stderr.
        prompt: Prompt string written before reading each line.
        executor: Optional Executor instance; defaults to a fresh Executor.

    Returns:
        Last command exit status code (0 on empty EOF).
    """
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr
    exec_engine = executor if executor is not None else Executor(stderr=err_stream)
    interactive = in_stream.isatty()
    if interactive:
        try:
            exec_engine.job_controller.init_interactive(in_stream.fileno())
        except (AttributeError, OSError, io.UnsupportedOperation):
            pass
    buffer = ""

    while True:
        if not buffer:
            exec_engine.job_table.notify_completed(err_stream)
        if interactive:
            out_stream.write(prompt if not buffer else "> ")
            out_stream.flush()
        try:
            line = in_stream.readline()
        except KeyboardInterrupt:
            buffer = ""
            out_stream.write("\n")
            out_stream.flush()
            continue

        if line == "":
            if buffer:
                print("carapace: syntax error: unexpected EOF", file=err_stream)
                exec_engine.state.last_status = 2
            if interactive:
                out_stream.write("\n")
                out_stream.flush()
            return exec_engine.state.last_status

        buffer += line
        try:
            tree = parse(buffer)
        except LexerError as exc:
            if "unterminated here-document" in str(exc):
                continue
            print(
                f"carapace: syntax error: {sanitize_display(str(exc))}",
                file=err_stream,
            )
            exec_engine.state.last_status = 2
            buffer = ""
            continue
        except ParseError as exc:
            print(
                f"carapace: syntax error: {sanitize_display(str(exc))}",
                file=err_stream,
            )
            exec_engine.state.last_status = 2
            buffer = ""
            continue

        buffer = ""
        if tree.items:
            try:
                exec_engine.execute(tree)
            except ShellExit as exc:
                return exc.code
