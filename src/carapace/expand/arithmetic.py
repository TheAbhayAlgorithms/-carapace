"""Arithmetic expansion $((...)) using a dedicated recursive-descent parser (no eval)."""

from __future__ import annotations

import re

from carapace.expand.parameter import ExpansionError
from carapace.variables import ShellState

_ARITH_TOKEN_RE = re.compile(
    r"\s*(?:(0[xX][0-9a-fA-F]+|\d+)|([A-Za-z_][A-Za-z0-9_]*)"
    r"|(\*\*|<<|>>|<=|>=|==|!=|&&|\|\||[+\-*/%()?:&|^~!<>]))"
)


class _ArithParser:
    """Recursive-descent evaluator for integer shell arithmetic expressions."""

    def __init__(self, expr: str, state: ShellState) -> None:
        self.tokens: list[tuple[str, str]] = []
        pos = 0
        while pos < len(expr):
            if expr[pos].isspace():
                pos += 1
                continue
            match = _ARITH_TOKEN_RE.match(expr, pos)
            if not match:
                raise ExpansionError(f"invalid arithmetic token near {expr[pos : pos + 8]!r}")
            num, ident, op = match.groups()
            if num is not None:
                self.tokens.append(("NUM", num))
            elif ident is not None:
                self.tokens.append(("IDENT", ident))
            elif op is not None:
                self.tokens.append(("OP", op))
            pos = match.end()
        self.tokens.append(("EOF", ""))
        self.pos = 0
        self.state = state

    def _peek(self) -> tuple[str, str]:
        return self.tokens[self.pos]

    def _advance(self) -> tuple[str, str]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def evaluate(self) -> int:
        """Evaluate the full expression and ensure no trailing tokens remain."""
        if self._peek()[0] == "EOF":
            return 0
        val = self._parse_ternary()
        if self._peek()[0] != "EOF":
            raise ExpansionError(f"unexpected arithmetic token {self._peek()[1]!r}")
        return val

    def _parse_ternary(self) -> int:
        cond = self._parse_or()
        if self._peek() == ("OP", "?"):
            self._advance()
            t_val = self._parse_ternary()
            if self._peek() != ("OP", ":"):
                raise ExpansionError("expected ':' in ternary arithmetic expression")
            self._advance()
            f_val = self._parse_ternary()
            return t_val if cond != 0 else f_val
        return cond

    def _parse_or(self) -> int:
        val = self._parse_and()
        while self._peek() == ("OP", "||"):
            self._advance()
            rhs = self._parse_and()
            val = 1 if (val != 0 or rhs != 0) else 0
        return val

    def _parse_and(self) -> int:
        val = self._parse_bitor()
        while self._peek() == ("OP", "&&"):
            self._advance()
            rhs = self._parse_bitor()
            val = 1 if (val != 0 and rhs != 0) else 0
        return val

    def _parse_bitor(self) -> int:
        val = self._parse_bitxor()
        while self._peek() == ("OP", "|"):
            self._advance()
            val |= self._parse_bitxor()
        return val

    def _parse_bitxor(self) -> int:
        val = self._parse_bitand()
        while self._peek() == ("OP", "^"):
            self._advance()
            val ^= self._parse_bitand()
        return val

    def _parse_bitand(self) -> int:
        val = self._parse_eq()
        while self._peek() == ("OP", "&"):
            self._advance()
            val &= self._parse_eq()
        return val

    def _parse_eq(self) -> int:
        val = self._parse_rel()
        while self._peek()[0] == "OP" and self._peek()[1] in ("==", "!="):
            op = self._advance()[1]
            rhs = self._parse_rel()
            val = 1 if ((val == rhs) if op == "==" else (val != rhs)) else 0
        return val

    def _parse_rel(self) -> int:
        val = self._parse_shift()
        while self._peek()[0] == "OP" and self._peek()[1] in ("<", "<=", ">", ">="):
            op = self._advance()[1]
            rhs = self._parse_shift()
            if op == "<":
                val = 1 if val < rhs else 0
            elif op == "<=":
                val = 1 if val <= rhs else 0
            elif op == ">":
                val = 1 if val > rhs else 0
            else:
                val = 1 if val >= rhs else 0
        return val

    def _parse_shift(self) -> int:
        val = self._parse_add()
        while self._peek()[0] == "OP" and self._peek()[1] in ("<<", ">>"):
            op = self._advance()[1]
            rhs = self._parse_add()
            val = (val << rhs) if op == "<<" else (val >> rhs)
        return val

    def _parse_add(self) -> int:
        val = self._parse_mul()
        while self._peek()[0] == "OP" and self._peek()[1] in ("+", "-"):
            op = self._advance()[1]
            rhs = self._parse_mul()
            val = (val + rhs) if op == "+" else (val - rhs)
        return val

    def _parse_mul(self) -> int:
        val = self._parse_pow()
        while self._peek()[0] == "OP" and self._peek()[1] in ("*", "/", "%"):
            op = self._advance()[1]
            rhs = self._parse_pow()
            if op == "*":
                val *= rhs
            else:
                if rhs == 0:
                    raise ExpansionError("division by zero in arithmetic expression")
                if op == "/":
                    val = int(val / rhs)
                else:
                    val = val - int(val / rhs) * rhs
        return val

    def _parse_pow(self) -> int:
        base = self._parse_unary()
        if self._peek() == ("OP", "**"):
            self._advance()
            exp = self._parse_pow()
            if exp < 0:
                raise ExpansionError("negative exponent in integer arithmetic")
            return int(base**exp)
        return base

    def _parse_unary(self) -> int:
        if self._peek()[0] == "OP" and self._peek()[1] in ("+", "-", "!", "~"):
            op = self._advance()[1]
            val = self._parse_unary()
            if op == "+":
                return val
            if op == "-":
                return -val
            if op == "!":
                return 1 if val == 0 else 0
            return ~val
        return self._parse_primary()

    def _parse_primary(self) -> int:
        kind, text = self._peek()
        if kind == "NUM":
            self._advance()
            if text.startswith(("0x", "0X")):
                return int(text, 16)
            if text.startswith("0") and len(text) > 1:
                try:
                    return int(text, 8)
                except ValueError as exc:
                    raise ExpansionError(f"invalid octal literal {text!r}") from exc
            return int(text, 10)
        if kind == "IDENT":
            self._advance()
            raw = self.state.get(text, "0") or "0"
            try:
                return int(raw, 0)
            except ValueError:
                return 0
        if kind == "OP" and text == "(":
            self._advance()
            val = self._parse_ternary()
            if self._peek() != ("OP", ")"):
                raise ExpansionError("missing ')' in arithmetic expression")
            self._advance()
            return val
        raise ExpansionError(f"unexpected arithmetic token {text or 'EOF'!r}")


def evaluate_arithmetic(expr: str, state: ShellState) -> int:
    """Evaluate a shell arithmetic expression string without Python eval."""
    return _ArithParser(expr, state).evaluate()
