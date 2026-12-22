# Phase 6: Builtins

## What was built

We implemented Carapace's full builtin suite under `src/carapace/builtins/` and wired builtin dispatch into `Executor` and `run_repl()`:
- [\_\_init\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/__init__.py): `BuiltinContext`, `ShellExit`, and separate `SPECIAL_BUILTINS` vs `REGULAR_BUILTINS` registries.
- [nav.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/nav.py): `cd` (with `-`, `OLDPWD`, `HOME`, `CDPATH`) and `pwd` (`-L`, `-P`).
- [io.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/io.py): `echo` (`-n`, `-e`, `-E`), `printf`, and `read` (`-r`, `-s` silent TTY mode, `-p`, `IFS` splitting).
- [vars.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/vars.py): `export`, `unset`, `readonly`, `set` (`-e`, `-u`, `-x`, `-f`, `-C`, `-n`, `-v`, `-o pipefail`, `--`), and `shift`.
- [control.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/control.py): `exit`, `true`, `false`, `.` / `source`, `eval` (via Carapace's parser/executor), and `exec` (via `os.execve`).
- [introspect.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/introspect.py): `test` and `[`, `type`, `command` (`-v`, `-V`, `-p`), `hash` (`-r`), and `getopts`.
- [env_misc.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/env_misc.py): `alias`, `unalias`, `history` (`-c`), `trap`, `wait`, `kill`, `umask`, `help`, and `explain`.

## Why it is needed

Commands like `cd`, `export`, `exit`, `set`, and `umask` *cannot* be external programs: an external child process cannot change the parent shell's working directory, environment variables, or file-creation mask. Separating special builtins from regular ones also matches POSIX command-search rules.

## How it works

```
  SimpleCommand(words=[name, *args])
         │
         ├──▶ lookup_builtin(name)
         │       ├── SPECIAL_BUILTINS (exit, export, unset, readonly, set, shift, ., eval, exec, trap)
         │       └── REGULAR_BUILTINS (cd, pwd, echo, printf, read, test, [, type, command, hash, ...)
         │
         └──▶ resolve_executable(name) ──▶ fork() + execve()
```

Key detail from [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py):
```python
builtin_fn = lookup_builtin(exe_name)
if builtin_fn is not None:
    ctx = BuiltinContext(
        state=self.state,
        stdin=self.stdin,
        stdout=self.stdout,
        stderr=self.stderr,
        executor=self,
    )
    status = builtin_fn(cmd.words[1:], ctx)
    self.state.last_status = status
    return status
```

## Try it yourself

Run builtins inside the sandboxed REPL:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(stdin_data='export GREETING=hi\necho ok\ntest -n ok\nexit 0\n')
    print('exit:', r.returncode, 'stdout:', repr(r.stdout))"
```
Expected output:
```text
exit: 0 stdout: 'ok\n'
```

## Tests added

19 new tests across 6 new test files (84 total):
- [test_builtins_nav.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_nav.py) (2 tests): `cd`, `OLDPWD`/`-`, `CDPATH`, `pwd -L/-P`, missing dir error.
- [test_builtins_io.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_io.py) (3 tests): `echo -ne`, `printf`, `read -r`, `read -s`, `IFS` field splitting, EOF.
- [test_builtins_vars.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_vars.py) (2 tests): `export`, `unset`, `readonly`, `set -eu -o pipefail`, `shift`.
- [test_builtins_control.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_control.py) (3 tests): `true`, `false`, `exit` (`ShellExit`), `eval`, `source`, `exec`.
- [test_builtins_introspect.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_introspect.py) (3 tests): `test` / `[`, `type`, `command -v`, `hash -r`, `getopts`.
- [test_builtins_misc.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_misc.py) (3 tests): `alias`, `unalias`, `history -c`, `trap`, `wait`, `kill`, `umask`, `help`, `explain`.
- [test_builtins_dispatch.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_builtins_dispatch.py) (3 tests): special vs regular classification, end-to-end dispatch, and error sanitization without env-value leakage.

## Concepts and vocabulary

- **Builtin Command**, **Special Builtin**, **Regular Builtin**, **CDPATH**, **getopts**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Safe `eval` and `exec`**: `builtin_eval` parses and executes Carapace ASTs via `carapace.parser.parse()` (never Python's `eval()`), and `builtin_exec` uses `os.execve()` with an argument list. `test_source_scan.py` passes cleanly.
- **Silent `read -s`**: Disables `termios.ECHO` on TTYs so passwords are never echoed.
- **Sanitized errors, zero env-value leakage**: Builtin errors route names/messages through `sanitize_display()` and never print environment variable values.

## Trade-offs and what was left out on purpose

- **Shell functions & `jobs`/`fg`/`bg`**: `SPECIAL_BUILTINS` includes `return`/`break`/`continue` names for Phase 11, and job-control builtins (`jobs`, `fg`, `bg`) are added in Phase 9.
- **Alias expansion in lexer/config**: `alias`/`unalias` store definitions in `ShellState.aliases`; expansion at parse/config time is wired in Phase 12.

## Commits in this phase

Total commits in Phase 6: **22** (21 on `feat/phase-6-builtins` + 1 `--no-ff` merge into `main`, bringing total repo commits to **94**):
1. `feat(builtins): add builtin registry separating special and regular`
2. `feat(builtins): implement cd (with - and CDPATH) and pwd (-L, -P)`
3. `test(builtins): test cd, OLDPWD, CDPATH, and pwd in sandbox`
4. `feat(builtins): implement echo and printf`
5. `feat(builtins): implement read with -r and silent -s`
6. `test(builtins): test echo, printf, and read (-r, -s) in sandbox`
7. `feat(builtins): implement export, unset, and readonly`
8. `feat(builtins): implement set and shift special builtins`
9. `test(builtins): test export, unset, readonly, set, and shift`
10. `feat(builtins): implement exit, true, false, source/., eval, and exec`
11. `test(builtins): test exit, true, false, source, eval, and exec`
12. `feat(builtins): implement test and [ expression evaluator`
13. `feat(builtins): implement type, command, hash, and getopts`
14. `test(builtins): test test/[, type, command, hash, and getopts`
15. `feat(builtins): implement alias, unalias, and history (-c)`
16. `feat(builtins): implement trap, wait, kill, umask, help, and explain`
17. `test(builtins): test alias, history, trap, wait, kill, umask, help, explain`
18. `feat(executor): dispatch special and regular builtins before PATH lookup`
19. `test(executor): test builtin dispatch and ShellExit handling`
20. `test(security): verify builtins sanitize errors and omit env values`
21. `docs(phase-6): add phase 6 builtins teaching report and glossary`
22. `merge: phase 6 builtins into main`

## What comes next

**Phase 7: Pipes and redirections (16 commits)** — building `src/carapace/redirect.py` and multi-stage `|` pipeline execution in `executor.py`: all redirection forms (`>`, `>>`, `<`, `<>`, `n>`, `n<`, `n>&m`, `&>`), here-documents via pipes/memory (never temporary files), `noclobber` (`set -C`), and strict descriptor hygiene (close every unused pipe end, `set_cloexec`, zero leaks into children, including pipelines that stop early like `yes | head`).
