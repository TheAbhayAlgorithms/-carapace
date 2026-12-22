"""Explain mode: inspect tokens (and later parse trees/expansions) without execution."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.ast import (
    CaseClause,
    CommandList,
    CommandNode,
    ForClause,
    FunctionDef,
    Group,
    IfClause,
    Pipeline,
    SimpleCommand,
    Subshell,
    UntilClause,
    WhileClause,
)
from carapace.display import sanitize_display
from carapace.expand import ExpansionError, expand_words
from carapace.history import HistoryStore
from carapace.lexer import tokenize
from carapace.parser import Parser
from carapace.safe import check_destructive_command
from carapace.variables import ShellState
from carapace.tokens import Token
from carapace.variables import ShellState


def format_tokens(tokens: Sequence[Token]) -> str:
    """Format a token sequence for human inspection with sanitized values."""
    lines: list[str] = ["Tokens:"]
    for idx, tok in enumerate(tokens):
        safe_val = sanitize_display(tok.value)
        quoted_tag = " [quoted]" if tok.quoted else ""
        lines.append(
            f"  {idx}: {tok.kind.name:<12} {safe_val!r} "
            f"(line {tok.line}, col {tok.column}){quoted_tag}"
        )
    return "\n".join(lines)


def _format_node(node: CommandNode, indent: int, out: list[str]) -> None:
    """Append a readable indented representation of an AST CommandNode."""
    pad = "  " * indent
    if isinstance(node, SimpleCommand):
        words = " ".join(sanitize_display(w) for w in node.words)
        assigns = " ".join(
            f"{sanitize_display(a.name)}={sanitize_display(a.value)}"
            for a in node.assignments
        )
        redirs = " ".join(
            f"{'' if r.fd is None else r.fd}{r.op}{sanitize_display(r.target)}"
            for r in node.redirects
        )
        parts = [p for p in (assigns, words, redirs) if p]
        out.append(f"{pad}SimpleCommand: {' '.join(parts)}")
    elif isinstance(node, Subshell):
        out.append(f"{pad}Subshell:")
        _format_list(node.body, indent + 1, out)
    elif isinstance(node, Group):
        out.append(f"{pad}Group:")
        _format_list(node.body, indent + 1, out)
    elif isinstance(node, IfClause):
        out.append(f"{pad}IfClause ({len(node.branches)} branch(es)):")
        for cond, body in node.branches:
            out.append(f"{pad}  Cond:")
            _format_list(cond, indent + 2, out)
            out.append(f"{pad}  Then:")
            _format_list(body, indent + 2, out)
        if node.else_body is not None:
            out.append(f"{pad}  Else:")
            _format_list(node.else_body, indent + 2, out)
    elif isinstance(node, (WhileClause, UntilClause)):
        out.append(f"{pad}{type(node).__name__}:")
        _format_list(node.condition, indent + 1, out)
        _format_list(node.body, indent + 1, out)
    elif isinstance(node, ForClause):
        out.append(f"{pad}ForClause: {sanitize_display(node.name)}")
        _format_list(node.body, indent + 1, out)
    elif isinstance(node, CaseClause):
        out.append(f"{pad}CaseClause: {sanitize_display(node.word)}")
    elif isinstance(node, FunctionDef):
        out.append(f"{pad}FunctionDef: {sanitize_display(node.name)}()")
        _format_node(node.body, indent + 1, out)


def _format_pipeline(pipe: Pipeline, indent: int, out: list[str]) -> None:
    """Append a Pipeline node."""
    pad = "  " * indent
    neg = "!" if pipe.negated else ""
    out.append(f"{pad}Pipeline{neg} ({len(pipe.commands)} cmd(s)):")
    for cmd in pipe.commands:
        _format_node(cmd, indent + 1, out)


def _format_list(cmd_list: CommandList, indent: int, out: list[str]) -> None:
    """Append a CommandList node."""
    pad = "  " * indent
    for idx, item in enumerate(cmd_list.items):
        bg = " &" if item.background else ""
        out.append(f"{pad}Item[{idx}]{bg}:")
        _format_pipeline(item.and_or.first, indent + 1, out)
        for op, pipe in item.and_or.rest:
            out.append(f"{pad}  {op}")
            _format_pipeline(pipe, indent + 1, out)


def format_ast(cmd_list: CommandList) -> str:
    """Format a parsed CommandList AST for human inspection."""
    lines: list[str] = ["AST:"]
    if not cmd_list.items:
        lines.append("  <empty>")
        return "\n".join(lines)
    _format_list(cmd_list, 1, lines)
    return "\n".join(lines)


def format_expansions(cmd_list: CommandList, state: ShellState | None = None) -> str:
    """Format dry-run word expansions for SimpleCommands without executing anything."""
    st = state if state is not None else ShellState()
    lines: list[str] = ["Expansions:"]
    idx = 0
    for item in cmd_list.items:
        pipelines = [item.and_or.first] + [p for _, p in item.and_or.rest]
        for pipe in pipelines:
            for node in pipe.commands:
                if isinstance(node, SimpleCommand) and node.words:
                    try:
                        expanded, warns = expand_words(node.words, st, cmd_runner=None)
                        shown = [sanitize_display(w) for w in expanded]
                        lines.append(f"  cmd[{idx}]: {shown}")
                        for w in warns:
                            lines.append(f"    warning: {sanitize_display(w)}")
                    except ExpansionError as exc:
                        lines.append(f"  cmd[{idx}]: <error: {sanitize_display(str(exc))}>")
                    idx += 1
    if idx == 0:
        lines.append("  <none>")
    return "\n".join(lines)


def format_jobs_plan(cmd_list: CommandList) -> str:
    """Summarize foreground vs background process-group execution for each list item."""
    if not cmd_list.items:
        return "Job control:\n  <none>"
    lines: list[str] = ["Job control:"]
    for idx, item in enumerate(cmd_list.items):
        mode = "background (new pgid, updates $!)" if item.background else "foreground"
        lines.append(f"  Item[{idx}]: {mode}")
    return "\n".join(lines)


def format_history_policy(text: str) -> str:
    """Report whether interactive history would record or ignore text."""
    ignored = HistoryStore().should_ignore(text)
    status = "ignored (leading space, blank, or secret pattern)" if ignored else "recorded (0600 history)"
    return f"History:\n  {status}"


def format_safe_checks(cmd_list: CommandList, state: ShellState | None = None) -> str:
    """Report --safe / noclobber / destructive-command checks without executing."""
    st = state if state is not None else ShellState()
    notes: list[str] = []
    noclobber = st.safe_mode or ("C" in st.options)
    for item in cmd_list.items:
        pipelines = [item.and_or.first] + [p for _, p in item.and_or.rest]
        for pipe in pipelines:
            for node in pipe.commands:
                if isinstance(node, SimpleCommand):
                    if node.words:
                        try:
                            expanded, _ = expand_words(node.words, st, cmd_runner=None)
                        except ExpansionError:
                            expanded = list(node.words)
                        reason = check_destructive_command(expanded)
                        if reason is not None:
                            notes.append(f"  destructive guard: {sanitize_display(reason)}")
                    if noclobber and any(r.op == ">" for r in node.redirects):
                        notes.append("  noclobber: '>' will refuse to overwrite existing files")
    if not notes:
        notes.append("  <none>")
    return "Safety checks:\n" + "\n".join(notes)


def explain_command(text: str, state: ShellState | None = None) -> str:
    """Tokenize, parse, and preview expansions without executing anything."""
    tokens = tokenize(text)
    tree = Parser(tokens).parse()
    return (
        f"{format_tokens(tokens)}\n\n"
        f"{format_ast(tree)}\n\n"
        f"{format_expansions(tree, state)}\n\n"
        f"{format_jobs_plan(tree)}\n\n"
        f"{format_history_policy(text)}\n\n"
        f"{format_safe_checks(tree, state)}"
    )
