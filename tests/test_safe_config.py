"""Tests for root refusal, environment sanitization, PATH policy, and rc checker."""

from __future__ import annotations

import unittest

from carapace.config import check_rc_file_safety
from carapace.safe import (
    SAFE_DEFAULT_PATH,
    RootRefusalError,
    check_root_refusal,
    resolve_safe_path,
    sanitize_environment,
)
from tests.sandbox import Sandbox


class TestSafeAndConfig(unittest.TestCase):
    """Verify core safety policies and rc file checks."""

    def test_root_refusal_blocks_uid_zero_unless_allowed(self) -> None:
        """Verify UID 0 is rejected unless --allow-root is enabled."""
        with self.assertRaises(RootRefusalError):
            check_root_refusal(allow_root=False, euid=0)
        check_root_refusal(allow_root=True, euid=0)
        check_root_refusal(allow_root=False, euid=1000)

    def test_sanitize_environment_strips_shellshock_and_hooks(self) -> None:
        """Verify BASH_FUNC_*, ENV, BASH_ENV, and NUL entries are removed."""
        raw = {
            "HOME": "safe_home",
            "LANG": "C",
            "BASH_FUNC_evil%%": "() { echo pwned; }",
            "BASH_ENV": "evil.sh",
            "ENV": "evil2.sh",
            "BAD_NUL": "abc\x00def",
        }
        clean = sanitize_environment(raw)
        self.assertEqual(clean, {"HOME": "safe_home", "LANG": "C"})

    def test_resolve_safe_path_defaults_and_warns_on_unsafe_entries(self) -> None:
        """Verify unset PATH uses safe default and empty/relative entries are dropped."""
        dirs, warnings = resolve_safe_path(None)
        self.assertEqual(dirs, SAFE_DEFAULT_PATH.split(":"))
        self.assertEqual(warnings, [])

        with Sandbox() as sb:
            raw_path = f":.:relative_bin:{sb.work}"
            dirs, warnings = resolve_safe_path(raw_path, safe_mode=True)
            self.assertEqual(dirs, [str(sb.work)])
            self.assertEqual(len(warnings), 3)

    def test_rc_file_checker_enforces_ownership_and_permissions(self) -> None:
        """Verify rc file must be owned by user and not writable by group/others."""
        with Sandbox() as sb:
            rc = sb.home / ".carapacerc"
            self.assertEqual(check_rc_file_safety(rc), (False, None))

            rc.write_text("# safe config\n", encoding="utf-8")
            rc.chmod(0o600)
            ok, warn = check_rc_file_safety(rc)
            self.assertTrue(ok)
            self.assertIsNone(warn)

            rc.chmod(0o660)
            ok_grp, warn_grp = check_rc_file_safety(rc)
            self.assertFalse(ok_grp)
            self.assertIsNotNone(warn_grp)

            rc.chmod(0o600)
            ok_uid, warn_uid = check_rc_file_safety(rc, current_uid=999999)
            self.assertFalse(ok_uid)
            self.assertIsNotNone(warn_uid)


if __name__ == "__main__":
    unittest.main()
