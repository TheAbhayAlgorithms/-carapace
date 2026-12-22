# Phase 3: Lexer

## What was built

We built Carapace's POSIX-style lexical analyzer ([tokens.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/tokens.py), [lexer.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/lexer.py)) and added token inspection to `--explain` mode ([explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py), [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py)):
- `TokenKind` (`WORD`, `IO_NUMBER`, `OPERATOR`, `NEWLINE`, `HEREDOC_BODY`, `EOF`), `Token`, and `LexerError(message, line, column)`.
- Longest-match operator matching (`<<-`, `&&`, `||`, `;;`, `<<`, `>>`, `<&`, `>&`, `<>`, `&>`, `|`, `;`, `&`, `<`, `>`, `(`, `)`).
- `IO_NUMBER` detection when an unquoted all-digit word immediately precedes `<` or `>`.
- `NEWLINE` as a first-class token, `#` comments, backslash escapes, and `\<newline>` line continuation.
- Single quotes (`'...'`), double quotes (`"..."`), and nested `$(...)` command substitutions inside double quotes (e.g. `"$(echo "*")"`).
- Here-document markers (`<<`, `<<-`) with quoted-delimiter detection and tab stripping.
- `--explain COMMAND` to print sanitized tokens without executing anything.

## Why it is needed

Splitting a command line on spaces with `str.split()` breaks on quotes (`echo "a b"`), operators without spaces (`a&&b`), comments, line continuations, here-documents, and nested substitutions like `"$(echo "*")"` where the inner quotes must not end the outer string. A dedicated lexer gives the parser exact token boundaries and source coordinates.

## How it works

```
  raw text ──▶ [Lexer.tokenize()]
                   ├── whitespace / # comment ──▶ skip
                   ├── \\\n                   ──▶ join lines
                   ├── longest operator       ──▶ OPERATOR (track << / <<-)
                   ├── newline                ──▶ NEWLINE (+ read HEREDOC_BODY)
                   └── word / quotes / $(...) ──▶ WORD (or IO_NUMBER)
```

Key detail from [lexer.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/lexer.py):
```python
if ch == "$" and self._peek(1) == "(":
    self._read_command_sub(chars)
    continue
```
Calling `_read_command_sub()` from inside `_read_double_quoted()` lets inner quotes and nested parentheses balance independently of the surrounding double quotes.

## Try it yourself

Run `--explain` inside the project folder to inspect tokens without executing anything:
```sh
PYTHONPATH=src python3 -m carapace --explain 'echo "$(echo "*")" && cat <<EOF'
```
Expected output:
```text
Tokens:
  0: WORD         'echo' (line 1, col 1)
  1: WORD         '"$(echo "*")"' (line 1, col 6) [quoted]
  2: OPERATOR     '&&' (line 1, col 20)
  3: WORD         'cat' (line 1, col 23)
  4: OPERATOR     '<<' (line 1, col 27)
  5: WORD         'EOF' (line 1, col 29)
  6: EOF          '' (line 1, col 32)
```

## Tests added

13 new tests across [test_lexer.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_lexer.py) and [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py) (38 total):
- `TestLexerBasics` (3 tests): words/tabs/newlines, `#` comments, longest-match operators, and `IO_NUMBER`.
- `TestLexerQuoting` (4 tests): single/double quotes, backslash escapes, `\<newline>` continuation, nested `"$(echo "*")"` quoting, and `LexerError` line/column on unterminated constructs.
- `TestLexerHereDocs` (3 tests): `<<EOF` body collection, `<<-'END'` tab stripping + `quoted=True`, and unterminated here-doc errors.
- `TestExplainTokens` (3 tests): sandboxed `--explain` CLI run proving no side effects, `sanitize_display()` escaping `\x1b` in tokens, and exit code `2` on `LexerError`.

## Concepts and vocabulary

- **Lexer (Tokenizer)**, **Token**, **Longest-Match Rule**, **Line Continuation**, **Here-Document**, **Explain Mode (`--explain`)**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Display sanitization in `--explain` and errors**: `format_tokens()` and CLI syntax error reporting route all token values and messages through `sanitize_display()`, preventing terminal escape injection when inspecting untrusted commands.
- **Zero execution in `--explain`**: `--explain` tokenizes and exits `0` (or `2` on syntax error) without invoking any subprocess or evaluator.
- **In-memory here-doc lexing**: Here-document bodies are collected into memory tokens rather than predictable temporary files (C.12).

## Trade-offs and what was left out on purpose

- **Quote markers remain in `WORD` values**: Keeping `'...'`, `"..."`, and `\` in the token string is intentional so Phase 8 (Expansion) can distinguish quoted vs unquoted characters before quote removal.
- **Backtick `` `...` `` command substitution**: Deferred or treated as literal/legacy in favor of POSIX `$(...)`.

## Commits in this phase

Total commits in Phase 3: **14** (13 on `feat/phase-3-lexer` + 1 `--no-ff` merge into `main`, bringing total repo commits to **36**):
1. `feat(tokens): define TokenKind, Token, and LexerError with position info`
2. `feat(lexer): tokenize words, whitespace, comments, and newlines`
3. `feat(lexer): implement longest-match operator and IO_NUMBER tokenization`
4. `test(lexer): test words, comments, newlines, and longest-match operators`
5. `feat(lexer): handle backslash escapes and escaped-newline continuation`
6. `feat(lexer): handle single and double quotes with unterminated errors`
7. `feat(lexer): track nested command substitution $(...) inside double quotes`
8. `test(lexer): test quoting, escapes, continuation, and nested $(...)`
9. `feat(lexer): support here-document markers and body collection`
10. `test(lexer): test here-doc markers, quoted delimiters, and tab stripping`
11. `feat(explain): add token formatting and --explain CLI flag`
12. `test(explain): test --explain token output in sandbox`
13. `docs(phase-3): add phase 3 lexer teaching report and glossary`
14. `merge: phase 3 lexer into main`

## What comes next

**Phase 4: Parser and AST (20 commits)** — building `src/carapace/ast.py` and `src/carapace/parser.py`: recursive-descent parser for simple commands (assignments, words, redirections), pipelines with `!` negation, lists with `;`, `&&`, `||`, `&`, subshells `( )`, groups `{ }`, compound command shells, precise syntax errors with line/column, tree output in `--explain`, and the first parser fuzz test.
