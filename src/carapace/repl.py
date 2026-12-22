"""Read-eval-print loop for Carapace."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import TextIO

from carapace.builtins import ShellExit
from carapace.config import load_rc_file
from carapace.display import sanitize_display
from carapace.editing import ReadlineSession
from carapace.executor import Executor
from carapace.parser import ParseError, parse
from carapace.prompt import render_prompt
from carapace.tokens import LexerError

DEFAULT_PROMPT = "carapace$ "


def run_repl(
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    prompt: str | None = None,
    executor: Executor | None = None,
    *,
    load_rc: bool = True,
) -> int:
    """Read lines in a loop, parse and execute them, and exit on EOF (Ctrl-D).

    Args:
        stdin: Input text stream; defaults to sys.stdin.
        stdout: Output text stream; defaults to sys.stdout.
        stderr: Error text stream; defaults to sys.stderr.
        prompt: Optional fixed prompt string; defaults to rendered PS1/DEFAULT_PROMPT.
        executor: Optional Executor instance; defaults to a fresh Executor.

    Returns:
        Last command exit status code (0 on empty EOF).
    """
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr
    exec_engine = executor if executor is not None else Executor(stderr=err_stream)
    interactive = in_stream.isatty()
    rl_session: ReadlineSession | None = None
    if interactive:
        try:
            exec_engine.job_controller.init_interactive(in_stream.fileno())
        except (AttributeError, OSError, io.UnsupportedOperation):
            pass
        if load_rc:
            load_rc_file(exec_engine, stderr=err_stream)
        if exec_engine.history_store.path is None:
            home = exec_engine.state.get("HOME")
            if home:
                exec_engine.history_store.path = Path(home) / ".carapace_history"
        rl_session = ReadlineSession(exec_engine.state, exec_engine.history_store)
    buffer = ""

    while True:
        if not buffer:
            exec_engine.job_table.notify_completed(err_stream)
        try:
            if interactive and rl_session is not None:
                if buffer:
                    active_prompt = render_prompt(
                        exec_engine.state.get("PS2"),
                        exec_engine.state,
                        fallback="> ",
                    )
                elif prompt is not None:
                    active_prompt = sanitize_display(prompt)
                else:
                    active_prompt = render_prompt(
                        exec_engine.state.get("PS1"),
                        exec_engine.state,
                        fallback=DEFAULT_PROMPT,
                    )
                line = rl_session.read_line(active_prompt, in_stream, out_stream)
            else:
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
            exec_engine.run_trap("EXIT")
            if interactive:
                out_stream.write("\n")
                out_stream.flush()
            return exec_engine.state.last_status

        if "v" in exec_engine.state.options:
            err_stream.write(sanitize_display(line, allow_newline=True, allow_tab=True))
            err_stream.flush()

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
            msg = str(exc)
            if any(
                marker in msg
                for marker in (
                    "expected 'fi'",
                    "expected 'done'",
                    "expected 'esac'",
                    "expected '}'",
                    "expected ')'",
                    "expected 'then'",
                    "expected 'do'",
                    "expected ';;'",
                    "expected command after",
                )
            ):
                continue
            print(
                f"carapace: syntax error: {sanitize_display(msg)}",
                file=err_stream,
            )
            exec_engine.state.last_status = 2
            buffer = ""
            continue

        raw_command = buffer
        buffer = ""
        if interactive and rl_session is not None and raw_command.strip():
            exec_engine.history_store.record(
                raw_command,
                state_history=exec_engine.state.history_entries,
            )
            rl_session.add_history_entry(raw_command)
        if tree.items:
            try:
                exec_engine.execute(tree)
            except ShellExit as exc:
                exec_engine.state.last_status = exc.code
                exec_engine.run_trap("EXIT")
                return exc.code
