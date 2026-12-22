# Phase 8: Expansion

## What was built

We built Carapace's POSIX-ordered word expansion package in `src/carapace/expand/` and integrated it into [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py) and [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py):
- [brace.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/brace.py): Documented bash-style brace expansion (`{a,b}`, `{1..5}`, `{5..1..2}`) respecting quotes and escapes.
- [tilde.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/tilde.py): Unquoted `~` and `~/path` expansion using `HOME` (plus `~user` only when `getpwnam` resolves safely, never touching network).
- [parameter.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/parameter.py): Full POSIX parameter expansion (`$x`, `${x}`, `${x:-d}`, `${x:=d}`, `${x:?m}`, `${x:+a}`, `${#x}`, `${x%p}`, `${x%%p}`, `${x#p}`, `${x##p}`, and unbraced `$?`, `$#`, `$@`, `$*`, `$$`, `$0`–`$9`).
- [arithmetic.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/arithmetic.py): Recursive-descent C-style integer arithmetic parser for `$((...))` (`+ - * / % **`, shifts, bitwise, comparisons, `&& || !`, ternary `?:`, `= += -= ...`, `++ --`), completely free of `eval`/`exec`.
- [command_sub.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/command_sub.py): Pipe-based `$(...)` command substitution via `os.pipe()` + `fork()` with `set_cloexec()`, stripping trailing newlines.
- [split.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/split.py): Quote-aware `IFS` field splitting (whitespace vs non-whitespace `IFS` delimiters, preserving quoted segments and `"$@"`).
- [glob.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/glob.py): Pathname globbing (`*`, `?`, `[...]`) respecting `set -f` (`noglob`), keeping each matched filename as a single `argv` element even with spaces/newlines, and emitting a `--safe` warning when an unquoted glob matches a leading `-` filename.
- [quotes.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/quotes.py) & [\_\_init\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/__init__.py): Quote removal (`'...'`, `"..."`, `\`), full `expand_words()` / `expand_scalar()` pipeline, and `expand_heredoc_body()` for unquoted `<<EOF` here-documents.
- [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py): Dry-run expansion preview in `--explain` (without running `$(...)` side effects).

## Why it is needed

Without expansion, shell scripts cannot reference variables (`$PATH`, `${x:-default}`), compute math (`$((i + 1))`), capture command output (`$(pwd)`), or match files (`*.py`). Doing expansion in strict POSIX order — **before** splitting and globbing, and **never** re-evaluating expanded text through `eval` or a second parser pass — prevents classic injection bugs when filenames or variables contain spaces, quotes, newlines, or leading dashes.

## How it works

```
  word ─▶ brace ─▶ tilde ─▶ param / $(cmd) / $((arith)) ─▶ IFS split ─▶ glob ─▶ quote removal ─▶ argv[]
```

Key detail from [expand/\_\_init\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/__init__.py):
```python
def expand_words(
    words: Sequence[str],
    state: ShellState,
    *,
    cmd_runner: CommandRunner | None = None,
    warn_fn: Callable[[str], None] | None = None,
) -> list[str]:
```

## Try it yourself

Run variable, arithmetic, command substitution, globbing, and heredoc expansion inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(stdin_data='X=3; echo \$((X * 4))\ncat <<EOF\nval=\$X\nEOF\n')
    print(r.stdout)"
```
Expected output:
```text
12
val=3
```

## Tests added

15 new tests across [test_expand_basic.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_expand_basic.py), [test_expand_arith.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_expand_arith.py), [test_expand_cmdsub.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_expand_cmdsub.py), [test_expand_pipeline.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_expand_pipeline.py), [test_expand_nasty.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_expand_nasty.py), and [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py) (106 total):
- `TestExpandBasic`: brace lists/ranges, tilde `~`/`~/dir`, and all POSIX parameter forms.
- `TestExpandArithmetic`: operator precedence, variables, ternary, assignment, and division-by-zero errors.
- `TestCommandSubstitution`: pipe-based `$(...)`, nested quotes, and exit status propagation.
- `TestExpandPipeline`: `IFS` splitting, globbing, `noglob`, end-to-end `Executor` expansion, and `<<EOF` vs `<<'EOF'` heredocs.
- `TestExpandNastyFilenames` & `TestExpandSecurity`: `-rf` dash filenames, spaces/newlines/ANSI escapes, zero-network guard, and plain-data `env` preservation.
- `TestExplainMode`: `--explain` dry-run expansion output.

## Concepts and vocabulary

- **POSIX Expansion Order**, **IFS (Internal Field Separator)**, **Pathname Expansion (Globbing)**, **Command Substitution (`$(...)`)**, **Arithmetic Expansion (`$((...))`)**, **Quote Removal**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **No `eval` / `exec` in `$((...))` (A.1 / C.1)**: [arithmetic.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/expand/arithmetic.py) uses a dedicated recursive-descent parser and integer evaluator.
- **No re-parsing of expanded values (C.6)**: Expanded variable values are kept as `WordSegment`s and only undergo `IFS` splitting + globbing when unquoted — never re-tokenized as shell syntax.
- **Nasty filename & option-injection defense (C.7 / C.9)**: Every glob match becomes a single `argv` element regardless of spaces, newlines, or ANSI escapes, and `--safe` warns when an unquoted glob matches a filename starting with `-`.
- **Zero-network & plain-data env**: Verified by unit tests with `network_guard` and `BASH_FUNC_*` checks.

## Trade-offs and what was left out on purpose

- **Backticks `` `...` ``**: Carapace intentionally focuses on `$(...)` for command substitution (easier to nest cleanly and free of backslash-escaping surprises).
- **Locale-specific glob collation**: Globbing uses deterministic Unicode codepoint ordering (`sorted(...)`) via `fnmatch` without importing locale state.

## Commits in this phase

Total commits in Phase 8: **22** (21 on `feat/phase-8-expansion` + 1 `--no-ff` merge into `main`, bringing total repo commits to **132**):
1. `feat(expand): add brace expansion (documented extension)`
2. `test(expand): test brace expansion lists and integer ranges`
3. `feat(expand): add tilde expansion (~ and ~/path)`
4. `feat(expand): add POSIX parameter expansion`
5. `test(expand): test tilde and all POSIX parameter expansion forms`
6. `feat(expand): add arithmetic expression parser for $((...))`
7. `test(expand): test arithmetic parser precedence, variables, and errors`
8. `feat(expand): add command substitution $(...) via os.pipe()`
9. `test(expand): test command substitution via pipe`
10. `feat(expand): add quote-aware IFS field splitting`
11. `feat(expand): add pathname globbing with noglob and dash warning`
12. `feat(expand): add quote removal and POSIX expansion pipeline`
13. `test(expand): test field splitting, globbing, and quote removal`
14. `test(security): test nasty filenames (dash, newline, ANSI, spaces)`
15. `feat(executor): integrate POSIX word, assignment, and redirect expansion`
16. `test(executor): test end-to-end variable, arithmetic, and glob expansion`
17. `feat(explain): add dry-run expansion preview to --explain`
18. `test(explain): test --explain expansion output in sandbox`
19. `test(security): verify zero-network and plain-data env in expansion`
20. `feat(expand): expand unquoted here-document bodies`
21. `docs(phase-8): add phase 8 expansion teaching report and glossary`
22. `merge: phase 8 expansion into main`

## What comes next

**Phase 9: Control Flow and Functions (22 commits)** — implementing `if/elif/else/fi`, `while/until/do/done`, `for/in/do/done`, `case/in/esac`, `break`/`continue`, shell function definitions and calls (`local`, `return`), recursion depth limit, and `--explain` control-flow summaries.
