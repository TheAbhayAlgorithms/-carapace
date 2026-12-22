# Carapace Security Model

Carapace treats security as a core invariant enforced by architecture and automated tests.

## Guarantees

1. **No command injection primitives**: `src/carapace/` never calls `os.system`, `os.popen`, `eval`, `exec`, `compile`, or `subprocess` with `shell=True`. Programs are started only with argument lists. Enforced by `tests/test_source_scan.py`.
2. **Sandboxed testing**: All tests that execute commands run inside `tests/sandbox.py` with a fresh temporary directory, fake `HOME`, minimal `PATH` (`/usr/bin:/bin`), `0077` umask, timeouts, and child process limits. Enforced by `tests/test_static_safety.py`.
3. **No code from environment variables**: `sanitize_environment()` strips `BASH_FUNC_*`, `BASH_ENV`, `ENV`, and NUL-containing entries. Environment values are always plain data.
4. **Safe PATH policy**: Unset `PATH` defaults to `/usr/bin:/bin`. In safe mode, empty and relative `PATH` entries are ignored with sanitized warnings. The current directory is never searched implicitly.
5. **Display sanitization**: All filenames, prompts, errors, and listings pass through `sanitize_display()`, escaping C0/C1/DEL control characters, ANSI sequences, and Unicode bidirectional format characters.
6. **Root refusal**: Carapace refuses to start as UID `0` unless `--allow-root` is explicitly passed.
7. **Startup file safety**: `check_rc_file_safety()` ensures an rc file is a regular file owned by the current user and not writable by group or others (`0o022`).
