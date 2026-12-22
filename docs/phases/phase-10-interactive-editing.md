# Phase 10: Interactive Editing

## What was built

We built Carapace's interactive line-editing, privacy-preserving history, safe prompt, and tab-completion subsystem:
- [history.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/history.py): `HistoryStore` with strict `0600` file creation (`open_owner_only()` under `0077` umask), owner-only load verification (`is_owner_only()`), leading-space exclusion, regex secret filtering (`PASSWORD=`, `TOKEN=`, `API_KEY=`, `ghp_`, `sk-`, `AKIA...`, `Authorization: Bearer ...`, private keys), reverse search, and `clear()` file truncation.
- [prompt.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/prompt.py): `render_prompt()` supporting `\u`, `\h`, `\w`, `\W`, `\$`, `\?`, `\n`, `\\` with `HOME`-to-`~` shortening, zero command execution (`$(...)` / backticks stay literal), and `sanitize_display()` on every expanded value.
- [complete.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/complete.py): `CarapaceCompleter` for builtins, aliases, `resolve_safe_path()` executables, `$VAR` / `${VAR}` variables, and filesystem paths (routing every displayed entry through `sanitize_display()`).
- [editing.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/editing.py): `ReadlineSession` integrating stdlib `readline` with explicit `set enable-bracketed-paste on`, `\x1b[?2004h`/`\x1b[?2004l` terminal bracketing, `Ctrl-R` reverse search, tab completion, `JOB_CONTROL_SIGNALS` preservation around `input()`, and `TERM=dumb` / non-TTY stream fallback.
- [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py), [builtins/env_misc.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/builtins/env_misc.py), and [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py): wired `HistoryStore`, `render_prompt()`, `ReadlineSession`, `history -c` file/readline clearing, and `--explain` history privacy reporting.

## Why it is needed

Interactive shells handle sensitive commands and untrusted filenames daily. Without `0600` permissions and secret/leading-space filtering, credentials typed at the prompt leak onto disk; without bracketed paste, multi-line pastes can execute partial lines prematurely; and without `sanitize_display()`, an ANSI escape inside a directory or filename can spoof the prompt.

## How it works

```
  PTY stdin ──▶ ReadlineSession (bracketed paste on, Ctrl-R, Tab ─▶ CarapaceCompleter)
                    │
                    ├── PS1/PS2 ─▶ render_prompt() ─▶ sanitize_display() (no $(...) eval)
                    └── line    ─▶ HistoryStore.record() ─▶ ignore space/secret ─▶ 0600 file
```

Key detail from [history.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/history.py):
```python
def should_ignore(self, line: str) -> bool:
    """Return True if line is blank, starts with a space, or matches a secret pattern."""
    stripped = line.rstrip("\r\n")
    if not stripped or not stripped.strip():
        return True
    if stripped[0] in (" ", "\t"):
        return True
    return any(pat.search(stripped) for pat in self.ignore_patterns)
```

## Try it yourself

Verify history privacy and safe prompt rendering inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
from carapace.history import HistoryStore
with Sandbox() as sb:
    hs = HistoryStore(sb.home / '.carapace_history')
    print(hs.record('echo ok'), hs.record(' secret'), hs.record('export TOKEN=abc'))"
```
Expected output:
```text
True False False
```

## Tests added

14 new tests across [test_history.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_history.py), [test_prompt.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_prompt.py), [test_complete.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_complete.py), [test_editing.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_editing.py), [test_editing_pty.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_editing_pty.py), and [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py) (131 total):
- `TestHistoryStore` (4 tests): `0600` file mode, leading-space & secret filtering, refusal to load `0644` history, and `history -c` file truncation.
- `TestPromptRenderer` (2 tests): prompt escapes, `~` shortening under `network_guard()`, ANSI sanitization, and zero `$(...)` execution.
- `TestCompleter` (2 tests): builtin/alias/PATH/variable/path completion, ANSI filename sanitization, and `safe_mode` relative `PATH` rejection.
- `TestEditing` (2 tests): `enable-bracketed-paste`, `Ctrl-R`, `tab: complete` bindings, marker stripping, and stream fallback.
- `TestEditingPTY` (3 tests): interactive `TERM=xterm-256color` PTY tests for bracketed paste sequences, tab completion, `PS1` non-execution, `0600` secret filtering, and `history -c`.
- `TestExplainMode` (1 test): `--explain` history privacy status (`recorded` vs `ignored`).

## Concepts and vocabulary

- **Bracketed Paste (`\x1b[?2004h`)**, **History Privacy Rules**, **Reverse Search (`Ctrl-R`)**, **Safe Prompt**, **Tab Completion**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Strict `0600` history & owner-only load**: `HistoryStore` uses `open_owner_only()` (`0077` umask) and refuses to load any history file readable by group or others.
- **Zero prompt code execution**: `render_prompt()` never evaluates `$(...)` or backticks in `PS1`/`PS2`, preventing untrusted `PS1` injection.
- **Display sanitization everywhere**: Prompt values and completion candidates pass through `sanitize_display()`.

## Trade-offs and what was left out on purpose

- **`TERM=dumb` bypasses `readline`**: When `TERM=dumb`, `ReadlineSession` falls back to plain stream `readline()` to avoid macOS `libedit` buffering/raw-mode quirks on dumb terminals.

## Commits in this phase

Total commits in Phase 10: **18** (17 on `feat/phase-10-interactive-editing` + 1 `--no-ff` merge into `main`, bringing total repo commits to **166**):
1. `feat(history): add privacy-preserving HistoryStore with secret filtering`
2. `test(history): test 0600 permissions, leading-space ignore, secret filters, and clear`
3. `feat(builtins): wire history -c and HistoryStore persistence`
4. `test(builtins): test history -c clears memory and 0600 history file`
5. `feat(prompt): add safe prompt renderer without command execution`
6. `test(prompt): test safe prompt rendering, cwd ~ shortening, and sanitize_display`
7. `feat(complete): add tab completer for builtins, PATH commands, paths, and variables`
8. `test(complete): test command, path, and variable tab completion`
9. `test(security): verify completion sanitizes nasty filenames and respects safe PATH`
10. `feat(editing): add readline integration with bracketed paste and reverse search`
11. `test(editing): test readline bracketed paste config, bindings, and fallback`
12. `feat(repl): wire safe prompt, HistoryStore, and ReadlineSession into REPL`
13. `test(pty): test interactive PTY editing, history privacy, and tab completion`
14. `test(security): verify history -c in PTY and secret/prompt guards`
15. `feat(explain): include history privacy note in --explain`
16. `test(explain): test --explain interactive history privacy summary`
17. `docs(phase-10): add phase 10 interactive editing teaching report and glossary`
18. `merge: phase 10 interactive editing into main`

## What comes next

**Phase 11: Scripting (14 commits)** — implementing `if/elif/else/fi`, `while/until/do/done`, `for/in/do/done`, `case/in/esac`, shell functions with `local` variables, positional parameters, `break`/`continue`/`return`, running script files, `set` options (`-e`, `-u`, `-x`, `-f`, `-C`, `-n`, `-v`, `pipefail`), and `trap` execution.
