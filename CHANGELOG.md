# Changelog

All notable changes to **Carapace** are documented in this file.

## [0.1.0] - 2026-12-22

### Added
- **Phases 1–2 (Foundation & Safety Core)**: Package layout, CLI `--version`, REPL, `Sandbox` test harness, AST `source_scan` & `static_safety` tests, `sanitize_display()`, `privacy.py` (`0600` files, `network_guard`), `safe.py` (root refusal, Shellshock env stripping, safe `PATH`), `config.py` rc safety checker, `SECURITY.md`, and `PRIVACY.md`.
- **Phases 3–4 (Lexer & Parser)**: Full POSIX tokenizer, heredoc markers, `Parser` recursive-descent AST with line/column errors, `--explain` token/AST views, and parser fuzzing.
- **Phases 5–7 (Executor, Builtins, Pipes & Redirections)**: `fork()`/`execve()` executor, `O_CLOEXEC` hygiene, special vs regular builtins (`cd`, `pwd`, `echo`, `printf`, `exit`, `export`, `unset`, `readonly`, `set`, `shift`, `read`, `test`/`[`, `type`, `command`, `hash`, `alias`, `unalias`, `history`, `source`/`.`, `eval`, `exec`, `trap`, `wait`, `kill`, `umask`, `getopts`, `true`, `false`, `help`, `explain`), multi-stage `|` pipelines with `pipefail`, `SavedFds`, `noclobber`, and pipe-based heredocs.
- **Phases 8–10 (Expansion, Job Control, Interactive Editing)**: POSIX-ordered expansion (brace, tilde, parameter, custom `$((...))` arithmetic parser, `$(...)` via pipes, `IFS` split, globbing with dash warnings, quote removal, unquoted heredocs), full TTY job control (`setpgid`, `tcsetpgrp`, `termios`, `Ctrl-C`, `Ctrl-Z`, `jobs`, `fg`, `bg`), `HistoryStore` (`0600` + secret filtering), safe `render_prompt()`, `CarapaceCompleter`, and `ReadlineSession` with bracketed paste.
- **Phases 11–14 (Scripting, Config/Safe Mode, Hardening, Docs & Release)**: `if`/`elif`/`else`/`fi`, `while`/`until`/`for`/`case`, functions with `local`/`return`/`break`/`continue`, `set -e/-u/-x/-f/-C/-n/-v`, `EXIT`/`ERR`/signal traps, script file CLI, `~/.carapacerc` loader, `--safe` destructive confirmation, differential tests vs `dash` & `bash --posix`, >85% stdlib `trace` coverage gate, user guide, module docs, and release workflow.
