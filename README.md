# Carapace

A safe, POSIX-style command shell written in pure Python (standard library only for the core) with security-by-construction, full job control, interactive editing, and comprehensive sandboxed verification.

## Highlights

- **Zero third-party runtime dependencies**: Lexer, recursive-descent parser, AST executor, POSIX expansions, pipes/redirections, job control, and readline editing are built strictly on Python's standard library.
- **Security & privacy by construction**:
  - No `os.system`, `os.popen`, `eval`, `exec`, or `shell=True` anywhere in `src/carapace/` (enforced by AST source-scan tests).
  - `sanitize_display()` escapes C0/C1/DEL/ANSI/bidi sequences in prompts, filenames, completions, and error messages.
  - `0600` owner-only history (`~/.carapace_history`) with leading-space exclusion and secret-pattern filtering.
  - `--safe` mode with `noclobber` (`O_EXCL`), `PATH` filtering, dash-leading wildcard warnings, and `[y/N]` destructive-command confirmation.
  - `--explain` dry-run mode showing tokens, AST, expansions, job plan, history policy, and safety checks without executing anything.

## Quick Demo

```sh
# Inspect a command safely without running it
PYTHONPATH=src python3 -m carapace --explain 'X=3; echo $((X + 4)) *.py | wc -l'

# Run a script with --safe mode guards enabled
PYTHONPATH=src python3 -m carapace --safe path/to/script.sh arg1 arg2

# Interactive session (supports Ctrl-C, Ctrl-Z, jobs, fg, bg, Tab completion, Ctrl-R)
PYTHONPATH=src python3 -m carapace
```

## Documentation

- [User Guide](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/USER_GUIDE.md)
- [Per-Module Architecture](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/MODULES.md)
- [Security Policy](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/SECURITY.md)
- [Privacy Policy](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/PRIVACY.md)
- [Known Differences vs dash & bash](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/KNOWN_DIFFERENCES.md)
- [Glossary](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md)
- [Changelog](file:///Users/abhayrajsingh/Antigravity/-carapace/CHANGELOG.md)

## Testing & Coverage

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 scripts/check_coverage.py
```
