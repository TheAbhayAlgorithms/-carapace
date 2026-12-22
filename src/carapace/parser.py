"""Recursive-descent parser for Carapace."""

from __future__ import annotations

from collections.abc import Sequence

from carapace.ast import (
    AndOrList,
    Assignment,
    CaseClause,
    CaseItem,
    CommandList,
    CommandNode,
    ForClause,
    FunctionDef,
    Group,
    IfClause,
    ListItem,
    Pipeline,
    Redirect,
    SimpleCommand,
    Subshell,
    UntilClause,
    WhileClause,
)
from carapace.lexer import tokenize
from carapace.tokens import Token, TokenKind

REDIR_OPS = frozenset({">", ">>", "<", "<>", "<&", ">&", "&>", "<<", "<<-"})


def _split_assignment(word: str) -> tuple[str, str] | None:
    """If word is a valid NAME=VALUE assignment, return (name, value), else None."""
    if "=" not in word:
        return None
    name, value = word.split("=", 1)
    if not name or not (name[0].isalpha() or name[0] == "_"):
        return None
    if not all(ch.isalnum() or ch == "_" for ch in name):
        return None
    return name, value


class ParseError(ValueError):
    """Raised when the parser encounters invalid shell syntax."""

    def __init__(self, message: str, line: int, column: int) -> None:
        """Initialize ParseError with source line and column."""
        self.line = line
        self.column = column
        super().__init__(f"{message} (line {line}, column {column})")


