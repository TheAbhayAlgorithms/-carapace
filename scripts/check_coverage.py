"""Stdlib trace-based coverage measurement script for Carapace."""

from __future__ import annotations

import ast
import pathlib
import sys
import trace
import unittest


def measure_coverage(min_percent: float = 85.0) -> float:
    """Run the full test suite under trace and return line coverage percentage."""
    root = pathlib.Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    tracer = trace.Trace(count=1, trace=0)
    suite = tracer.runfunc(unittest.defaultTestLoader.discover, "tests")
    result = tracer.runfunc(unittest.TextTestRunner(verbosity=1).run, suite)
    if not result.wasSuccessful():
        return 0.0

    counts = tracer.results().counts
    total_exec = 0
    total_hit = 0
    for py in sorted(pathlib.Path("src/carapace").rglob("*.py")):
        src = py.read_text(encoding="utf-8")
        tree = ast.parse(src)
        skip_lines: set[int] = set()
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.If)
                and isinstance(node.test, ast.Name)
                and node.test.id == "TYPE_CHECKING"
            ):
                for sub in ast.walk(node):
                    if hasattr(sub, "lineno"):
                        skip_lines.add(sub.lineno)
            if (
                isinstance(node, ast.If)
                and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Name)
                and node.test.left.id == "__name__"
            ):
                for sub in ast.walk(node):
                    if hasattr(sub, "lineno"):
                        skip_lines.add(sub.lineno)
        stmt_lines = {
            node.lineno
            for node in ast.walk(tree)
            if isinstance(node, ast.stmt)
            and node.lineno not in skip_lines
            and not isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom),
            )
            and not (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            )
            and not (isinstance(node, ast.AnnAssign) and node.value is None)
        }
        abs_p = str(py.resolve())
        hit = sum(1 for ln in stmt_lines if counts.get((abs_p, ln), 0) > 0)
        total_exec += len(stmt_lines)
        total_hit += hit

    pct = (100.0 * total_hit / total_exec) if total_exec else 100.0
    print(f"COVERAGE: {total_hit}/{total_exec} ({pct:.1f}%)")
    if pct < min_percent:
        print(f"Coverage {pct:.1f}% is below {min_percent:.1f}% threshold", file=sys.stderr)
        return pct
    return pct


if __name__ == "__main__":
    cov = measure_coverage()
    sys.exit(0 if cov >= 85.0 else 1)
