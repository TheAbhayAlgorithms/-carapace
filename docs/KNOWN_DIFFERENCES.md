# Known Differences Between Carapace, `dash`, and `bash --posix`

Carapace targets POSIX Shell Command Language (Issue 8) conformance while prioritizing security, privacy, and clarity. The following intentional or documented differences exist relative to `dash` and `bash --posix`:

1. **Brace Expansion (`{a,b}`, `{1..5}`)**:
   - Carapace supports brace expansion as a documented extension (like `bash`), whereas strict POSIX `dash` treats `{a,b}` literally.
2. **Backtick Command Substitution (`` `...` ``)**:
   - Carapace intentionally supports `$(...)` only, avoiding legacy backtick backslash-nesting ambiguities.
3. **`PS1`/`PS2` Command Substitution**:
   - For safety, Carapace never executes `$(...)` inside prompt strings (`PS1`/`PS2`); `bash` executes them when `promptvars` is enabled.
4. **`PATH` Policy in `--safe` Mode**:
   - Carapace drops empty (`""`) and relative `PATH` entries in `--safe` mode and defaults unset `PATH` to `/usr/bin:/bin`, preventing current-directory binary hijacking.
5. **History Privacy & Permissions**:
   - Carapace enforces `0600` on `~/.carapace_history`, ignores commands starting with whitespace, and filters secret patterns (`TOKEN=`, `API_KEY=`, etc.) automatically.
6. **Dynamic `local` Variables & `pipefail`**:
   - Carapace includes `local` inside functions and `set -o pipefail` (both common extensions beyond minimal POSIX `dash`).
7. **Error Prefix Format**:
   - Diagnostic messages are prefixed with `carapace: ...` and sanitized via `sanitize_display()` rather than `dash:` or `bash:`.
