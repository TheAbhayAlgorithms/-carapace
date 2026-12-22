# Carapace Per-Module Architecture

| Module | Responsibility |
| --- | --- |
| `carapace.__main__` | CLI entry point (`--version`, `--allow-root`, `--safe`, `--norc`, `--explain`, `<script> [args...]`). |
| `carapace.repl` | Interactive/script REPL loop, multi-line heredoc & compound buffering, job notifications, `EXIT` trap. |
| `carapace.tokens` | `TokenType`, `Token`, and `LexerError` definitions. |
| `carapace.lexer` | POSIX tokenizer with longest-match operators, quoting, line continuations, comments, and heredocs. |
| `carapace.ast` | Immutable AST dataclasses (`CommandList`, `Pipeline`, `SimpleCommand`, `IfClause`, `WhileClause`, `UntilClause`, `ForClause`, `CaseClause`, `FunctionDef`, `Redirect`). |
| `carapace.parser` | Recursive-descent parser producing ASTs with line/column `ParseError` diagnostics. |
| `carapace.variables` | `ShellState` variable store, exports, `readonly`, special parameters (`$?`, `$!`, `$#`, `$@`, `$0`–`$9`), and dynamic `local` scopes. |
| `carapace.expand.*` | POSIX-ordered expansion: `brace`, `tilde`, `parameter`, `arithmetic` (custom parser), `command_sub` (`os.pipe()`), `split` (`IFS`), `glob`, and `quotes`. |
| `carapace.redirect` | `SavedFds` (`F_DUPFD_CLOEXEC`), file/fd redirections, `noclobber` (`O_EXCL`), and pipe-based here-documents. |
| `carapace.jobs` | `JobTable` (`%jobspec` lookup, `WUNTRACED` tracking) and `JobController` (`setpgid`, `tcsetpgrp`, `termios`, `SIGTTOU` safety). |
| `carapace.executor` | `fork()`/`execve()` process execution, pipelines, control flow, functions, `set` options, traps, aliases, and `--safe` guards. |
| `carapace.builtins.*` | Separated special & regular builtins (`nav`, `io`, `vars`, `control`, `introspect`, `jobs`, `env_misc`). |
| `carapace.display` | `sanitize_display()` escaping C0, DEL, C1, ANSI, and Unicode bidi characters. |
| `carapace.safe` | Root refusal, `sanitize_environment()` (Shellshock stripping), `resolve_safe_path()`, and `check_destructive_command()`. |
| `carapace.privacy` | `open_owner_only()` (`0600` under `0077` umask), `is_owner_only()`, `format_safe_log()`, and `network_guard()`. |
| `carapace.config` | `check_rc_file_safety()` and `load_rc_file()` for `~/.carapacerc`. |
| `carapace.history` | `HistoryStore` with `0600` persistence, leading-space exclusion, secret filtering, and reverse search. |
| `carapace.prompt` | `render_prompt()` with safe escapes and zero command execution. |
| `carapace.complete` | `CarapaceCompleter` for builtins, aliases, `PATH` executables, variables, and paths. |
| `carapace.editing` | `ReadlineSession` integrating stdlib `readline`, bracketed paste, `Ctrl-R`, and `Tab` completion. |
| `carapace.explain` | `--explain` dry-run inspector for tokens, AST, expansions, job plan, history policy, and safety checks. |
