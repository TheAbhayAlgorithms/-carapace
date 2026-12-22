# Carapace Privacy Model

Carapace is designed to run locally with zero telemetry and minimal data exposure.

## Guarantees

1. **Zero network calls in the shell**: Carapace itself makes no network requests (no telemetry, update checks, crash reports, or downloads). Proven at test time by `network_guard()` in `src/carapace/privacy.py`. Note: external programs you choose to run from the shell may use the network independently.
2. **Owner-only file permissions**: Sensitive files (such as history) are created with `open_owner_only()` using mode `0600` under a restrictive `0077` umask.
3. **No secrets in logs or errors**: `format_safe_log()` records event codes and counts only, never environment variable values or user input.
4. **No keystroke logging**: Input is never logged to disk outside explicit, privacy-filtered history rules (added in Phase 10).
