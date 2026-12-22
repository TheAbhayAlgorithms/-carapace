# Carapace User Guide

## Invocation

```text
carapace [--version] [--allow-root] [--safe] [--norc] [--explain COMMAND] [script [args...]]
```

- `--safe`: Enables strict safe mode (`noclobber` default, drops empty/relative `PATH` entries, warns on dash-leading glob matches, and prompts `[y/N]` before high-risk destructive commands).
- `--norc`: Skips loading `~/.carapacerc` on interactive startup.
- `--allow-root`: Required when starting Carapace as UID 0.
- `--explain COMMAND`: Prints tokens, AST, dry-run expansions, job-control plan, history policy, and safety checks without executing `COMMAND`.
- `script [args...]`: Runs a script file with `$0` set to `script` and `$1..$N` set to `args`.

## Interactive Editing & History

- **Line editing**: Uses stdlib `readline` with bracketed paste (`\x1b[?2004h`), `Ctrl-R` reverse search, and `Tab` completion for builtins, aliases, `PATH` executables, `$VAR` / `${VAR}`, and filesystem paths.
- **History privacy**: Saved to `~/.carapace_history` with strict `0600` permissions (`0077` umask). Blank lines, lines starting with whitespace, and lines matching secret patterns (`PASSWORD=`, `TOKEN=`, `API_KEY=`, `ghp_`, `sk-`, `AKIA...`) are never recorded. Run `history -c` to wipe both memory and disk.
- **Startup config**: `~/.carapacerc` is loaded only if it is a regular file owned by the current user with no group/world write bits (`!0022`).

## Supported Shell Features

- **Expansions (POSIX order)**: brace expansion (`{a,b}`, `{1..5}`), tilde (`~`, `~/dir`), parameters (`$x`, `${x:-d}`, `${x:=d}`, `${x:?m}`, `${x:+a}`, `${#x}`, `${x#p}`, `${x##p}`, `${x%p}`, `${x%%p}`), `$(...)` command substitution, `$((...))` integer arithmetic, `IFS` field splitting, pathname globbing, and quote removal.
- **Pipelines & Redirections**: `|`, `!`, `&&`, `||`, `;`, `&`, `>`, `>>`, `<`, `<>`, `n>&m`, `n<&m`, `n>&-`, `&>`, and pipe-based `<<EOF` / `<<-EOF` here-documents.
- **Job Control**: Process groups (`setpgid`), terminal handoff (`tcsetpgrp`), `Ctrl-C`, `Ctrl-Z`, `jobs [-l|-p]`, `fg`, `bg`, `wait [%job]`, `kill [%job]`.
- **Scripting**: `if/elif/else/fi`, `while/until/do/done`, `for/in/do/done`, `case/in/esac`, functions with `local`, `return`, `break`, `continue`, `set` options (`-e`, `-u`, `-x`, `-f`, `-C`, `-n`, `-v`, `-o pipefail`), and `trap` (`EXIT`, `ERR`, signals).
