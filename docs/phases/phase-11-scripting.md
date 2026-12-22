# Phase 11: Scripting

## What was built

We built Carapace's full POSIX scripting and control-flow engine across [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py), [variables.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/variables.py), [builtins/control.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/control.py), [builtins/vars.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/vars.py), [builtins/env_misc.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/env_misc.py), [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py), and [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py):
- **Control flow**: `IfClause` (`if`/`elif`/`else`/`fi`), `WhileClause`, `UntilClause`, `ForClause` (`for name [in words...]`, defaulting to `"$@"`), `CaseClause` (`case`/`in`/`esac` with `fnmatch` pattern matching), and multi-level `break` / `continue`, plus multi-line compound buffering in [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py).
- **Functions & scoping**: `FunctionDef` registration, function invocation (`special builtins > functions > regular builtins > external`), `local` variable frames (`push_local_scope`/`pop_local_scope`), positional parameters (`$1..$N`, `$#`, `$@`), `return`, `unset -f`, and `max_function_depth = 100` recursion guard.
- **Set options**: `-e` (`errexit` with condition/`&&`/`||`/`!` suppression), `-u` (`nounset` fatal in non-interactive scripts), `-x` (`xtrace` with `sanitize_display()`), `-n` (`noexec`), `-v` (`verbose`), alongside `-f` (`noglob`), `-C` (`noclobber`), and `-o pipefail`.
- **Traps & script files**: `EXIT`, `ERR`, and signal traps (`SIGUSR1`, `SIGINT`, etc.) via `run_trap()` / `install_signal_trap()`, and `carapace <script> [args...]` CLI execution setting `$0` and `$1..$#`.

## Why it is needed

Real shell scripts rely on conditionals, loops, pattern matching (`case`), reusable functions with `local` variables, strict error modes (`set -euo pipefail`), and cleanup `trap` handlers. Implementing them directly on the AST keeps execution fast, structured, and free of `eval` on strings.

## How it works

```
  carapace script.sh a b
       │
       ├── $0 = "script.sh", $@ = ["a", "b"]
       ├── AST nodes: IfClause / WhileClause / UntilClause / ForClause / CaseClause / FunctionDef
       ├── Control exceptions: LoopBreak(N), LoopContinue(N), FunctionReturn(code), ShellExit(code)
       └── Traps: ERR on eligible non-zero status; EXIT on ShellExit or EOF
```

Key detail from [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py):
```python
def _eval_condition(self, cond: CommandList) -> int:
    """Evaluate a loop/if condition with errexit temporarily suppressed."""
    prev = self._in_condition
    self._in_condition = True
    try:
        return self.execute(cond)
    finally:
        self._in_condition = prev
```

## Try it yourself

Run a script file with positional parameters, a function, and an `EXIT` trap inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    (sb.work / 'hi.sh').write_text('trap \"echo bye\" EXIT\nf() { local x=ok; echo \$x:\$1; }\nf world\n')
    print(sb.run_carapace(['hi.sh']).stdout)"
```
Expected output:
```text
ok:world
bye
```

## Tests added

11 new tests across [test_scripting_flow.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_scripting_flow.py), [test_scripting_functions.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_scripting_functions.py), [test_scripting_options.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_scripting_options.py), [test_scripting_traps.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_scripting_traps.py), and [test_scripting_cli.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_scripting_cli.py) (142 total):
- `TestScriptingControlFlow` (3 tests): `if/elif/else/fi`, `while`, `until`, `for`, `break`/`break 2`, `continue`, and `case/in/esac`.
- `TestScriptingFunctions` (2 tests): function positional params, `local` shadowing, `return 42`, `unset -f`, and recursion depth limit.
- `TestScriptingOptions` (2 tests): `set -e` (including `if`/`!`/`||` suppression), `-u`, `-x`, `-n`, `-v`, `-f`, `-C`, and `-o pipefail`.
- `TestScriptingTraps` (2 tests): `EXIT`, `ERR`, and `SIGUSR1` trap execution.
- `TestScriptingCLI` (2 tests): `carapace demo.sh alpha --beta gamma` (`$0`, `$#`, `$1..$3`, `EXIT` trap) and missing script `127`.

## Concepts and vocabulary

- **Compound Command**, **Dynamic Local Scoping (`local`)**, **`errexit` (`set -e`)**, **`nounset` (`set -u`)**, **`xtrace` (`set -x`)**, **Trap (`EXIT` / `ERR`)**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Bounded recursion**: `max_function_depth = 100` prevents uncontrolled shell recursion from exhausting the Python call stack.
- **Sanitized traces & errors**: `set -x` traces and `set -u` unbound-variable errors pass through `sanitize_display()`.
- **Safe `PATH` preserved for `source`/`.`**: Script sourcing uses `resolve_safe_path()` and never trusts relative `PATH` entries in `--safe` mode.

## Trade-offs and what was left out on purpose

- **Dynamic vs lexical `local`**: Like POSIX/bash/dash, `local` uses dynamic scoping within the call stack (`local_scopes` frame) rather than lexical closures.

## Commits in this phase

Total commits in Phase 11: **14** (13 on `feat/phase-11-scripting` + 1 `--no-ff` merge into `main`, bringing total repo commits to **180**):
1. `feat(executor): implement IfClause (if/elif/else/fi) with redirections`
2. `feat(executor): implement WhileClause, UntilClause, ForClause, break, and continue`
3. `feat(executor): implement CaseClause (case/in/esac) pattern matching`
4. `test(scripting): test if/elif/else, while, until, for, case, break, and continue`
5. `feat(functions): implement FunctionDef, local variables, positional params, and return`
6. `test(functions): test functions, local scoping, return, and recursion limit`
7. `feat(options): implement set -e, -u, -x, -n, and -v semantics`
8. `test(options): test set -e, -u, -x, -f, -C, -n, -v, and pipefail`
9. `feat(traps): execute EXIT, ERR, and signal traps in Executor and REPL`
10. `test(traps): test EXIT, ERR, and signal traps in Sandbox`
11. `feat(cli): support running script files with $0 and positional args`
12. `test(cli): test script file execution and positional parameters in Sandbox`
13. `docs(phase-11): add phase 11 scripting teaching report and glossary`
14. `merge: phase 11 scripting into main`

## What comes next

**Phase 12: Config and Safe Mode (8 commits)** — loading `~/.carapacerc` only after the owner/permission safety check, aliases and options from config, `--safe` guards (`noclobber` default, destructive-pattern confirmation, dash-leading wildcard warnings), and polishing `--explain` mode.
