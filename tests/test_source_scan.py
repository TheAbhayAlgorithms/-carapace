"""Source-scan security test banning unsafe execution primitives in src/carapace."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src" / "carapace"
BANNED_BUILTINS = {"eval", "exec", "compile"}
BANNED_OS_ATTRS = {"system", "popen"}


def scan_ast_for_unsafe_calls(tree: ast.AST, filename: str = "<string>") -> list[str]:
    """Return a list of security violations found in an AST."""
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id in BANNED_BUILTINS:
            violations.append(f"{filename}:{node.lineno}: banned call {node.func.id}()")
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "os"
            and node.func.attr in BANNED_OS_ATTRS
        ):
            violations.append(f"{filename}:{node.lineno}: banned call os.{node.func.attr}()")
        for kw in node.keywords:
            if kw.arg == "shell":
                if not (isinstance(kw.value, ast.Constant) and kw.value.value is False):
                    violations.append(
                        f"{filename}:{node.lineno}: banned shell=True/non-False argument"
                    )
    return violations


class TestSourceScan(unittest.TestCase):
    """Enforce zero command-injection primitives across the Carapace source tree."""

    def test_source_tree_has_no_unsafe_execution_calls(self) -> None:
        """Scan all .py files in src/carapace for banned execution primitives."""
        py_files = sorted(SRC_DIR.rglob("*.py"))
        self.assertGreater(len(py_files), 0, "Expected at least one source file")
        all_violations: list[str] = []
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            all_violations.extend(scan_ast_for_unsafe_calls(tree, str(path.relative_to(SRC_DIR))))
        self.assertEqual(all_violations, [], "\n".join(all_violations))

    def test_scanner_catches_banned_patterns(self) -> None:
        """Prove the AST scanner detects os.system, shell=True, eval, exec, and compile."""
        bad_samples = [
            "os.system('ls')",
            "subprocess.run(['ls'], shell=True)",
            "eval('1+1')",
            "exec('x=1')",
            "compile('x=1', '<x>', 'exec')",
        ]
        for sample in bad_samples:
            found = scan_ast_for_unsafe_calls(ast.parse(sample))
            self.assertGreater(len(found), 0, f"Scanner missed: {sample}")


if __name__ == "__main__":
    unittest.main()
