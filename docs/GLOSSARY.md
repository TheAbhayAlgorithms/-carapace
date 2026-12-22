# Carapace Glossary

New terms introduced in each phase are appended here in plain language.

## Phase 1: Foundation

- **REPL (Read-Eval-Print Loop)**: The interactive cycle of a shell: print a prompt, read a line of text, process it, and repeat until told to exit.
- **EOF (End of File)**: A signal from the input stream meaning no more data will arrive. In a terminal, pressing `Ctrl-D` sends EOF.
- **TTY (Teletypewriter)**: A terminal device connected to a human user (as opposed to a file or pipe). Checking `isatty()` tells the shell whether to show an interactive prompt.
- **Entry Point**: The starting function (`carapace.__main__:main`) that Python runs when you invoke `python -m carapace` or the `carapace` command.
- **Standard Library**: The modules built into Python itself (such as `argparse`, `sys`, `io`, `unittest`). Using only the standard library for the shell's core avoids trusting third-party runtime code.
- **Conventional Commits**: A structured commit message format (`type(scope): summary`) that makes project history easy to read and audit.

## Phase 2: Safety and Privacy Core

- **Sandbox Harness**: An isolated temporary directory with fake `HOME`, minimal `PATH`, restrictive `umask`, timeouts, and resource limits where all command-running tests execute.
- **AST Source Scan**: Walking Python's Abstract Syntax Tree (AST) to statically forbid dangerous calls (`os.system`, `eval`, `exec`, `shell=True`) across the codebase.
- **Terminal Escape Injection**: A vulnerability where a malicious filename containing ANSI escape codes (like `\x1b[...`) rewrites or spoofs terminal output.
- **Shellshock**: A historical shell vulnerability caused by importing executable function definitions from environment variables (`BASH_FUNC_*`).
- **PATH Hijacking**: Placing `.` (empty entry) or a relative directory in `PATH` so an attacker's local binary runs instead of a system command.
- **Umask**: A bitmask (such as `0077`) that strips default permissions when creating new files so group and other users cannot read or write them.

## Phase 3: Lexer

- **Lexer (Tokenizer)**: The first stage of the shell pipeline that scans raw text character by character and groups it into typed tokens.
- **Token**: A labeled piece of input (such as `WORD`, `OPERATOR`, `IO_NUMBER`, `NEWLINE`, `HEREDOC_BODY`, or `EOF`) with line and column coordinates.
- **Longest-Match Rule**: Matching multi-character operators like `>>` or `<<-` before shorter prefixes like `>` or `<<`.
- **Line Continuation**: A backslash immediately before a newline (`\\\n`), which joins two physical lines into one logical line.
- **Here-Document**: An inline multi-line input block (`<<EOF` or `<<-EOF`) whose body follows the next newline until a matching delimiter line.
- **Explain Mode (`--explain`)**: A dry-run inspection flag that prints how Carapace tokenizes (and later parses/expands) a command without executing it.

## Phase 4: Parser and AST

- **AST (Abstract Syntax Tree)**: A tree of structured objects (`CommandList`, `Pipeline`, `SimpleCommand`, `IfClause`, etc.) representing the grammatical structure of a command.
- **Recursive-Descent Parser**: A top-down parser where each grammar rule (`list`, `and_or`, `pipeline`, `command`) is a small function calling the next level down.
- **Pipeline**: Commands connected by `|` so the standard output of one flows into the standard input of the next, optionally negated by `!`.
- **And-Or List**: Pipelines connected by `&&` (run next only if previous succeeded) or `||` (run next only if previous failed).
- **Subshell `( ... )`**: A command list that executes in a forked child shell environment without affecting the parent shell's variables or working directory.
- **Brace Group `{ ...; }`**: A command list grouped together that executes in the current shell environment.
- **Fuzz Testing**: Feeding hundreds of random or malformed inputs into a parser to prove it never crashes with an unhandled exception.

## Phase 5: Executor

