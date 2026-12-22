# Phase 9: Job Control

## What was built

We built Carapace's POSIX job-control subsystem in [jobs.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/jobs.py) and wired it across [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py), [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py), [builtins/jobs.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/jobs.py), [builtins/env_misc.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/env_misc.py), and [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py):
- `JobStatus`, `ProcessEntry`, `Job`, and `JobTable` supporting `%+`, `%%`, `%-`, `%N`, `%prefix`, and `%?substr` jobspec lookup, `WNOHANG | WUNTRACED | WCONTINUED` status polling, and ANSI-sanitized job formatting.
- `JobController`: puts the interactive shell in its own process group (`os.setpgid`), waits until it owns the foreground terminal (`os.tcgetpgrp` / `SIGTTIN`), ignores `SIGINT`, `SIGQUIT`, `SIGTSTP`, `SIGTTIN`, and `SIGTTOU` while interactive, saves/restores `termios` attributes, and safely hands terminal ownership to foreground jobs (`os.tcsetpgrp`) while ignoring `SIGTTOU`.
- `Executor` job-group execution: calls `set_pgid_safe` in **both** parent and child for external commands, subshells, and multi-stage pipelines, waits with `os.WUNTRACED`, handles `Ctrl-Z` (`SIGTSTP`) stops, and runs `&` commands asynchronously in their own process group while updating `$!`.
- Builtins `jobs [-l | -p]`, `fg [jobspec]`, and `bg [jobspec ...]`, plus `%jobspec` support in `wait` and `kill`.
- Interactive REPL hook in [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py) to initialize terminal job control and notify completed background jobs before each prompt.
- Dry-run job-control summary in `--explain`.

## Why it is needed

Without job control, pressing `Ctrl-C` in an interactive shell kills the shell itself instead of the running program, `Ctrl-Z` cannot suspend a long-running command, and `&` background jobs cannot be listed, resumed (`bg`), or brought back to the foreground (`fg`). Giving each job its own process group (`pgid`) and transferring terminal ownership via `tcsetpgrp` ensures signals from the keyboard reach only the active foreground job.

## How it works

```
  Interactive Shell (pgid = shell_pid, ignores SIGINT/SIGQUIT/SIGTSTP/SIGTTIN/SIGTTOU)
       │
       ├── fork() + setpgid(pid, job_pgid) in BOTH parent and child
       ├── restore_child_signals() in child before execve()
       ├── tcsetpgrp(tty, job_pgid) ──▶ foreground job receives Ctrl-C / Ctrl-Z
       └── waitpid(-job_pgid, WUNTRACED)
              ├── WIFSTOPPED  ──▶ save job.tmodes, tcsetpgrp(tty, shell_pgid), restore shell_tmodes
              └── WIFEXITED   ──▶ tcsetpgrp(tty, shell_pgid), restore shell_tmodes, remove job
```

Key detail from [jobs.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/jobs.py):
```python
def give_terminal_to(self, pgid: int, tmodes: list[Any] | None = None) -> None:
    """Hand controlling terminal ownership to pgid while ignoring SIGTTOU."""
    if not self.interactive or self.terminal_fd is None:
        return
    prev_ttou = signal.signal(signal.SIGTTOU, signal.SIG_IGN)
    ...
```

## Try it yourself

Run a background job and `wait` / `jobs` inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(stdin_data='sleep 0.1 &\njobs\nwait %1\necho done:\$?\n')
    print(r.stdout)"
```
Expected output:
```text
[1]+  Running      sleep 0.1
done:0
```

## Tests added

11 new tests across [test_jobs.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_jobs.py), [test_job_control.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_job_control.py), [test_job_control_pty.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_job_control_pty.py), and [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py) (117 total):
- `TestJobTable` & `TestJobController` (4 tests): `%jobspec` lookup, `waitpid` status updates, non-TTY fallback, and PTY `init_interactive` + `restore_child_signals`.
- `TestBackgroundAndStops` (3 tests): `&` background jobs, `$!`, `SIGTSTP` stop tracking, and `jobs`/`fg`/`bg`/`wait %1`/`kill -TERM %1`.
- `TestJobControlPTY` (3 tests): scripted `pty.openpty()` sessions inside `Sandbox` verifying `Ctrl-C`, `Ctrl-Z` -> `jobs` -> `bg %1` -> `fg %1` -> `Ctrl-C`, `SIGTTOU` immunity, and `termios` restoration.
- `TestExplainMode` (1 test): `--explain` summary for `sleep 1 & echo hi`.

## Concepts and vocabulary

- **Process Group (`pgid`)**, **Controlling Terminal (`tcgetpgrp` / `tcsetpgrp`)**, **`WUNTRACED`**, **`SIGTSTP` / `SIGCONT`**, **`SIGTTIN` / `SIGTTOU`**, **Job Specification (`%jobspec`)**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **No `SIGTTOU` deadlock**: `give_terminal_to()` and `take_terminal_back()` explicitly ignore `SIGTTOU` while calling `os.tcsetpgrp()` and `termios.tcsetattr()`, then restore the previous handler.
- **Child signal hygiene**: Forked children always call `restore_child_signals()` so they never inherit `SIG_IGN` for `SIGINT`/`SIGQUIT`/`SIGTSTP`.
- **Sanitized job output**: `JobTable.format_job()` routes job command text through `sanitize_display()` so control characters cannot spoof job listings.

## Trade-offs and what was left out on purpose

- **Non-interactive job control**: Scripted non-TTY mode still supports `&`, `$!`, `jobs`, `wait %N`, and `kill %N`, while terminal ownership (`tcsetpgrp` and `termios`) activates strictly when `isatty()` is true.

## Commits in this phase

Total commits in Phase 9: **16** (15 on `feat/phase-9-job-control` + 1 `--no-ff` merge into `main`, bringing total repo commits to **148**):
1. `feat(jobs): add Job, ProcessEntry, and JobTable data structures`
2. `test(jobs): test JobTable status tracking and %jobspec lookup`
3. `feat(jobs): add terminal ownership and interactive signal setup`
4. `test(jobs): test interactive signal setup and terminal helper in pty`
5. `feat(executor): add setpgid in parent and child and foreground job wait`
6. `feat(executor): support background & commands and $! tracking`
7. `test(executor): test background & jobs, $!, and SIGTSTP stop handling`
8. `feat(builtins): add jobs, fg, and bg builtins`
9. `test(builtins): test jobs, fg, bg, wait %job, and kill %job`
10. `feat(repl): initialize job control in interactive REPL and notify jobs`
11. `test(pty): test interactive pty session with Ctrl-C, Ctrl-Z, fg, and bg`
12. `test(security): verify SIGTTOU immunity and job-control terminal restoration`
13. `feat(explain): show background & job execution notes in --explain`
14. `test(explain): test --explain output for background & jobs`
15. `docs(phase-9): add phase 9 job control teaching report and glossary`
16. `merge: phase 9 job control into main`

## What comes next

**Phase 10: Interactive Editing (18 commits)** — integrating standard-library `readline`, bracketed paste, history navigation & reverse search with privacy rules (`0600`, leading-space ignore, secret patterns, `history -c`), tab completion for commands/paths/variables, safe prompts, and `sanitize_display()` everywhere.
