# Carapace

A safe, POSIX-style command shell written in Python using only the standard library for its core.

## Design Goals

- **Standard-library core**: No third-party runtime dependencies for lexing, parsing, expansion, redirection, or job control.
- **Security by construction**: Strict input handling, no `os.system` or `shell=True`, sanitized terminal output, and sandboxed testing.
- **Educational clarity**: Built incrementally across 14 phases with teaching reports and a glossary.

## Current Status

Phase 1 (Foundation): minimal package structure, CLI entry point (`--version`), and an interactive read loop that exits cleanly on `Ctrl-D` (EOF).