- **Command Hash**: An in-memory lookup table caching where each command name was found in `PATH`, cleared automatically whenever `PATH` changes.
- **fork / execve**: The Unix process model: `fork()` creates a child process, and `execve()` replaces it with the target program using an explicit argument list and environment.
- **Close-on-Exec (`O_CLOEXEC`)**: A file descriptor flag (`set_inheritable(fd, False)`) ensuring internal shell descriptors automatically close when `execve()` runs.
- **Zombie Process & Reaping**: A finished child process waiting for its parent to read its exit status via `waitpid()`. Reaping with `WNOHANG` prevents zombie buildup.
- **Exit Status (`$?`)**: A 0–255 number returned by a command (`0` = success, `126` = permission denied / directory, `127` = command not found, `128 + N` = killed by signal `N`).

## Phase 6: Builtins

- **Builtin Command**: A command implemented directly inside the shell process (`cd`, `export`, `exit`, etc.) because it must modify the shell's own directory, variables, or process state.
- **Special Builtin**: A POSIX-designated builtin (`exit`, `export`, `unset`, `readonly`, `set`, `shift`, `.`, `eval`, `exec`, `trap`) that takes precedence over functions and has stricter error semantics.
- **Regular Builtin**: A builtin (`cd`, `pwd`, `echo`, `printf`, `read`, `test`, `[`, `type`, `command`, `hash`, `alias`, `unalias`, `history`, `source`, `wait`, `kill`, `umask`, `getopts`, `true`, `false`, `help`, `explain`) that can be shadowed by shell functions.
- **CDPATH**: A colon-separated search path used by `cd` when given a relative directory name not starting with `.`.
- **getopts**: A POSIX builtin for parsing short command-line flags (`-a`, `-b val`) in shell scripts using `OPTIND` and `OPTARG`.

## Phase 7: Pipes and Redirections

- **File Descriptor (`fd`)**: A small non-negative integer (`0` = stdin, `1` = stdout, `2` = stderr) representing an open file or pipe in a process.
- **`dup2`**: A system call that makes one file descriptor point to the same open file or pipe as another (for example, `2>&1` points fd `2` at fd `1`).
- **`noclobber` (`set -C`)**: A safety option that prevents `>` from accidentally overwriting an existing regular file (`O_EXCL`).
- **`pipefail`**: A shell option where a pipeline fails with the exit status of the rightmost non-zero command instead of only the last command.
- **`SIGPIPE`**: A signal sent to a writer when the downstream reader closes its end of a pipe early (such as `yes | head -n 3`).

## Phase 8: Expansion

