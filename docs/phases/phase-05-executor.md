# Phase 5: Executor

## What was built

We built Carapace's variable store ([variables.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/variables.py)) and single-threaded command executor ([executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py)), and wired them into the REPL ([repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py), [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py)):
- `ShellState`: shell variables, `exported` set, `readonly` guards, special parameters (`$?`, `$$`, `$!`, `$#`, `$@`, `$*`, `$-`, `$0`, `$1..`), `command_hash` (cleared when `PATH` changes), and `clone_for_subshell()`.
- `resolve_executable()`: direct-path checks (`126`/`127`), `command_hash` cache, and `resolve_safe_path()` lookup.
- `spawn_external()`: `os.fork()` + signal handler reset (`SIG_DFL`) + `os.execve()` using argument lists only.
- `wait_to_exit_code()`, `wait_for_child()`, `reap_children()`, and `set_cloexec()`.
- `Executor`: runs `SimpleCommand` (bare & temporary prefix assignments), `Pipeline` (with `!` negation), `AndOrList` (`&&`, `||`), `CommandList`, `Group` (`{ ...; }`), and forked `Subshell` (`( ... )`).
- `--safe` CLI flag enabling strict safe mode.

## Why it is needed

Parsing an AST only describes *what* the user wants; the executor actually locates programs, isolates child processes, passes argument lists safely, tracks `$?`, and keeps subshells from mutating the parent shell's variables or working directory.

## How it works

```
  CommandList ──▶ Executor.execute()
                     ├── AndOrList (&& / || short-circuit)
                     ├── Pipeline  (! negation)
                     └── CommandNode
                           ├── Group    ──▶ execute in current ShellState
                           ├── Subshell ──▶ os.fork() + clone_for_subshell()
                           └── SimpleCommand
                                 ├── bare X=1  ──▶ ShellState.set_var()
                                 └── cmd args  ──▶ resolve_executable()
                                                     └── os.fork() + _restore_child_signals() + os.execve()
                                                           └── waitpid() -> $? + reap_children()
```

Key detail from [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py):
```python
pid = os.fork()
if pid == 0:
    try:
        _restore_child_signals()
        if cwd is not None:
            os.chdir(cwd)
        os.execve(exe_path, list(argv), dict(env))
    except OSError:
        os._exit(126)
```

## Try it yourself

Run a small script via stdin inside a temporary directory (never on real folders):
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(['--safe'], stdin_data='! false && touch ok.txt\n')
    print('exit:', r.returncode, 'created:', (sb.work / 'ok.txt').exists())"
```
Expected output:
```text
exit: 0 created: True
```

## Tests added

13 new tests across [test_variables.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_variables.py), [test_executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_executor.py), and [test_foundation.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_foundation.py) (65 total):
- `TestShellState` (4 tests): Shellshock env sanitization, `readonly` protection, `PATH` hash clearing, special parameters, and `clone_for_subshell()`.
- `TestExecutorBasics` (3 tests): `command_hash` + `--safe` PATH warnings, `126`/`127` errors, and `fork`/`execve` updating `$?`.
- `TestExecutorListsAndSubshells` (3 tests): bare vs prefix assignments, `!` + `&&`/`||` short-circuiting, and `Group` vs forked `Subshell` isolation.
- `TestExecutorSecurity` (2 tests): `set_cloexec()` non-inheritable fd check, `network_guard()` zero-network execution, and sanitized errors without env-value leakage.
- `TestFoundation` (+1 test): sandboxed REPL executing commands and recovering from syntax errors.

## Concepts and vocabulary

- **Command Hash**, **fork / execve**, **Close-on-Exec (`O_CLOEXEC`)**, **Zombie Process & Reaping**, **Exit Status (`$?`)**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **No `os.system`, `shell=True`, `eval`, or `exec`**: `spawn_external()` uses `os.fork()` + `os.execve(exe_path, list(argv), env)`, verified by `test_source_scan.py`.
- **No env-value leakage**: `ReadonlyVariableError` and command-not-found messages print only sanitized variable/command names via `sanitize_display()`, never values.
- **Child signal & fd hygiene**: Children reset signal handlers to `SIG_DFL` and internal fds use `set_cloexec()`.
- **Single-threaded shell**: Keeps `os.fork()` safe and predictable.

## Trade-offs and what was left out on purpose

- **Builtins, multi-stage `|` pipes, redirections, and expansions**: `Executor` runs external commands, assignments, lists, groups, and subshells now; builtins arrive in Phase 6, pipes/redirections in Phase 7, and expansions in Phase 8.

## Commits in this phase

Total commits in Phase 5: **16** (15 on `feat/phase-5-executor` + 1 `--no-ff` merge into `main`, bringing total repo commits to **72**):
1. `feat(variables): add ShellState for variables, exports, and readonly`
2. `feat(variables): clear command hash on PATH change and add subshell clone`
3. `test(variables): test variable scoping, readonly, and PATH hash clearing`
4. `feat(executor): add PATH lookup with safe-mode policy and command hash`
5. `feat(executor): implement fork/execve with signal and fd hygiene`
6. `feat(executor): add wait status decoding, zombie reaping, and Executor`
7. `test(executor): test PATH lookup, command hash, fork/exec, and status`
8. `feat(executor): handle prefix assignments and temporary command env`
9. `feat(executor): execute pipelines, ! negation, &&, ||, and lists`
10. `feat(executor): execute brace groups and forked subshells`
11. `test(executor): test assignments, lists, negation, and subshells`
12. `feat(repl): wire parser and executor into run_repl with --safe flag`
13. `test(repl): test command execution and syntax error recovery`
14. `test(security): verify zero-network, cloexec, and no env leakage in executor`
15. `docs(phase-5): add phase 5 executor teaching report and glossary`
16. `merge: phase 5 executor into main`

## What comes next

**Phase 6: Builtins (22 commits)** — implementing `src/carapace/builtins/` (special builtins vs regular builtins, option parsing, sanitized error messages): `cd` (with `-` and `CDPATH`), `pwd` (`-L`, `-P`), `echo`, `printf`, `exit`, `export`, `unset`, `readonly`, `set`, `shift`, `read` (`-r`, `-s`), `test` and `[`, `type`, `command`, `hash`, `alias`, `unalias`, `history`, `.` and `source`, `eval`, `exec`, `trap`, `wait`, `kill`, `umask`, `getopts`, `true`, `false`, `help`, and `explain`.
