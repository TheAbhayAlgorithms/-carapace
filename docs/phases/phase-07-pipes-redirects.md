# Phase 7: Pipes and redirections

## What was built

We built Carapace's redirection engine ([redirect.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/redirect.py)), multi-stage `|` pipeline execution ([executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py)), and multi-line here-document buffering in the REPL ([repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py)):
- `SavedFds` context manager using `fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)` to save and restore OS file descriptors without leaking backups across `execve`.
- `apply_redirects()` supporting `>`, `>>`, `<`, `<>`, `n>&m`, `n<&m`, `n>&-`, `&>`, `<<`, `<<-`, and `noclobber` (`set -C` / `--safe`).
- Pipe-based here-documents (`_open_heredoc_pipe()`) using `os.pipe()` (and a forked writer for bodies >64 KiB) with zero temporary files.
- Multi-stage `|` pipelines in `Executor.execute_pipeline()` with `set_cloexec()` on every pipe end, strict closing of unused ends in parent and child, `pipefail` support, and builtin/compound stage support.

## Why it is needed

Without redirections and pipes, commands cannot feed output to files or chain together (`echo abc | tr a-z A-Z`). Closing unused pipe ends in both parent and child is critical: if a parent keeps a pipe write end open, downstream readers (`cat`, `head`) hang forever waiting for EOF.

## How it works

```
  stage 0 ──[pipe0 w]──▶ [pipe0 r]──▶ stage 1 ──[pipe1 w]──▶ [pipe1 r]──▶ stage 2
  (parent closes pipe0_w, pipe0_r after forking stage 1; all pipe fds O_CLOEXEC)
```

Key detail from [redirect.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/redirect.py):
```python
def save(self, fd: int) -> None:
    if fd in self._saved:
        return
    try:
        dup_fd = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
        self._saved[fd] = dup_fd
    except OSError:
        self._saved[fd] = None
```

## Try it yourself

Run a pipeline and here-document inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(stdin_data='echo hello | tr a-z A-Z\ncat <<EOF\nline1\nEOF\n')
    print(r.stdout)"
```
Expected output:
```text
HELLO
line1
```

## Tests added

7 new tests across [test_redirect.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_redirect.py) and [test_pipes.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_pipes.py) (91 total):
- `TestRedirectModule` (2 tests): `>`, `>>`, `<`, `noclobber`, `>&`/`&>`, and pipe-based here-documents.
- `TestExecutorRedirections` (1 test): redirections on `( ... )`, `{ ...; }`, and `set -C` noclobber in `Executor`.
- `TestPipelines` (4 tests): 3-stage pipeline + `set -o pipefail`, early-closing `yes | head -n 3` termination, `SavedFds` `O_CLOEXEC` + zero temp files for heredocs, and builtin redirections/pipelines.

## Concepts and vocabulary

- **File Descriptor (`fd`)**, **`dup2`**, **`noclobber` (`set -C`)**, **`pipefail`**, **`SIGPIPE`**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **No temporary file races (C.12)**: Here-documents use `os.pipe()` exclusively — never predictable temp files.
- **Strict descriptor hygiene (C.11)**: `SavedFds` uses `F_DUPFD_CLOEXEC` and pipe ends use `set_cloexec()`, preventing descriptor leaks into child processes.
- **`noclobber` default in `--safe` (C.13)**: `Executor._noclobber_enabled()` enforces `O_EXCL` protection whenever `set -C` or `--safe` is active.

## Trade-offs and what was left out on purpose

- **Here-doc variable expansion**: Unquoted `<<EOF` here-doc bodies are passed literally now; parameter/command/arithmetic expansion inside unquoted here-docs is wired in Phase 8 (Expansion).

## Commits in this phase

Total commits in Phase 7: **16** (15 on `feat/phase-7-pipes-redirects` + 1 `--no-ff` merge into `main`, bringing total repo commits to **110**):
1. `feat(redirect): add SavedFds context manager with F_DUPFD_CLOEXEC`
2. `feat(redirect): implement >, >>, <, <>, and noclobber`
3. `feat(redirect): implement n>&m, n<&m, and &> fd duplication`
4. `feat(redirect): implement here-documents via os.pipe() without temp files`
5. `test(redirect): test file redirections, noclobber, dup, and heredocs`
6. `feat(executor): apply redirections to SimpleCommand and Group`
7. `feat(executor): apply trailing redirections to Subshell`
8. `test(executor): test redirections on commands, groups, and subshells`
9. `feat(executor): implement multi-stage | pipelines with cloexec hygiene`
10. `feat(executor): support pipefail option in pipelines`
11. `test(executor): test multi-stage pipelines, pipefail, and early exit`
12. `feat(repl): buffer multi-line here-documents across lines`
13. `test(security): verify zero fd leaks and zero temp files for heredocs`
14. `test(builtins): test builtin output redirections and pipeline stages`
15. `docs(phase-7): add phase 7 pipes and redirections teaching report and glossary`
16. `merge: phase 7 pipes and redirections into main`

## What comes next

**Phase 8: Expansion (22 commits)** — implementing `src/carapace/expand/` in POSIX order: tilde (`~`), parameter (`$x`, `${x}`, `${x:-d}`, `${x:=d}`, `${x:?m}`, `${x:+a}`, `${#x}`, `${x%p}`, `${x%%p}`, `${x#p}`, `${x##p}`), command substitution (`$(...)` via pipes), arithmetic (`$((...))` with our own parser, never `eval`), field splitting (`IFS`), pathname expansion (globbing keeping each match as a single argument, plus safe-mode warning on leading `-`), brace expansion (documented extension), quote removal, nasty filename tests, and expansion output in `--explain`.
