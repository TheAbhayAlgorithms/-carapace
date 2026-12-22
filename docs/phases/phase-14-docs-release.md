# Phase 14: Docs and Release

## What was built

We completed Carapace's documentation, packaging, release automation, and final verification:
- [README.md](file:///Users/abhayrajsingh/Antigravity/-carapace/README.md): Project overview, security highlights, interactive/script/`--explain` quick demo, documentation links, and test commands.
- [USER_GUIDE.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/USER_GUIDE.md) & [MODULES.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/MODULES.md): End-user CLI/feature guide and per-module architecture reference covering all 20+ modules in `src/carapace/`.
- [CHANGELOG.md](file:///Users/abhayrajsingh/Antigravity/-carapace/CHANGELOG.md): Release notes for `v0.1.0` across Phases 1–14.
- [pyproject.toml](file:///Users/abhayrajsingh/Antigravity/-carapace/pyproject.toml): Updated packaging metadata (`requires-python = ">=3.9"`, classifiers, zero runtime dependencies, `carapace` console script entry point).
- [release.yml](file:///Users/abhayrajsingh/Antigravity/-carapace/.github/workflows/release.yml) & [ci.yml](file:///Users/abhayrajsingh/Antigravity/-carapace/.github/workflows/ci.yml): Tag-triggered (`v*`) release workflow and CI running `unittest discover` + `scripts/check_coverage.py`.
- [test_release.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_release.py): Verifies all required documentation, phase reports, workflows, and `--version` parity with `pyproject.toml`.

## Why it is needed

Clear user documentation, module maps, reproducible packaging metadata, and automated release gates ensure anyone can install, audit, and verify Carapace without guessing how its internals or security guarantees work.

## How it works

```
  git tag v0.1.0 ─▶ release.yml
                       ├── PYTHONPATH=src python3 -m unittest discover -s tests -v
                       ├── PYTHONPATH=src python3 scripts/check_coverage.py (>=85%)
                       └── python -m build ─▶ dist/*.whl + dist/*.tar.gz
```

## Try it yourself

Run the release readiness tests, both source-scan/static-safety tests, and the full test suite inside the sandbox:
```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
git rev-list --count HEAD
```

## Tests added

2 new tests in [test_release.py](file:///Users/abhayrajsingh/Antigravity/-carapace/tests/test_release.py) (178 total):
- `test_required_docs_and_packaging_files_exist`: Verifies `README.md`, `CHANGELOG.md`, `LICENSE`, `pyproject.toml`, guides, workflows, and phase reports exist.
- `test_pyproject_version_matches_package_and_cli`: Verifies `pyproject.toml` version matches `carapace.__version__` and `carapace --version` in `Sandbox`.

## Concepts and vocabulary

- **PEP 517 Packaging (`pyproject.toml`)**, **Release Workflow (`.github/workflows/release.yml`)**, **Changelog (`CHANGELOG.md`)**.

All terms have been appended to [GLOSSARY.md](file:///Users/abhayrajsingh/Antigravity/-carapace/docs/GLOSSARY.md).

## Security notes

- **Release gate enforcement**: `release.yml` refuses to build or publish artifacts unless the entire test suite (including `test_source_scan.py` and `test_static_safety.py`) and >85% coverage gate pass.
- **Zero runtime dependencies**: `dependencies = []` in [pyproject.toml](file:///Users/abhayrajsingh/Antigravity/-carapace/pyproject.toml) preserves Carapace's zero-supply-chain-risk stdlib core.

## Trade-offs and what was left out on purpose

- **Pure-Python wheel (`sdist`/`wheel`) without binary extensions**: Keeps Carapace portable across POSIX systems (macOS and Linux) with Python 3.9+.

## Commits in this phase

Total commits in Phase 14: **10** (9 on `feat/phase-14-docs-release` + 1 `--no-ff` merge into `main`, bringing total repo commits to **213**):
1. `docs(readme): write comprehensive README with demo and safety overview`
2. `docs(guide): add Carapace user guide`
3. `docs(modules): add per-module architecture and API reference`
4. `docs(changelog): add CHANGELOG.md for v0.1.0`
5. `build(packaging): update pyproject.toml metadata and Python 3.9+ support`
6. `ci(release): add GitHub Actions release workflow and update CI`
7. `test(packaging): verify package metadata, entry point, and docs links in Sandbox`
8. `docs(glossary): finalize GLOSSARY.md with release and packaging terms`
9. `docs(phase-14): add final Phase 14 docs and release teaching report`
10. `merge: phase 14 docs and release into main`

## Final Status

All **14 phases** and **213 commits** are complete on `main`.
