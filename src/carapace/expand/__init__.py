"""POSIX-ordered shell word expansion pipeline."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from carapace.expand.arithmetic import evaluate_arithmetic
from carapace.expand.brace import expand_braces
from carapace.expand.command_sub import run_command_substitution
from carapace.expand.glob import expand_glob_field
from carapace.expand.parameter import (
    ExpansionError,
    expand_braced_param,
    read_simple_var_name,
)
from carapace.expand.quotes import remove_quotes
from carapace.expand.split import WordSegment, split_fields
from carapace.expand.tilde import expand_tilde
from carapace.variables import ShellState

CommandRunner = Callable[[str, ShellState], int]


def _find_matching_brace(text: str, start: int) -> int:
    """Find closing '}' for '${' starting at start (index of '{')."""
    depth = 1
    i = start + 1
    while i < len(text) and depth > 0:
        if text[i] == "\\" and i + 1 < len(text):
            i += 2
            continue
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ExpansionError("unterminated ${...} expansion")


def _find_matching_paren(text: str, start: int, *, double_close: bool) -> int:
    """Find closing ')' or '))' for '$(' or '$((' starting after '('."""
    depth = 1
    i = start
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                if double_close:
                    if i + 1 < n and text[i + 1] == ")":
                        return i
                    raise ExpansionError("unterminated $((...)) arithmetic expansion")
                return i
        i += 1
    raise ExpansionError("unterminated $(...) command substitution")


def _expand_dollar(
    text: str,
    pos: int,
    state: ShellState,
    *,
    quoted: bool,
    cmd_runner: CommandRunner | None,
) -> tuple[WordSegment, int]:
    """Expand a '$' construct starting at pos (index of '$')."""
    n = len(text)
    if pos + 1 >= n:
        return WordSegment("$", quoted=quoted, from_expansion=False), pos + 1

    nxt = text[pos + 1]
    if nxt == "(" and pos + 2 < n and text[pos + 2] == "(":
        end = _find_matching_paren(text, pos + 3, double_close=True)
        inner = _expand_inner_text(text[pos + 3 : end], state, cmd_runner=cmd_runner)
        val = str(evaluate_arithmetic(inner, state))
        return WordSegment(val, quoted=quoted, from_expansion=True), end + 2

    if nxt == "(":
        end = _find_matching_paren(text, pos + 2, double_close=False)
        inner = text[pos + 2 : end]
        if cmd_runner is None:
            return WordSegment(f"$({inner})", quoted=quoted, from_expansion=False), end + 1
        out, status = run_command_substitution(inner, state, cmd_runner)
        state.last_status = status
        return WordSegment(out, quoted=quoted, from_expansion=True), end + 1

    if nxt == "{":
        end = _find_matching_brace(text, pos + 1)
        inner = _expand_inner_text(text[pos + 2 : end], state, cmd_runner=cmd_runner)
        val = expand_braced_param(inner, state)
        return WordSegment(val, quoted=quoted, from_expansion=True), end + 1

    name, next_pos = read_simple_var_name(text, pos + 1)
    if not name:
        return WordSegment("$", quoted=quoted, from_expansion=False), pos + 1

    val_opt = state.get(name)
    if val_opt is None:
        if "u" in state.options:
            raise ExpansionError(f"{name}: unbound variable")
        val = ""
    else:
        val = val_opt
    return WordSegment(val, quoted=quoted, from_expansion=True), next_pos


def _expand_inner_text(
    text: str,
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None,
) -> str:
    """Expand nested $ constructs inside ${...} or $((...))."""
    out: list[str] = []
    i = 0
    while i < len(text):
        if text[i] == "$":
            seg, i = _expand_dollar(text, i, state, quoted=True, cmd_runner=cmd_runner)
            out.append(seg.text)
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def expand_heredoc_body(
    body: str,
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None = None,
) -> str:
    """Expand parameter, command, and arithmetic substitutions in an unquoted here-document."""
    out: list[str] = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] in ("$", "\\"):
            out.append(body[i + 1])
            i += 2
        elif ch == "$":
            seg, i = _expand_dollar(body, i, state, quoted=True, cmd_runner=cmd_runner)
            out.append(seg.text)
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _expand_word_to_segments(
    word: str,
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None,
) -> list[WordSegment]:
    """Perform tilde, parameter, command_sub, arithmetic, and quote removal into segments."""
    word = expand_tilde(word, state)
    segments: list[WordSegment] = []
    i = 0
    n = len(word)
    in_sq = False
    in_dq = False

    while i < n:
        ch = word[i]
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            segments.append(WordSegment("", quoted=True, from_expansion=False))
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            segments.append(WordSegment("", quoted=True, from_expansion=False))
            i += 1
            continue
        if ch == "\\" and not in_sq and i + 1 < n:
            nxt = word[i + 1]
            if not in_dq or nxt in ('"', "\\", "$", "`"):
                segments.append(WordSegment(nxt, quoted=True, from_expansion=False))
                i += 2
                continue
        if ch == "$" and not in_sq:
            seg, i = _expand_dollar(word, i, state, quoted=in_dq, cmd_runner=cmd_runner)
            segments.append(seg)
            continue
        segments.append(WordSegment(ch, quoted=(in_sq or in_dq), from_expansion=False))
        i += 1
    return segments


def expand_scalar(
    word: str,
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None = None,
) -> str:
    """Expand a single word without field splitting or globbing (for assignments/redirects)."""
    segs = _expand_word_to_segments(word, state, cmd_runner=cmd_runner)
    return "".join(s.text for s in segs)


def expand_words(
    words: Sequence[str],
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None = None,
    enable_braces: bool = True,
) -> tuple[list[str], list[str]]:
    """Expand command words in POSIX order, returning (arguments, warnings)."""
    all_args: list[str] = []
    warnings: list[str] = []
    ifs = state.get("IFS", " \t\n")
    noglob = "f" in state.options

    for raw in words:
        brace_words = expand_braces(raw) if enable_braces else [raw]
        for b_word in brace_words:
            segs = _expand_word_to_segments(b_word, state, cmd_runner=cmd_runner)
            fields = split_fields(segs, ifs=ifs)
            for field_segs in fields:
                matched, glob_warns = expand_glob_field(
                    field_segs,
                    cwd=state.cwd,
                    noglob=noglob,
                    safe_mode=state.safe_mode,
                )
                all_args.extend(matched)
                warnings.extend(glob_warns)

    return all_args, warnings


__all__ = [
    "CommandRunner",
    "ExpansionError",
    "expand_scalar",
    "expand_words",
    "remove_quotes",
]
