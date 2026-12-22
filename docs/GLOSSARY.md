# Carapace Glossary

New terms introduced in each phase are appended here in plain language.

## Phase 1: Foundation

- **REPL (Read-Eval-Print Loop)**: The interactive cycle of a shell: print a prompt, read a line of text, process it, and repeat until told to exit.
- **EOF (End of File)**: A signal from the input stream meaning no more data will arrive. In a terminal, pressing `Ctrl-D` sends EOF.
- **TTY (Teletypewriter)**: A terminal device connected to a human user (as opposed to a file or pipe). Checking `isatty()` tells the shell whether to show an interactive prompt.
- **Entry Point**: The starting function (`carapace.__main__:main`) that Python runs when you invoke `python -m carapace` or the `carapace` command.
- **Standard Library**: The modules built into Python itself (such as `argparse`, `sys`, `io`, `unittest`). Using only the standard library for the shell's core avoids trusting third-party runtime code.
- **Conventional Commits**: A structured commit message format (`type(scope): summary`) that makes project history easy to read and audit.
