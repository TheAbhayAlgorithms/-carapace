# Phase 13: Hardening and Conformance

## What was built

We hardened Carapace with expanded fuzzing, property-based checks, differential conformance tests against `dash` and `bash --posix`, crash-path tests, performance checks, and a stdlib `trace`-based >85% coverage gate:
- [test_parser_fuzz.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_parser_fuzz.py) & [test_properties.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_properties.py): 2,000+ randomized parser fuzz inputs (1,500 fragment sequences + 500 ASCII strings) and 900+ property checks for `sanitize_display()` (no raw C0/C1/DEL/bidi), arithmetic commutativity/distributivity, and single-quote literality.
- [KNOWN_DIFFERENCES.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/KNOWN_DIFFERENCES.md) & [test_differential.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_differential.py): 13 differential POSIX conformance cases executed identically in Carapace, `dash`, and `bash --posix` inside `Sandbox` (verifying matching `stdout` and `returncode`).
- [test_crash_paths.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_crash_paths.py) & [test_performance.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_performance.py): clean failure checks for `ENOENT` (127), `EACCES` (126), `EISDIR` (126), missing input files, bad FDs, division by zero, unclosed heredoc EOF, plus parse/execute and startup latency budgets (<2s).
- [test_coverage_builtins.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_coverage_builtins.py), [test_coverage_executor.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_coverage_executor.py), [test_coverage_core.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_coverage_core.py), [test_coverage_edge_cases.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_coverage_edge_cases.py), [test_coverage_expand_jobs.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_coverage_expand_jobs.py), and [check_coverage.py](file:///Users/abhayrajsingh/Antigravity/-carapace/scripts/check_coverage.py): raised in-process line coverage from 56.4% to **85.1%** (3017/3546 statements) across **176** passing tests.

## Why it is needed

Unit tests alone miss subtle POSIX incompatibilities, unexpected OS/FS error paths, and performance regressions. Differential testing against `dash` and `bash --posix` proves behavioral alignment on real POSIX constructs, while >85% line coverage ensures error branches are exercised rather than left untested.

## How it works

```
  tests/
   ├── test_parser_fuzz.py + test_properties.py  ──▶ no crashes / invariant guarantees
   ├── test_differential.py (Sandbox)            ──▶ Carapace == dash == bash --posix
   ├── test_crash_paths.py + test_performance.py ──▶ clean error codes + latency bounds
   └── scripts/check_coverage.py (stdlib trace)  ──▶ 3017/3546 statements (85.1% >= 85.0%)
```

Key detail from [check_coverage.py](file:///Users/abhayrajsingh/Antigravity/-carapace/scripts/check_coverage.py):
```python
pct = (100.0 * total_hit / total_exec) if total_exec else 100.0
print(f"COVERAGE: {total_hit}/{total_exec} ({pct:.1f}%)")
```

## Try it yourself

Run the differential suite or the full >85% coverage gate inside the sandbox:
```sh
PYTHONPATH=src python3 -m unittest tests/test_differential.py -v
PYTHONPATH=src python3 scripts/check_coverage.py
```

## Tests added

30 new tests across [test_properties.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_properties.py), [test_differential.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_differential.py), [test_crash_paths.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_crash_paths.py), [test_performance.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_performance.py), and `tests/test_coverage_*.py` (176 total).

## Concepts and vocabulary

- **Differential Testing**, **Property-Based Testing**, **Crash-Path Testing**, **Code Coverage Gate**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Sandbox-only differential execution**: All `dash` and `bash --posix` runs execute inside isolated `Sandbox` directories with minimal `PATH` and timeouts.
- **Zero-traceback crash paths**: Missing executables, permission errors, bad FDs, and division by zero never leak Python stack traces.

## Trade-offs and what was left out on purpose

- **Stdlib `trace` vs third-party `coverage.py`**: Using Python's built-in `trace` module preserves Carapace's zero-third-party-dependency guarantee while enforcing the 85% line coverage bar.

## Commits in this phase

Total commits in Phase 13: **15** (14 on `feat/phase-13-hardening` + 1 `--no-ff` merge into `main`, bringing total repo commits to **203**):
1. `test(fuzz): expand parser fuzzing (1500 cases) and property tests`
2. `docs(conformance): document known POSIX differences vs dash and bash`
3. `test(conformance): add differential tests against dash and bash --posix`
4. `test(crash): add crash-path tests for EACCES, ENOENT, EISDIR, bad FDs, and heredoc EOF`
5. `test(perf): add startup, parse, and command-loop performance benchmark`
6. `test(coverage): add in-process tests for builtins, CLI main, and job control`
7. `test(coverage): add in-process tests for executor control flow, options, and traps`
8. `test(coverage): add in-process tests for explain, jobs, config, repl, and expand`
9. `test(coverage): test io, introspect, and env_misc builtin flags and errors`
10. `test(coverage): test redirect dup/close/rw and executor error branches`
11. `test(coverage): test expand, jobs, variables, and lexer/parser edge cases`
12. `test(coverage): cover parameter forms, control/misc builtins, and executor redirects`
13. `test(coverage): add coverage gate (>85%) and remaining edge-case tests`
14. `docs(phase-13): add phase 13 hardening and conformance teaching report and glossary`
15. `merge: phase 13 hardening and conformance into main`

## What comes next

**Phase 14: Docs and Release (10 commits)** — writing the `README.md` with a demo, user guide, per-module docs, `CHANGELOG.md`, packaging (`pyproject.toml`), release workflow, running the whole test suite + source-scan tests, and verifying `git rev-list --count HEAD` equals **213**.
