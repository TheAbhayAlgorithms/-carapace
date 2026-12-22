"""Static safety checks for the Carapace test suite."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
EXEMPT_FILES = {"sandbox.py", "test_static_safety.py", "test_source_scan.py"}
FORBIDDEN_CALLS = {
    ("os", "system"),
    ("os", "popen"),
    ("os", "remove"),
    ("os", "unlink"),
    ("os", "rmdir"),
    ("shutil", "rmtree"),
    ("subprocess", "run"),
    ("subprocess", "Popen"),
    ("subprocess", "call"),
    ("subprocess", "check_call"),
    ("subprocess", "check_output"),
}
DESTRUCTIVE_PREFIXES = ("rm ", "mv ", "dd ", "mkfs", "chmod -R", "chown -R")
ALLOWED_ABS_PATHS = {"/usr/bin:/bin", "/bin/sleep", "/bin/echo", "/bin/sh"}


def _call_name(node: ast.Call) -> tuple[str, str] | None:
    """Return (module, attr) for attribute calls or (func, '') for bare calls."""
    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
        return (node.func.value.id, node.func.attr)
    return None


class TestStaticSafety(unittest.TestCase):
    """Ensure tests only execute commands via Sandbox and never touch real paths."""

    def test_no_direct_subprocess_or_destructive_calls_in_tests(self) -> None:
        """Fail if any test calls subprocess/os/shutil destructive APIs outside Sandbox."""
        for path in sorted(TESTS_DIR.glob("*.py")):
            if path.name in EXEMPT_FILES:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    pair = _call_name(node)
                    if pair in FORBIDDEN_CALLS:
                        self.fail(
                            f"{path.name}:{node.lineno}: forbidden direct call {pair[0]}.{pair[1]}"
                        )

    def test_no_unapproved_absolute_paths_or_destructive_strings(self) -> None:
        """Fail if test string literals contain unapproved absolute paths or destructive cmds."""
        for path in sorted(TESTS_DIR.glob("*.py")):
            if path.name in EXEMPT_FILES:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    val = node.value
                    if val.startswith("/") and val not in ALLOWED_ABS_PATHS:
                        self.fail(
                            f"{path.name}:{node.lineno}: unapproved absolute path {val!r}"
                        )
                    for prefix in DESTRUCTIVE_PREFIXES:
                        if val.startswith(prefix):
                            self.fail(
                                f"{path.name}:{node.lineno}: destructive command literal {val!r}"
                            )


if __name__ == "__main__":
    unittest.main()
