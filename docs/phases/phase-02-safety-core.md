# Phase 2: Safety and privacy core

## What was built

We built Carapace's foundational security and privacy layer before writing any parser or command executor:
- **Sandbox test harness** ([sandbox.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/sandbox.py)) with temporary directories, fake `HOME`, minimal `PATH`, `0077` umask, timeouts, and child `RLIMIT_NPROC`/`RLIMIT_CPU` limits.
- **Static safety & source-scan tests** ([test_static_safety.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_static_safety.py), [test_source_scan.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_source_scan.py)).
- **Display sanitizer** ([display.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/display.py)) with `sanitize_display()`.
- **Privacy helpers & network guard** ([privacy.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/privacy.py)) with `open_owner_only()`, `is_owner_only()`, `format_safe_log()`, and `network_guard()`.
- **Core safety policies** ([safe.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/safe.py), [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py)) for root refusal (`--allow-root`), environment sanitization, and `PATH` policy.
- **Startup rc file checker** ([config.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/config.py)) with `check_rc_file_safety()`.
- **Security & privacy documentation** ([SECURITY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/SECURITY.md), [PRIVACY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/PRIVACY.md)).

## Why it is needed

A shell executes programs and prints arbitrary filenames. Without building the sandbox, AST source scanner, display sanitizer, and environment/PATH/rc guards *first*, later phases could accidentally introduce command injection, test against real user folders, leak secrets via file permissions, or allow terminal escape injection.

## How it works

```
  User / Test Input
         │
         ├──▶ [sanitize_environment()] ──▶ drops BASH_FUNC_*, ENV, BASH_ENV, NUL
         ├──▶ [resolve_safe_path()]    ──▶ drops empty/relative PATH entries + warns
         ├──▶ [check_rc_file_safety()] ──▶ verifies uid + no group/other write bits
         ├──▶ [sanitize_display()]     ──▶ escapes C0/C1/DEL/ANSI/bidi characters
         └──▶ [Sandbox]                ──▶ temp HOME, minimal PATH, 0077 umask, rlimits
```

Example from `src/carapace/safe.py`:
```python
if effective_uid == 0 and not allow_root:
    raise RootRefusalError(
        "carapace: refusing to start as root without --allow-root"
    )
```

## Try it yourself

Run the full Phase 2 test suite (all tests run inside `Sandbox` where applicable):
```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
Expected output: `Ran 25 tests` — `OK`.

Verify `--help` now shows `--allow-root`:
```sh
PYTHONPATH=src python3 -m carapace --help
```

## Tests added

21 new tests across 5 test files (25 total):
- [test_sandbox.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_sandbox.py) (4 tests): isolated `HOME`/`PATH`, cleanup, path-escape rejection, `run_carapace`, and timeout enforcement.
- [test_static_safety.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_static_safety.py) (2 tests): bans direct `subprocess`/`os.system`/`shutil.rmtree` calls and unapproved absolute paths in `tests/`.
- [test_source_scan.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_source_scan.py) (2 tests): AST-scans `src/carapace/` for `os.system`, `os.popen`, `eval`, `exec`, `compile`, and `shell=True`, plus self-test.
- [test_display.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_display.py) (5 tests): ANSI/newline escapes, safe UTF-8 preservation, optional flags, bidi overrides, and exhaustive C0/DEL/C1 property check.
- [test_privacy.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_privacy.py) (4 tests): `0600` file creation, group/world-readable rejection, safe log format, and `network_guard()` blocking sockets while REPL runs.
- [test_safe_config.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_safe_config.py) (4 tests): root refusal (`euid=0`), Shellshock env stripping, safe `PATH` filtering, and rc file ownership/permission checks.

## Concepts and vocabulary

- **Sandbox Harness**: Isolated temp environment with fake `HOME`, minimal `PATH`, and resource limits.
- **AST Source Scan**: Static analysis over Python's syntax tree to forbid unsafe execution primitives.
- **Terminal Escape Injection**: Spoofing terminal output via control characters in filenames.
- **Shellshock**: Code execution via crafted environment variables (`BASH_FUNC_*`).
- **PATH Hijacking**: Running unintended binaries via `.` or relative `PATH` entries.
- **Umask**: Permission mask restricting newly created files (`0077`).

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

Addresses Risks 1–3, 4, 6, 8–11, 15, and 16 from the master prompt:
- Sandbox harness + static destructive-command check (C.1)
- AST source-scan banning `os.system`, `shell=True`, `eval`, `exec`, `compile` (C.2)
- Plain-data environment sanitization (C.3)
- Safe `PATH` policy (C.4)
- `sanitize_display()` (C.5)
- `0600` owner-only helpers & `0077` umask (C.8)
- `rc` file ownership & write-bit check (C.9)
- Zero-network `network_guard()` (C.10)
- Root refusal unless `--allow-root` (C.15)
- Code-and-count-only logging helper (C.16)

## Trade-offs and what was left out on purpose

- **No command execution or readline yet**: `sanitize_display()` and `check_rc_file_safety()` are tested standalone now and will be wired directly into the executor, completion, and config loader in Phases 5, 10, and 12.
- **AST scanner scope**: Scanning AST nodes avoids false positives on comments/docstrings while catching actual calls and `shell=True` keywords.

## Commits in this phase

Total commits in Phase 2: **14** (13 on `feat/phase-2-safety-core` + 1 `--no-ff` merge into `main`, bringing total repo commits to **22**):
1. `feat(sandbox): add sandbox test harness with fake HOME, minimal PATH, and limits`
2. `test(sandbox): add unit tests for sandbox isolation, path guards, and timeouts`
3. `test(security): add static destructive-command and absolute-path test check`
4. `test(security): add source-scan test banning os.system, shell=True, eval, exec, compile`
5. `feat(display): add sanitize_display() to escape control and ANSI sequences`
6. `test(display): add unit and property tests for sanitize_display()`
7. `feat(privacy): add owner-only permission helpers and zero-network guard`
8. `test(privacy): test owner-only permissions and zero-network guard`
9. `feat(safe): add root refusal, --allow-root flag, and environment sanitizer`
10. `feat(safe): add PATH policy ignoring empty and relative entries`
11. `feat(config): add rc file ownership and permission safety checker`
12. `test(safe): add unit tests for root refusal, env, PATH, and rc checks`
13. `docs(security): add SECURITY.md, PRIVACY.md, phase 2 report, and glossary`
14. `merge: phase 2 safety and privacy core into main`

## What comes next

**Phase 3: Lexer (14 commits)** — building the tokenizer (`src/carapace/tokens.py`, `src/carapace/lexer.py`): longest-match operators, newline as a token, single/double quotes, backslash escapes, escaped-newline continuation, comments, here-document markers, clear errors for unterminated quotes, nested `$(...)` inside double quotes, and token output for `--explain`.
