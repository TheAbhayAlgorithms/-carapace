# Phase 1: Foundation

## What was built

We created the Carapace repository structure, Python package metadata (`pyproject.toml`), code-quality configuration (`ruff`, `mypy --strict`, `pytest`, `.pre-commit-config.yaml`, and GitHub Actions CI), an MIT `LICENSE`, a `README.md`, a CLI entry point (`python -m carapace --version`), and a minimal input loop (`run_repl`) that reads lines and exits cleanly on `Ctrl-D` (EOF).

## Why it is needed

Before a shell can parse or run commands, it needs a clean package layout, repeatable quality checks, and a safe way to start up, report its version, and read input from a user or script until the input stream ends. Without a clean EOF exit, a shell would either hang forever or crash with an unhandled error when `Ctrl-D` is pressed or piped input finishes.

## How it works

The CLI entry point in `src/carapace/__main__.py` parses flags (currently `--version`) with `argparse` and then hands control to `run_repl()` in `src/carapace/repl.py`.

```
  python -m carapace
         │
         ├── [--version] ──▶ print "carapace 0.1.0" ──▶ exit(0)
         │
         └── (no flags)  ──▶ run_repl(stdin, stdout)
                                  │
                                  ▼
                         [isatty? write prompt]
                                  │
                                  ▼
                         line = stdin.readline()
                            ├── "" (EOF / Ctrl-D) ──▶ exit(0)
                            └── text              ──▶ loop
```

Key files and functions:
- `src/carapace/__init__.py`: defines `__version__ = "0.1.0"`.
- `src/carapace/__main__.py`: `build_parser()` and `main(argv)` handle `--version` and start the loop.
- `src/carapace/repl.py`: `run_repl(stdin, stdout, prompt)` reads lines until `readline()` returns `""` (EOF) and handles `KeyboardInterrupt` (`Ctrl-C`) without crashing.

```python
if line == "":
    if interactive:
        out_stream.write("\n")
        out_stream.flush()
    return 0
```

## Try it yourself

Run these commands inside the project folder:

```sh
PYTHONPATH=src python3 -m carapace --version
```
Expected output:
```text
carapace 0.1.0
```

Run the loop with immediate EOF (simulating `Ctrl-D` on an empty stream):
```sh
PYTHONPATH=src python3 -m carapace < /dev/null
```
Expected output: exits silently with status `0`.

Run the unit tests:
```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
Expected output: `Ran 4 tests ... OK`.

## Tests added

`tests/test_foundation.py` adds 4 unit tests:
1. `test_version_flag_prints_version_and_exits_zero`: proves `--version` prints `carapace 0.1.0` and exits with code `0`.
2. `test_repl_exits_zero_on_immediate_eof`: proves `run_repl()` returns `0` immediately on an empty stream without printing a prompt.
3. `test_repl_reads_lines_until_eof`: proves `run_repl()` consumes multiple input lines and exits with `0` at EOF.
4. `test_repl_interactive_tty_writes_prompt_and_newline`: proves interactive TTY mode prints `carapace$ ` before each read and a trailing newline on `Ctrl-D`.

## Concepts and vocabulary

- **REPL (Read-Eval-Print Loop)**: The cycle of prompting, reading input, processing it, and repeating.
- **EOF (End of File)**: Input stream termination (`Ctrl-D` in a terminal).
- **TTY**: A terminal device; `isatty()` distinguishes interactive users from pipes/files.
- **Entry Point**: The `main()` function invoked when running the package.
- **Standard Library**: Python's built-in modules, used exclusively for Carapace's core.
- **Conventional Commits**: Structured commit messages (`type(scope): summary`).

All terms have been added to `docs/GLOSSARY.md`.

## Security notes

- **Zero third-party runtime dependencies**: `pyproject.toml` declares `dependencies = []`, keeping the core strictly on Python's standard library.
- **No command execution yet**: Phase 1 reads lines without calling `os.system`, `eval`, `exec`, or `subprocess`, so no command injection surface exists yet.
- **No unapproved package installs**: Development tools (`ruff`, `mypy`, `pytest`, `hypothesis`, `pip-audit`) are configured in `pyproject.toml` and CI, but none were installed without explicit user approval.

## Trade-offs and what was left out on purpose

- **No command execution, lexing, or parsing**: Deferred to Phases 3–5 so the security and sandbox harness can be built first in Phase 2.
- **Stream-based `run_repl` instead of `readline`**: Using `TextIO` streams (`stdin`/`stdout`) makes the loop deterministic and testable without a real terminal; `readline` editing is deferred to Phase 10.
- **Python 3.9.6 compatibility**: `pyproject.toml` targets `requires-python = ">=3.11"` per the brief, while `from __future__ import annotations` allows the current local `python3` (`3.9.6`) to run the code and `unittest` suite until Python 3.11+ and dev tools are approved/available.

## Commits in this phase

Total commits in Phase 1: **8** (1 initial commit on `main`, 6 commits on `feat/phase-1-foundation`, and 1 `--no-ff` merge commit into `main`):
1. `chore(repo): initialize repository with gitignore, license, and README`
2. `build(pyproject): configure package metadata, ruff, mypy, and pytest`
3. `ci(quality): add pre-commit hooks and GitHub Actions CI workflow`
4. `feat(cli): add package entry point and --version flag`
5. `feat(repl): add minimal read loop that exits on Ctrl-D`
6. `test(foundation): add unit tests for version flag and EOF loop`
7. `docs(phase-1): add phase 1 teaching report and glossary`
8. `merge: phase 1 foundation into main`

## What comes next

**Phase 2: Safety and privacy core (14 commits)** — building `tests/sandbox.py` (temporary directory, fake `HOME`, minimal `PATH`, umask, timeout, process-count resource limits), static destructive-command and source-scan tests, `sanitize_display()`, the test-time network guard, root refusal, permission helpers, environment sanitizing, `PATH` policy, rc file safety checker, `SECURITY.md`, and `PRIVACY.md`.