class Parser:
    """Recursive-descent parser turning tokens into a Carapace AST."""

    def __init__(self, tokens: Sequence[Token]) -> None:
        """Initialize the parser with a token stream ending in EOF."""
        self.tokens = list(tokens)
        self.pos = 0
        self._pending_heredocs: list[Redirect] = []

    def _peek(self, offset: int = 0) -> Token:
        """Return token at current position + offset, clamped to EOF."""
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _advance(self) -> Token:
        """Consume and return the current token."""
        tok = self._peek()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _skip_newlines(self) -> None:
        """Skip NEWLINE tokens and attach any following HEREDOC_BODY tokens."""
        while self._peek().kind == TokenKind.NEWLINE:
            self._advance()
            while self._peek().kind == TokenKind.HEREDOC_BODY:
                body_tok = self._advance()
                if self._pending_heredocs:
                    redir = self._pending_heredocs.pop(0)
                    object.__setattr__(redir, "heredoc_body", body_tok.value)
                    object.__setattr__(redir, "heredoc_quoted", body_tok.quoted)

    def _is_redirect_start(self) -> bool:
        """Return True if the current token starts a redirection."""
        tok = self._peek()
        if tok.kind == TokenKind.IO_NUMBER:
            return self._peek(1).kind == TokenKind.OPERATOR and self._peek(1).value in REDIR_OPS
        return tok.kind == TokenKind.OPERATOR and tok.value in REDIR_OPS

    def _parse_redirect(self) -> Redirect:
        """Parse an optional IO_NUMBER, redirection operator, and target word."""
        fd: int | None = None
        start = self._peek()
        if start.kind == TokenKind.IO_NUMBER:
            fd = int(self._advance().value)
        op_tok = self._advance()
        target_tok = self._peek()
        if target_tok.kind != TokenKind.WORD:
            raise ParseError(
                f"expected redirection target after {op_tok.value!r}",
                target_tok.line,
                target_tok.column,
            )
        self._advance()
        redir = Redirect(
            fd=fd,
            op=op_tok.value,
            target=target_tok.value,
            line=start.line,
            column=start.column,
        )
        if op_tok.value in ("<<", "<<-"):
            self._pending_heredocs.append(redir)
        return redir

    def _parse_simple_command(self) -> SimpleCommand:
        """Parse a simple command with optional assignments, words, and redirections."""
        first = self._peek()
        assignments: list[Assignment] = []
        words: list[str] = []
        redirects: list[Redirect] = []

        while True:
            if self._is_redirect_start():
                redirects.append(self._parse_redirect())
                continue
            tok = self._peek()
            if tok.kind != TokenKind.WORD:
                break
            if not words:
                split = _split_assignment(tok.value)
                if split is not None:
                    self._advance()
                    assignments.append(Assignment(split[0], split[1], tok.line, tok.column))
                    continue
            words.append(self._advance().value)

        if not words and not assignments and not redirects:
            tok = self._peek()
            raise ParseError(
                f"unexpected token {tok.value or tok.kind.name!r}", tok.line, tok.column
            )
        return SimpleCommand(
            words=words,
            assignments=assignments,
            redirects=redirects,
            line=first.line,
            column=first.column,
        )

    def _parse_trailing_redirects(self) -> list[Redirect]:
        """Parse zero or more redirections following a compound command."""
        redirects: list[Redirect] = []
        while self._is_redirect_start():
            redirects.append(self._parse_redirect())
        return redirects

    def _parse_subshell(self) -> Subshell:
        """Parse a subshell: ( command_list )."""
        start = self._advance()  # consume "("
        body = self._parse_list(stop_ops=frozenset({")"}))
        if not (self._peek().kind == TokenKind.OPERATOR and self._peek().value == ")"):
            tok = self._peek()
            raise ParseError("expected ')' to close subshell", tok.line, tok.column)
        self._advance()
        if not body.items:
            raise ParseError("empty subshell", start.line, start.column)
        return Subshell(
            body=body,
            redirects=self._parse_trailing_redirects(),
            line=start.line,
            column=start.column,
        )

    def _parse_group(self) -> Group:
        """Parse a brace group: { command_list; }."""
        start = self._advance()  # consume "{"
        body = self._parse_list(stop_words=frozenset({"}",}))
        tok = self._peek()
        if not (tok.kind == TokenKind.WORD and not tok.quoted and tok.value == "}"):
            raise ParseError("expected '}' to close group", tok.line, tok.column)
        self._advance()
        if not body.items:
            raise ParseError("empty brace group", start.line, start.column)
        return Group(
            body=body,
            redirects=self._parse_trailing_redirects(),
            line=start.line,
            column=start.column,
        )

    def _is_word(self, word: str) -> bool:
        """Return True if the current token is an unquoted WORD matching word."""
        tok = self._peek()
        return tok.kind == TokenKind.WORD and not tok.quoted and tok.value == word

    def _expect_word(self, word: str) -> Token:
        """Consume an expected reserved word or raise ParseError."""
        tok = self._peek()
        if not self._is_word(word):
            raise ParseError(f"expected {word!r}", tok.line, tok.column)
        return self._advance()

    def _parse_if(self) -> IfClause:
        """Parse if cond then body [elif cond then body]* [else body] fi."""
        start = self._advance()  # consume "if"
        branches: list[tuple[CommandList, CommandList]] = []
        cond = self._parse_list(stop_words=frozenset({"then"}))
        self._expect_word("then")
        body = self._parse_list(stop_words=frozenset({"elif", "else", "fi"}))
        branches.append((cond, body))
        while self._is_word("elif"):
            self._advance()
            elif_cond = self._parse_list(stop_words=frozenset({"then"}))
            self._expect_word("then")
            elif_body = self._parse_list(stop_words=frozenset({"elif", "else", "fi"}))
            branches.append((elif_cond, elif_body))
        else_body: CommandList | None = None
        if self._is_word("else"):
            self._advance()
            else_body = self._parse_list(stop_words=frozenset({"fi"}))
        self._expect_word("fi")
        return IfClause(
            branches=branches,
            else_body=else_body,
            redirects=self._parse_trailing_redirects(),
            line=start.line,
            column=start.column,
        )

    def _parse_loop(self, keyword: str) -> WhileClause | UntilClause:
        """Parse while/until condition do body done."""
        start = self._advance()
        cond = self._parse_list(stop_words=frozenset({"do"}))
        self._expect_word("do")
        body = self._parse_list(stop_words=frozenset({"done"}))
        self._expect_word("done")
        redirects = self._parse_trailing_redirects()
        if keyword == "while":
            return WhileClause(cond, body, redirects, start.line, start.column)
        return UntilClause(cond, body, redirects, start.line, start.column)

    def _parse_for(self) -> ForClause:
        """Parse for name [in words...] ;|NL do body done."""
        start = self._advance()  # consume "for"
        name_tok = self._peek()
        if name_tok.kind != TokenKind.WORD or name_tok.quoted:
            raise ParseError("expected loop variable name after 'for'", name_tok.line, name_tok.column)
        self._advance()
        words: list[str] | None = None
        self._skip_newlines()
        if self._is_word("in"):
            self._advance()
            words = []
            while self._peek().kind == TokenKind.WORD:
                words.append(self._advance().value)
        if self._peek().kind == TokenKind.OPERATOR and self._peek().value == ";":
            self._advance()
        self._skip_newlines()
        self._expect_word("do")
        body = self._parse_list(stop_words=frozenset({"done"}))
        self._expect_word("done")
        return ForClause(
            name=name_tok.value,
            words=words,
            body=body,
            redirects=self._parse_trailing_redirects(),
            line=start.line,
            column=start.column,
        )

    def _parse_case(self) -> CaseClause:
        """Parse case word in [pattern) body ;;]* esac."""
        start = self._advance()  # consume "case"
        word_tok = self._peek()
        if word_tok.kind != TokenKind.WORD:
            raise ParseError("expected word after 'case'", word_tok.line, word_tok.column)
        self._advance()
        self._skip_newlines()
        self._expect_word("in")
        self._skip_newlines()
        items: list[CaseItem] = []
        while not self._is_word("esac"):
            if self._peek().kind == TokenKind.EOF:
                tok = self._peek()
                raise ParseError("expected 'esac' to close case", tok.line, tok.column)
            if self._peek().kind == TokenKind.OPERATOR and self._peek().value == "(":
                self._advance()
            patterns: list[str] = []
            pat_tok = self._peek()
            if pat_tok.kind != TokenKind.WORD:
                raise ParseError("expected case pattern", pat_tok.line, pat_tok.column)
            patterns.append(self._advance().value)
            while self._peek().kind == TokenKind.OPERATOR and self._peek().value == "|":
                self._advance()
                nxt = self._peek()
                if nxt.kind != TokenKind.WORD:
                    raise ParseError("expected case pattern after '|'", nxt.line, nxt.column)
                patterns.append(self._advance().value)
            if not (self._peek().kind == TokenKind.OPERATOR and self._peek().value == ")"):
                tok = self._peek()
                raise ParseError("expected ')' after case pattern", tok.line, tok.column)
            self._advance()
            body = self._parse_list(stop_ops=frozenset({";;"}), stop_words=frozenset({"esac"}))
            items.append(CaseItem(patterns=patterns, body=body))
            if self._peek().kind == TokenKind.OPERATOR and self._peek().value == ";;":
                self._advance()
            self._skip_newlines()
        self._expect_word("esac")
        return CaseClause(
            word=word_tok.value,
            items=items,
            redirects=self._parse_trailing_redirects(),
            line=start.line,
            column=start.column,
        )

    def _is_function_def(self) -> bool:
        """Return True if current tokens match `name ( )`."""
        t0, t1, t2 = self._peek(0), self._peek(1), self._peek(2)
        return (
            t0.kind == TokenKind.WORD
            and not t0.quoted
            and t1.kind == TokenKind.OPERATOR
            and t1.value == "("
            and t2.kind == TokenKind.OPERATOR
            and t2.value == ")"
        )

    def _parse_function_def(self) -> FunctionDef:
        """Parse name() compound_command."""
        name_tok = self._advance()
        self._advance()  # "("
        self._advance()  # ")"
        self._skip_newlines()
        body = self._parse_command()
        return FunctionDef(
            name=name_tok.value,
            body=body,
            line=name_tok.line,
            column=name_tok.column,
        )

    def _parse_command(self) -> CommandNode:
        """Parse a simple command, compound command, or function definition."""
        tok = self._peek()
        if self._is_function_def():
            return self._parse_function_def()
        if tok.kind == TokenKind.OPERATOR and tok.value == "(":
            return self._parse_subshell()
        if tok.kind == TokenKind.WORD and not tok.quoted:
            if tok.value == "{":
                return self._parse_group()
            if tok.value == "if":
                return self._parse_if()
            if tok.value in ("while", "until"):
                return self._parse_loop(tok.value)
            if tok.value == "for":
                return self._parse_for()
            if tok.value == "case":
                return self._parse_case()
        return self._parse_simple_command()

    def _parse_pipeline(self) -> Pipeline:
        """Parse an optional ! negation followed by one or more | commands."""
        first = self._peek()
        negated = False
        if first.kind == TokenKind.WORD and first.value == "!" and not first.quoted:
            negated = True
            self._advance()
        commands: list[CommandNode] = [self._parse_command()]
        while self._peek().kind == TokenKind.OPERATOR and self._peek().value == "|":
            self._advance()
            self._skip_newlines()
            commands.append(self._parse_command())
        return Pipeline(
            commands=commands,
            negated=negated,
            line=first.line,
            column=first.column,
        )

    def _parse_and_or(self) -> AndOrList:
        """Parse pipelines joined by && or ||."""
        first = self._parse_pipeline()
        rest: list[tuple[str, Pipeline]] = []
        while self._peek().kind == TokenKind.OPERATOR and self._peek().value in ("&&", "||"):
            op = self._advance().value
            self._skip_newlines()
            rest.append((op, self._parse_pipeline()))
        return AndOrList(first=first, rest=rest)

    def _at_list_stop(
        self,
        stop_ops: frozenset[str],
        stop_words: frozenset[str],
    ) -> bool:
        """Return True if the current token terminates the current CommandList."""
        tok = self._peek()
        if tok.kind == TokenKind.EOF:
            return True
        if tok.kind == TokenKind.OPERATOR and tok.value in stop_ops:
            return True
        if tok.kind == TokenKind.WORD and not tok.quoted and tok.value in stop_words:
            return True
        return False

    def _parse_list(
        self,
        stop_ops: frozenset[str] = frozenset(),
        stop_words: frozenset[str] = frozenset(),
    ) -> CommandList:
        """Parse a sequence of AndOrLists separated by ;, &, or NEWLINE."""
        items: list[ListItem] = []
        self._skip_newlines()
        while not self._at_list_stop(stop_ops, stop_words):
            and_or = self._parse_and_or()
            background = False
            tok = self._peek()
            if tok.kind == TokenKind.OPERATOR and tok.value in (";", "&"):
                background = tok.value == "&"
                self._advance()
                items.append(ListItem(and_or=and_or, background=background))
                self._skip_newlines()
            elif tok.kind == TokenKind.NEWLINE:
                items.append(ListItem(and_or=and_or, background=False))
                self._skip_newlines()
            else:
                items.append(ListItem(and_or=and_or, background=False))
                break
        return CommandList(items=items)

    def parse(self) -> CommandList:
        """Parse the token stream into a top-level CommandList."""
        result = self._parse_list()
        if self._peek().kind != TokenKind.EOF:
            tok = self._peek()
            raise ParseError(
                f"unexpected token {tok.value or tok.kind.name!r}", tok.line, tok.column
            )
        return result


def parse(text: str) -> CommandList:
    """Lex and parse shell source text into a CommandList AST."""
    return Parser(tokenize(text)).parse()


__all__ = ["ParseError", "Parser", "parse"]
