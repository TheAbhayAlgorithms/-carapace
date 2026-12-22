"""Differential conformance tests comparing Carapace against dash and bash --posix."""

from __future__ import annotations

import shutil
import unittest

from tests.sandbox import Sandbox

_DIFFERENTIAL_CASES: list[tuple[str, str]] = [
    ("quoting_and_vars", "X=world; echo 'hello $X' \"hello $X\" $X\n"),
    ("param_defaults", "A=; B=ok; echo ${A:-def}:${A-def}:${B:+alt}:${#B}\n"),
    ("param_trim", "P=one.two.three; echo ${P#*.}:${P##*.}:${P%.*}:${P%%.*}\n"),
    ("arithmetic", "X=4; Y=3; echo $((X + Y * 2)) $((X > Y ? 10 : 20))\n"),
    ("cmd_sub_and_pipes", "echo $(echo abc | tr a-z A-Z)\n"),
    ("and_or_negation", "true && echo yes; false || echo fallback; ! false; echo $?\n"),
    ("if_elif_else", "N=2; if test $N -eq 1; then echo 1; elif test $N -eq 2; then echo 2; else echo 3; fi\n"),
    ("loops_break_continue", "i=0; while test $i -lt 4; do i=$((i+1)); if test $i -eq 2; then continue; fi; echo $i; done\n"),
    ("case_glob", "for w in foo.c bar.h; do case $w in *.c) echo C;; *.h) echo H;; esac; done\n"),
    ("functions_return", "f() { echo $1:$#; return 7; }; f hi there; echo $?\n"),
    ("subshell_isolation", "X=1; (X=2; echo $X); echo $X\n"),
    ("redirects_and_heredoc", "cat <<EOF > out.txt\nline1\nEOF\ncat < out.txt\n"),
    ("set_errexit", "set -e; if false; then echo no; fi; echo ok; false; echo never\n"),
]


class TestDifferentialPOSIX(unittest.TestCase):
    """Run identical POSIX scripts in Carapace, dash, and bash --posix inside Sandbox."""

    def test_differential_against_dash_and_bash_posix(self) -> None:
        """Compare stdout and exit status across Carapace, dash, and bash --posix."""
        dash = shutil.which("dash")
        bash = shutil.which("bash")
        if not dash or not bash:
            self.skipTest("dash or bash not available")

        for name, script in _DIFFERENTIAL_CASES:
            with self.subTest(case=name):
                with Sandbox() as sb_c, Sandbox() as sb_d, Sandbox() as sb_b:
                    res_c = sb_c.run_carapace(stdin_data=script)
                    res_d = sb_d.run_command([dash, "-s"], stdin_data=script)
                    res_b = sb_b.run_command([bash, "--posix", "-s"], stdin_data=script)

                    self.assertEqual(res_c.stdout, res_d.stdout, f"stdout mismatch vs dash on {name}")
                    self.assertEqual(res_c.returncode, res_d.returncode, f"rc mismatch vs dash on {name}")
                    self.assertEqual(res_c.stdout, res_b.stdout, f"stdout mismatch vs bash on {name}")
                    self.assertEqual(res_c.returncode, res_b.returncode, f"rc mismatch vs bash on {name}")


if __name__ == "__main__":
    unittest.main()
