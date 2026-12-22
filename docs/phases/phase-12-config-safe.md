# Phase 12: Config and Safe Mode

## What was built

We completed Carapace's startup configuration loader, alias expansion, `--safe` mode guards, and `--explain` safety reporting across [config.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/config.py), [safe.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/safe.py), [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py), [repl.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/repl.py), [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py), and [\_\_main\_\_.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/__main__.py):
- `load_rc_file()` and `default_rc_path()` in [config.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/config.py): loads `~/.carapacerc` on interactive startup **only** after `check_rc_file_safety()` confirms it is a regular file owned by the current user and not writable by group or others (plus `--norc` flag to skip).
- Command-position alias expansion in [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py) (cycle-safe `seen_aliases` set).
- `check_destructive_command()` in [safe.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/safe.py) and interactive confirmation prompt in [executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/executor.py): in `--safe` mode, prompts `[y/N]` before running destructive patterns (`rm` recursive on `/`, `*`, `.`, `..`, `~`, `mkfs*`, `dd of=/dev/...`, `chmod -R ... /`) and aborts with status `1` unless confirmed.
- `format_safe_checks()` in [explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/explain.py): reports destructive-command guards and `noclobber` status in `--explain` (respecting `--safe`).

## Why it is needed

Loading an untrusted or group-writable `~/.carapacerc` is a classic local privilege-escalation vector. Similarly, `--safe` mode protects users from accidental file overwrites (`noclobber`), dash-leading wildcard option injection (`-rf`), and high-blast-radius destructive commands without needing external wrappers.

## How it works

```
  carapace --safe
       │
       ├── startup: check_rc_file_safety(~/.carapacerc) ─▶ load only if regular, owner, !0022
       ├── redirects: noclobber (O_EXCL) enabled by default
       ├── globbing:  warns on dash-leading matches (e.g. -rf)
       └── exec:      check_destructive_command(words) ─▶ prompt [y/N] or abort (1)
```

Key detail from [config.py](file:///Users/abhayrajsingh/Antigravity/-carapace/src/carapace/config.py):
```python
safe, warning = check_rc_file_safety(rc_path)
if not safe:
    if warning is not None and stderr is not None:
        print(warning, file=stderr)
    return False
```

## Try it yourself

Verify `--safe --explain` inside the sandbox:
```sh
PYTHONPATH=src python3 -c "from tests.sandbox import Sandbox
with Sandbox() as sb:
    r = sb.run_carapace(['--safe', '--explain', 'echo hi > out.txt'])
    print(r.stdout)"
```
Expected output includes:
```text
Safety checks:
  noclobber: '>' will refuse to overwrite existing files
```

## Tests added

4 new tests across [test_config_safe.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_config_safe.py) and [test_explain.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_explain.py) (146 total):
- `TestConfigAndSafeMode` (3 tests): `0600` `~/.carapacerc` loading aliases/options/vars, rejection of `0666` `~/.carapacerc`, and `--safe` guards (`noclobber`, dash-leading wildcard warning, destructive-pattern confirmation abort).
- `TestExplainTokens` (1 test): `--safe --explain` reporting `destructive guard:` and `noclobber:`.

## Concepts and vocabulary

- **Startup RC File (`~/.carapacerc`)**, **Permission Gate (`!0022`)**, **Destructive-Pattern Guard**, **Alias Expansion**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Untrusted rc rejection**: `load_rc_file()` refuses symlinks/FIFOs, files owned by other UIDs, and group/world-writable files.
- **Fail-closed `--safe` confirmation**: Any response other than `y`/`yes` (including EOF) aborts the destructive command.

## Trade-offs and what was left out on purpose

- **Single-level alias expansion**: Aliases expand in command position (`words[0]`) with cycle detection, keeping parser/AST structure simple and predictable.

## Commits in this phase

Total commits in Phase 12: **8** (7 on `feat/phase-12-config-safe` + 1 `--no-ff` merge into `main`, bringing total repo commits to **188**):
1. `feat(config): load ~/.carapacerc after ownership and permission checks`
2. `test(config): test rc file loading, aliases/options from config, and permission rejection`
3. `feat(executor): expand aliases in command position during execution`
4. `feat(safe): add destructive-pattern confirmation guard in --safe mode`
5. `test(safe): test --safe guards (noclobber, destructive confirmation, dash wildcard warning)`
6. `feat(explain): polish --explain output with safe-mode checks`
7. `docs(phase-12): add phase 12 config and safe mode teaching report and glossary`
8. `merge: phase 12 config and safe mode into main`

## What comes next

**Phase 13: Hardening and Conformance (15 commits)** — expanding parser fuzzing and property tests, running differential tests against `dash` and `bash --posix` inside the sandbox (with a documented known-differences list), adding crash-path tests, a performance check, and raising test coverage above 85%.
