"""Release readiness tests verifying packaging metadata, docs, and entry point."""

from __future__ import annotations

import unittest
from pathlib import Path

from carapace import __version__
from tests.sandbox import PROJECT_ROOT, Sandbox


class TestReleaseReadiness(unittest.TestCase):
    """Verify required release files, phase reports, and CLI --version."""

    def test_required_docs_and_packaging_files_exist(self) -> None:
        """Verify README, guides, CHANGELOG, LICENSE, pyproject.toml, and workflows exist."""
        required = [
            "README.md",
            "CHANGELOG.md",
            "LICENSE",
            "pyproject.toml",
            "docs/USER_GUIDE.md",
            "docs/MODULES.md",
            "docs/SECURITY.md",
            "docs/PRIVACY.md",
            "docs/GLOSSARY.md",
            "docs/KNOWN_DIFFERENCES.md",
            ".github/workflows/ci.yml",
            ".github/workflows/release.yml",
        ]
        for rel in required:
            self.assertTrue((PROJECT_ROOT / rel).is_file(), f"missing {rel}")

        phases_dir = PROJECT_ROOT / "docs" / "phases"
        phase_files = sorted(p.name for p in phases_dir.glob("phase-*.md"))
        self.assertGreaterEqual(len(phase_files), 13)

    def test_pyproject_version_matches_package_and_cli(self) -> None:
        """Verify pyproject.toml version matches carapace.__version__ and --version."""
        pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject_text)
        with Sandbox() as sb:
            res = sb.run_carapace(["--version"])
            self.assertEqual(res.returncode, 0)
            self.assertIn(__version__, res.stdout)


if __name__ == "__main__":
    unittest.main()