- **POSIX Expansion Order**: The fixed sequence of transformations applied to shell words: tilde expansion, parameter/command/arithmetic expansion, field splitting (`IFS`), pathname expansion (globbing), and quote removal.
- **IFS (Internal Field Separator)**: The shell variable (defaulting to space, tab, newline) controlling how unquoted expansion results are split into separate arguments.
- **Pathname Expansion (Globbing)**: Expanding unquoted wildcard patterns (`*`, `?`, `[...]`) into matching filenames, keeping each match as one argument.
- **Command Substitution (`$(...)`)**: Running a command in a subshell connected by `os.pipe()` and substituting its standard output (minus trailing newlines).
- **Arithmetic Expansion (`$((...))`)**: Evaluating integer expressions using a dedicated recursive-descent parser without `eval` or `exec`.
- **Quote Removal**: The final expansion step that strips syntactic `'...'`, `"..."`, and `\` quote delimiters after splitting and globbing.

## Phase 9: Job Control

- **Process Group (`pgid`)**: A numbered group of related processes (such as every stage of a pipeline) that can receive terminal signals together via `os.killpg()`.
- **Controlling Terminal (`tcgetpgrp` / `tcsetpgrp`)**: The terminal device attached to a session; only the foreground process group may read keyboard input and receive `Ctrl-C`/`Ctrl-Z`.
- **`WUNTRACED`**: A `waitpid()` flag telling the parent shell to return not only when a child exits, but also when it is stopped by a signal (`SIGTSTP`).
- **`SIGTSTP` / `SIGCONT`**: Signals used to suspend (`Ctrl-Z`) and resume (`fg` / `bg`) a job's process group.
- **`SIGTTIN` / `SIGTTOU`**: Signals sent by the kernel when a background process group tries to read from or change settings on the controlling terminal.
- **Job Specification (`%jobspec`)**: A shorthand reference to a job in `jobs`, `fg`, `bg`, `wait`, or `kill` (such as `%1`, `%+` for current, `%-` for previous, or `%sleep` by prefix).

## Phase 10: Interactive Editing

- **Bracketed Paste (`\x1b[?2004h`)**: A terminal mode that wraps pasted text in `\x1b[200~` ... `\x1b[201~` so multi-line pastes are treated as pasted input rather than immediately executing line by line.
- **History Privacy Rules**: Saving history in a `0600` owner-only file while excluding blank lines, lines starting with whitespace, and commands matching secret patterns (`TOKEN=`, `API_KEY=`, etc.).
- **Reverse Search (`Ctrl-R`)**: Incrementally searching backward through saved command history in `readline`.
- **Safe Prompt**: Rendering `PS1`/`PS2` escapes (`\u`, `\h`, `\w`, `\$`) through `sanitize_display()` without evaluating command substitutions (`$(...)`) by default.
- **Tab Completion**: Automatically completing builtins, `PATH` executables, filesystem paths, and `$VAR` names when pressing `Tab`.

## Phase 11: Scripting

- **Compound Command**: A multi-word structured shell statement (`if`/`fi`, `while`/`done`, `until`/`done`, `for`/`done`, `case`/`esac`, `{ ...; }`, `( ... )`) that can carry trailing redirections.
- **Dynamic Local Scoping (`local`)**: Saving and restoring a variable's previous value and export status when entering and exiting a shell function.
- **`errexit` (`set -e`)**: Exiting the shell immediately when an eligible command returns a non-zero exit status (suppressed in `if`/`while`/`until` conditions, `&&`/`||` left-hand sides, and `!` pipelines).
- **`nounset` (`set -u`)**: Treating references to unset variables (without `:-` / `-` / `+` / `?` modifiers) as an expansion error.
- **`xtrace` (`set -x`)**: Printing each expanded command prefixed with `+ ` to `stderr` before execution.
- **Trap (`EXIT` / `ERR`)**: A command string registered with `trap` to run automatically when the shell exits (`EXIT`), a command fails (`ERR`), or a signal arrives.

## Phase 12: Config and Safe Mode

- **Startup RC File (`~/.carapacerc`)**: An optional initialization script run when an interactive shell starts, defining user aliases, options, and functions.
- **Permission Gate (`!0022`)**: Refusing to execute a startup rc file unless it is a regular file owned by the current user with no group or world write bits set.
- **Destructive-Pattern Guard**: A `--safe` mode check that prompts `[y/N]` before executing high-risk commands (`rm --recursive` on broad/root targets, `mkfs*`, `dd of=/dev/...`, `chmod -R ... /`).
- **Alias Expansion**: Replacing a command's first word (`words[0]`) with its defined alias tokens before builtin/function/PATH lookup.

## Phase 13: Hardening and Conformance

- **Differential Testing**: Running the exact same script through Carapace and reference POSIX shells (`dash`, `bash --posix`) in isolated sandboxes and asserting identical output and exit status.
- **Property-Based Testing**: Checking general invariants (such as `sanitize_display()` never emitting raw control characters) across hundreds of randomly generated inputs.
- **Crash-Path Testing**: Verifying that OS, filesystem, and syntax errors (`ENOENT`, `EACCES`, `EISDIR`, bad FDs, division by zero) produce clean POSIX exit codes without Python tracebacks.
- **Code Coverage Gate**: Measuring executed source lines across the test suite with stdlib `trace` and requiring at least 85% line coverage.

## Phase 14: Docs and Release

- **PEP 517 Packaging (`pyproject.toml`)**: Standard Python build-system and metadata manifest declaring entry points (`carapace = carapace.__main__:main`), license, and zero runtime dependencies.
- **Release Workflow (`.github/workflows/release.yml`)**: Automated CI pipeline triggered on `v*` tags that runs all tests and the >85% coverage gate before building and publishing release artifacts.
- **Changelog (`CHANGELOG.md`)**: Chronological summary of user-facing features and security milestones for each release version (`0.1.0`).
