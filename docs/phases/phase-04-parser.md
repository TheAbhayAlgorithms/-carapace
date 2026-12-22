# Phase 4: Parser and AST

## What was built

We built Carapace's Abstract Syntax Tree ([ast.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/ast.py)) and recursive-descent parser ([parser.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/parser.py)), extended `--explain` mode with AST tree formatting ([explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py), [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py)), and added the first parser fuzz suite ([test_parser_fuzz.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_parser_fuzz.py)):
- AST nodes: `Assignment`, `Redirect`, `SimpleCommand`, `Subshell`, `Group`, `Pipeline`, `AndOrList`, `ListItem`, `CommandList`, `IfClause`, `WhileClause`, `UntilClause`, `ForClause`, `CaseClause`, and `FunctionDef`.
- Recursive-descent parsing for simple commands, prefix assignments, redirections (including `IO_NUMBER` and `HEREDOC_BODY` attachment), `!` pipelines, `&&`/`||` lists, `;`/`&`/newline separators, `( )` subshells, `{ }` groups, `if`/`while`/`until`/`for`/`case`, and `name()` functions.
- `ParseError(message, line, column)` for precise syntax errors.

## Why it is needed

Tokens alone are a flat list; they do not show which redirections belong to which command, whether `&&` binds tighter than `;`, or where an `if` block ends. An AST gives the executor (Phase 5) and control-flow engine (Phase 11) an unambiguous tree to run.

## How it works

```
  tokens ──▶ _parse_list()          (;, &, newline)
                 └── _parse_and_or()    (&&, ||)
                         └── _parse_pipeline()  (!, |)
                                 └── _parse_command()
                                         ├── ( ... )  -> Subshell
                                         ├── { ... }  -> Group
                                         ├── if/while/for/case/fn()
                                         └── SimpleCommand (assigns, words, redirs)
```

Key detail from [parser.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/parser.py):
```python
if not words:
    split = _split_assignment(tok.value)
    if split is not None:
        self._advance()
        assignments.append(Assignment(split[0], split[1], tok.line, tok.column))
        continue
```
`NAME=VAL` is only treated as an `Assignment` when it appears *before* the command name; `echo baz=3` keeps `baz=3` as a regular command argument.

## Try it yourself

Run `--explain` on a pipeline inside an `if` block:
```sh
PYTHONPATH=src python3 -m carapace --explain 'if true; then echo ok | cat; fi'
```
Expected output includes both `Tokens:` and:
```text
AST:
  Item[0]:
    Pipeline (1 cmd(s)):
      IfClause (1 branch(es)):
        Cond:
          Item[0]:
            Pipeline (1 cmd(s)):
              SimpleCommand: true
        Then:
          Item[0]:
            Pipeline (2 cmd(s)):
              SimpleCommand: echo ok
              SimpleCommand: cat
```

## Tests added

14 new tests across [test_parser.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_parser.py), [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py), and [test_parser_fuzz.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_parser_fuzz.py) (52 total):
- `TestParserSimpleCommands` (3 tests): empty input, `NAME=VAL` assignments vs args, `IO_NUMBER` + here-doc attachment.
- `TestParserPipelinesAndLists` (2 tests): `!` negated pipelines and `&&`/`||`/`;`/`&` lists.
- `TestParserGroupsAndSubshells` (2 tests): `( ... ) > out` and `{ ...; } | cat`.
- `TestParserCompoundCommands` (3 tests): `if/elif/else/fi`, `while`/`until`, `for`, `case/esac`, and `FunctionDef`.
- `TestParserSyntaxErrors` (1 test): exact `(line, column)` on unclosed subshells, groups, `if`, missing redirect targets, and trailing `|`.
- `TestExplainTokens` (+1 test): AST output and `ParseError` exit code `2` in sandbox.
- `TestParserFuzz` (2 tests): 700 seeded random fragment and ASCII inputs proving zero unhandled crashes.

## Concepts and vocabulary

- **AST (Abstract Syntax Tree)**, **Recursive-Descent Parser**, **Pipeline**, **And-Or List**, **Subshell `( ... )`**, **Brace Group `{ ...; }`**, **Fuzz Testing**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Sanitized AST display and errors**: `format_ast()` and `ParseError` CLI output pass every word, assignment, redirect target, and error message through `sanitize_display()`.
- **Crash-resilient parsing**: `TestParserFuzz` proves malformed/control-character inputs only yield `CommandList`, `LexerError`, or `ParseError` — never unhandled exceptions.

## Trade-offs and what was left out on purpose

- **Compound execution deferred**: `IfClause`, `WhileClause`, `UntilClause`, `ForClause`, `CaseClause`, and `FunctionDef` are parsed into AST nodes now; their runtime evaluation is implemented in Phase 11.

## Commits in this phase

Total commits in Phase 4: **20** (19 on `feat/phase-4-parser` + 1 `--no-ff` merge into `main`, bringing total repo commits to **56**):
1. `feat(ast): define Assignment, Redirect, and SimpleCommand AST nodes`
2. `feat(ast): define Pipeline, AndOrList, CommandList, Subshell, and Group`
3. `feat(ast): define compound command and FunctionDef AST nodes`
4. `feat(parser): add ParseError and Parser token cursor`
5. `feat(parser): parse prefix assignments and redirections including heredocs`
6. `test(parser): test simple commands, assignments, and redirections`
7. `feat(parser): parse pipelines with ! negation`
8. `feat(parser): parse &&, ||, ;, &, and newline command lists`
9. `test(parser): test pipelines, negation, and command lists`
10. `feat(parser): parse subshells ( ) and brace groups { } with redirections`
11. `test(parser): test subshells, brace groups, and trailing redirections`
12. `feat(parser): parse if/elif/else/fi and while/until compound commands`
13. `feat(parser): parse for, case, and function definitions`
14. `test(parser): test compound commands and function definitions`
15. `test(parser): test precise syntax error messages with line and column`
16. `feat(explain): add AST tree output to explain mode`
17. `test(explain): test AST tree output and ParseError handling`
18. `test(fuzz): add parser fuzz test for arbitrary token and ASCII inputs`
19. `docs(phase-4): add phase 4 parser teaching report and glossary`
20. `merge: phase 4 parser and AST into main`

## What comes next

**Phase 5: Executor (16 commits)** — building `src/carapace/variables.py` and `src/carapace/executor.py`: `PATH` lookup, command hash table, safe-mode `PATH` policy integration, `fork` and `execvp` using argument lists only, waiting and `$?` exit status, restoring default signals/umask/process group in children, close-on-exec for internal descriptors, reaping children, subshell isolation, and command-not-found handling.
