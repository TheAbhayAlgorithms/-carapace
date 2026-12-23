# Carapace

A safe, POSIX-style command shell written in pure Python (standard library only for the core) with security-by-construction, full job control, interactive editing, and comprehensive sandboxed verification.

## Key Features

- **Zero third-party runtime dependencies**: Lexer, recursive-descent parser, AST executor, POSIX expansions, pipes/redirections, job control, and readline editing are built strictly on Python's standard library.
- **Security & privacy by construction**:
  - No `os.system`, `os.popen`, `eval`, `exec`, or `shell=True` anywhere in `src/carapace/` (enforced by AST source-scan tests).
  - `sanitize_display()` escapes C0/C1/DEL/ANSI/bidi sequences in prompts, filenames, completions, and error messages.
  - `0600` owner-only history (`~/.carapace_history`) with leading-space exclusion and secret-pattern filtering.
- **Safe & Explain Modes**: `--safe` enables `noclobber` (`O_EXCL`), `PATH` filtering, dash-leading wildcard warnings, and `[y/N]` destructive-command confirmation; `--explain` runs a dry-run showing tokens, AST, expansions, job plan, and safety checks.

## Tech Stack

- **Language**: Python 3.9+ (`setuptools` package, `pyproject.toml`)
- **Quality & Testing**: `unittest`, `ruff`, `mypy` (`strict = true`)

## Prerequisites

- Python 3.9 or later (POSIX environment)

## Installation & Running

```sh
git clone https://github.com/TheAbhayAlgorithms/-carapace.git
cd -carapace
pip install -e .
carapace
```

Or run directly without installing:

```sh
PYTHONPATH=src python3 -m carapace
```

## Usage Examples

```sh
# Inspect a command safely without running it
PYTHONPATH=src python3 -m carapace --explain 'X=3; echo $((X + 4)) *.py | wc -l'

# Run a script with --safe mode guards enabled
PYTHONPATH=src python3 -m carapace --safe path/to/script.sh arg1 arg2
```

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 scripts/check_coverage.py
```

## Folder Structure

```text
.
├── docs/        # User guide, module architecture, security & privacy policies
├── scripts/     # Coverage verification script
├── src/         # carapace Python package (lexer, parser, AST, executor, builtins)
└── tests/       # unittest suite including AST security scan tests
```

## Documentation

- [User Guide](./docs/USER_GUIDE.md)
- [Per-Module Architecture](./docs/MODULES.md)
- [Security Policy](./docs/SECURITY.md)
- [Privacy Policy](./docs/PRIVACY.md)
- [Known Differences vs dash & bash](./docs/KNOWN_DIFFERENCES.md)
- [Glossary](./docs/GLOSSARY.md)
- [Changelog](./CHANGELOG.md)

## Contributing

1. Fork the repository and create a branch.
2. Run the test suite (`PYTHONPATH=src python3 -m unittest discover -s tests -v`) before opening a pull request.

## License

[MIT](./LICENSE)
