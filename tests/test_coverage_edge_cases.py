"""Targeted edge-case tests for builtins, redirections, and executor hardening."""

from __future__ import annotations

import io
import os
import unittest

from carapace.ast import Redirect
from carapace.builtins import BuiltinContext, ShellExit
from carapace.builtins.introspect import builtin_getopts, builtin_test
from carapace.builtins.io import builtin_printf, builtin_read
from carapace.complete import CarapaceCompleter
from carapace.editing import ReadlineSession
from carapace.executor import Executor
from carapace.history import HistoryStore
from carapace.jobs import JobStatus, JobTable
from carapace.lexer import tokenize
from carapace.parser import parse
from carapace.privacy import NetworkAccessError, format_safe_log, is_owner_only, network_guard
from carapace.prompt import render_prompt
from carapace.redirect import RedirectError, SavedFds, apply_redirects
from carapace.repl import run_repl
from carapace.safe import RootRefusalError, check_root_refusal, resolve_safe_path, sanitize_environment
from carapace.variables import ShellState
from tests.sandbox import Sandbox


class TestBuiltinsEdgeCases(unittest.TestCase):
    """In-process edge-case tests for io, introspect, and env_misc builtins."""

    def test_read_printf_getopts_and_test_operators(self) -> None:
        """Exercise read flags, printf formats, getopts, and test file/int operators."""
        with Sandbox() as sb:
            f = sb.work / "sample.txt"
            f.write_text("abc", encoding="utf-8")
            os.chmod(f, 0o700)

            out, err = io.StringIO(), io.StringIO()
            st = ShellState(env={"HOME": str(sb.home)})
            st.cwd = str(sb.work)
            st.positional = ["-a", "-b", "val", "rest"]

            ctx_read = BuiltinContext(
                state=st,
                stdin=io.StringIO("one two\\ three\n"),
                stdout=out,
                stderr=err,
            )
            self.assertEqual(builtin_read(["-r", "V1", "V2"], ctx_read), 0)
            self.assertEqual(st.get("V1"), "one")
            self.assertEqual(st.get("V2"), "two\\ three")
            self.assertEqual(builtin_read(["V3"], ctx_read), 1)  # EOF

            ctx = BuiltinContext(state=st, stdin=io.StringIO(), stdout=out, stderr=err)
            self.assertEqual(builtin_printf(["%x:%o:%u:%c:%%", "15", "8", "42", "A"], ctx), 0)
            self.assertIn("f:10:42:A:%", out.getvalue())

            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 0)
            self.assertEqual(st.get("OPT"), "a")
            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 0)
            self.assertEqual(st.get("OPT"), "b")
            self.assertEqual(st.get("OPTARG"), "val")
            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx), 1)

            for expr in (
                ["-e", str(f)],
                ["-f", str(f)],
                ["-r", str(f)],
                ["-w", str(f)],
                ["-x", str(f)],
                ["-s", str(f)],
                ["-d", str(sb.work)],
                ["3", "-gt", "2"],
                ["2", "-le", "2"],
                ["1", "-ne", "2"],
                ["a", "!=", "b"],
                ["x", "-a", "y"],
            ):
                self.assertEqual(builtin_test(expr, ctx), 0, f"failed test {expr}")

    def test_redirect_and_executor_edge_branches(self) -> None:
        """Exercise <>, n>&-, &>, bad traps, and for-loop over positional params."""
        with Sandbox() as sb:
            rw = sb.work / "rw.txt"
            rw.write_text("hello", encoding="utf-8")
            with SavedFds() as saved:
                apply_redirects(
                    [
                        Redirect(fd=3, op="<>", target="rw.txt", line=1, column=1),
                        Redirect(fd=3, op=">&-", target="", line=1, column=1),
                    ],
                    saved,
                    cwd=str(sb.work),
                )

            with self.assertRaises(RedirectError):
                with SavedFds() as saved:
                    apply_redirects([Redirect(fd=1, op=">&", target="badfd", line=1, column=1)], saved, cwd=str(sb.work))

            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdin=io.StringIO("sec\nval\n"), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)
            ex.state.positional = ["p1", "p2"]
            ex.execute(parse("for p; do echo $p; done"))
            self.assertEqual(out.getvalue(), "p1\np2\n")

            ex.execute(parse("trap 'if true; then' ERR; false; trap - ERR"))
            self.assertIn("trap:", err.getvalue())
            ex.install_signal_trap("USR1", "")
            ex.install_signal_trap("USR1", "-")

    def test_parameter_forms_control_and_executor_redirects(self) -> None:
        """Exercise all parameter forms, control/misc error paths, and compound redirects."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home), "V": "a.b.c"}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(
                parse(
                    "echo ${#V}:${V#*.}:${V##*.}:${V%.*}:${V%%.*}\n"
                    "U=; echo ${U-x}:${U:-y}:${U+z}:${U:+w}:${U=init}\n"
                    "true && false || echo ok\n"
                    "! false | true; set -o pipefail; ! true | false\n"
                    "if true; then echo r1; fi > r1.txt\n"
                    "for z in 1; do echo r2; done > r2.txt\n"
                    "case k in k) echo r3;; esac > r3.txt\n"
                    "while false; do echo w; done > r4.txt\n"
                    "f_rec() { f_rec; }; f_rec\n"
                    "help; history\n"
                    "kill; kill -s TERM 999999; wait 999999\n"
                    "source missing_src.sh\n"
                )
            )
            self.assertIn("5:b.c:c:a.b:a", out.getvalue())
            self.assertIn("ok", out.getvalue())
            self.assertIn("maximum function recursion depth exceeded", err.getvalue())

    def test_prompt_complete_history_editing_and_cdpath_in_process(self) -> None:
        """Exercise prompt, completer, history, editing, and CDPATH in-process."""
        with Sandbox() as sb:
            sub = sb.home / "sub"
            sub.mkdir()
            (sub / "file.txt").write_text("x", encoding="utf-8")
            st = ShellState(env={"HOME": str(sb.home), "USER": "u", "CDPATH": str(sb.home)})
            st.cwd = str(sb.work)

            p1 = render_prompt(r"\u@\h:\w (\W) [\?]\n\\\$ ", st)
            self.assertIn("u@", p1)
            self.assertEqual(render_prompt("", st, fallback="> "), "> ")

            comp = CarapaceCompleter(st, line_buffer_fn=lambda: "cat ~/sub/")
            self.assertIn("~/sub/file.txt", comp.candidates("~/sub/fi", "cat ~/sub/fi"))
            self.assertIn("cd", comp.candidates("c", "c"))

            hs = HistoryStore(sb.home / ".carapace_history", max_entries=2)
            hs.record("one")
            hs.record("two")
            hs.record("three")
            self.assertEqual(len(hs.load()), 2)
            self.assertEqual(hs.search_reverse("two"), "two")
            hs.clear()

            prev_cwd = os.getcwd()
            try:
                ex = Executor(st, stdout=io.StringIO(), stderr=io.StringIO())
                self.assertEqual(ex.execute(parse("cd sub; set; [ -n x ]")), 0)
            finally:
                os.chdir(prev_cwd)

            class _LibEditMock:
                __doc__ = "Importing the readline module enables libedit."
                def parse_and_bind(self, _r: str) -> None: ...
                def set_completer_delims(self, _d: str) -> None: ...
                def set_completer(self, _f: object) -> None: ...
                def clear_history(self) -> None: ...
                def add_history(self, _s: str) -> None: ...
                def get_line_buffer(self) -> str: return ""

            rs = ReadlineSession(st, hs, rl_module=_LibEditMock())
            rs.configure()
            rs.add_history_entry("echo hi")

    def test_executor_control_io_introspect_and_redirect_branches(self) -> None:
        """Exercise remaining error and edge branches in executor, builtins, and redirect."""
        with Sandbox() as sb:
            noexec = sb.work / "noexec"
            noexec.write_text("x", encoding="utf-8")
            os.chmod(noexec, 0o600)
            okbin = sb.work / "okbin"
            okbin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            os.chmod(okbin, 0o755)
            adir = sb.work / "adir"
            adir.mkdir()

            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home), "PATH": str(sb.work)}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(parse("okbin; okbin; ./noexec; ./adir; ./missing; missing_cmd"))
            ex.execute(parse("echo one | cat | cat > p3.txt"))
            ex.execute(parse("(echo sub) > subr.txt"))
            ex.execute(parse("alias al='echo A'; fn_t() { echo F; }; type al fn_t echo okbin missing"))
            ex.execute(parse("command; command -v okbin; command -v missing"))
            ex.execute(parse("break 0; break bad; continue 0; continue bad"))
            ex.execute(parse("exit 1 2; source; exec; exec missing_exec"))
            ex.execute(parse("test -o ''; test ! -z x; [ -z '' ]; [ -n a"))
            ex.execute(parse("printf '%s\\n'; printf '%q\\n' x"))
            with self.assertRaises(ShellExit):
                ex.execute(parse("set -u; echo $UNDEF_IN_SIMPLE"))

            out_f = sb.work / "noclob.txt"
            out_f.write_text("keep", encoding="utf-8")
            with self.assertRaises(RedirectError):
                with SavedFds() as saved:
                    apply_redirects([Redirect(fd=1, op=">", target="noclob.txt", line=1, column=1)], saved, noclobber=True, cwd=str(sb.work))
            with SavedFds() as saved:
                apply_redirects([Redirect(fd=1, op="&>", target="amp.txt", line=1, column=1)], saved, cwd=str(sb.work))

    def test_remaining_error_branches_and_builtins(self) -> None:
        """Exercise remaining readonly, redirect, heredoc, read, printf, and cd error paths."""
        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdin=io.StringIO("sec\nval\n"), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(parse("readonly RO=1; RO=2; export RO=2; readonly RO=2; unset RO"))
            ex.execute(parse("RO=2 < missing_in.txt; echo hi > out_err.txt < missing_in.txt"))
            ex.execute(parse("if true; then echo ok; fi < missing_in.txt"))
            ex.execute(parse("while false; do echo no; done < missing_in.txt"))
            ex.execute(parse("(echo sub) < missing_in.txt"))
            ex.execute(parse("f_r() { echo f; }; f_r < missing_in.txt"))
            ex.execute(parse("kill -TERM 999999; kill -9 999999; kill -s INT 999999"))
            ex.execute(parse("read -s SEC; read -p 'P: ' VAR; read -z BAD"))
            ex.execute(parse("printf; printf '%d\\n' notnum"))
            ex.execute(parse("cd -; OLDPWD=''; cd -"))

            with SavedFds() as saved:
                apply_redirects(
                    [
                        Redirect(fd=1, op=">>", target="app.txt", line=1, column=1),
                        Redirect(fd=0, op="<<", target="EOF", line=1, column=1, heredoc_body="hi\n"),
                        Redirect(fd=3, op=">&", target="1", line=1, column=1),
                        Redirect(fd=3, op=">&-", target="", line=1, column=1),
                    ],
                    saved,
                    cwd=str(sb.work),
                )

    def test_lexer_jobs_expand_and_set_more_branches(self) -> None:
        """Exercise heredoc-strip lexer, JobTable repairs, command_sub, and set flags."""
        with Sandbox() as sb:
            (sb.work / "g1.txt").write_text("1", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)

            ex.execute(parse("echo ~ ~/sub *.txt $(echo subok)"))
            ex.execute(parse("set -euxfCnv; set +euxfCnv; set -o unknown_opt"))
            ex.execute(parse("explain 'if true; then'"))
            ex.execute(parse("cat <<-END\n\tindented\nEND\n"))

            toks = tokenize('echo "$(echo "nested")"\n')
            self.assertTrue(len(toks) >= 2)

            jt = JobTable()
            j1 = jt.add_job(1001, "j1", [1001], background=True)
            j2 = jt.add_job(1002, "j2", [1002], background=True)
            j3 = jt.add_job(1003, "j3", [1003], background=True)
            self.assertEqual(jt.find_by_pgid(1002), j2)
            self.assertIsNone(jt.find_by_pgid(9999))
            jt.remove_job(j3.job_id)
            jt.remove_job(j2.job_id)
            self.assertEqual(jt.current_job_id, j1.job_id)
            jt.update_status()

    def test_safe_privacy_and_repl_interrupt_branches(self) -> None:
        """Exercise safe.py, privacy.py, and repl.py KeyboardInterrupt/ShellExit branches."""
        with self.assertRaises(RootRefusalError):
            check_root_refusal(allow_root=False, euid=0)
        check_root_refusal(allow_root=True, euid=0)
        clean = sanitize_environment({"A": "1", "B\x00": "2", "ENV": "bad", "BASH_FUNC_x": "y"})
        self.assertEqual(clean, {"A": "1"})
        dirs, warns = resolve_safe_path(":rel:", safe_mode=True)
        self.assertEqual(dirs, [])
        self.assertTrue(len(warns) >= 2)
        self.assertEqual(format_safe_log("OK", 2), "event=OK count=2")
        with network_guard():
            import socket
            with self.assertRaises(NetworkAccessError):
                socket.socket()

        class _InterruptStream(io.StringIO):
            def __init__(self) -> None:
                super().__init__("exit 7\n")
                self._first = True
            def readline(self, size: int = -1) -> str:
                if self._first:
                    self._first = False
                    raise KeyboardInterrupt
                return super().readline(size)

        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(run_repl(stdin=_InterruptStream(), stdout=out, stderr=err, load_rc=False), 7)

        with Sandbox() as sb:
            f = sb.work / "priv.txt"
            f.write_text("p", encoding="utf-8")
            os.chmod(f, 0o600)
            self.assertTrue(is_owner_only(f))
            os.chmod(f, 0o644)
            self.assertFalse(is_owner_only(f))

    def test_parser_lexer_split_and_display_edges(self) -> None:
        """Exercise remaining parser, lexer, split, and display branches."""
        from carapace.display import sanitize_display
        from carapace.expand.split import WordSegment, split_fields

        self.assertEqual(sanitize_display("a\tb\nc", allow_newline=True, allow_tab=True), "a\tb\nc")
        self.assertIn("\\x1b", sanitize_display("\x1b[31m"))

        segs = [WordSegment("a:b", quoted=False, from_expansion=True)]
        self.assertEqual([[s.text for s in f] for f in split_fields(segs, "")], [["a:b"]])
        self.assertEqual([[s.text for s in f] for f in split_fields(segs, ":")], [["a"], ["b"]])

        for script in (
            "echo 1; echo 2 &",
            "{ echo g; } | cat",
            "(echo s) | cat",
            "case x in a) echo a;; b|c) echo bc;; *) echo d; esac",
            "if true; then echo t; fi; while false; do :; done; until true; do :; done",
            "for i in 1 2; do echo $i; done",
            "echo 'sq' \"dq\" \\$esc",
        ):
            tree = parse(script)
            self.assertTrue(len(tree.items) >= 1)

    def test_editing_interactive_and_extra_builtin_branches(self) -> None:
        """Exercise ReadlineSession interactive input_fn, printf/echo escapes, and test ops."""
        import sys
        st = ShellState(env={})
        hs = HistoryStore()
        rs = ReadlineSession(st, hs)

        class _FakeTTY(io.StringIO):
            def isatty(self) -> bool:
                return True

        fake_tty = _FakeTTY()
        orig_stdin = sys.stdin
        orig_term = os.environ.get("TERM")
        os.environ["TERM"] = "xterm-256color"
        sys.stdin = fake_tty  # type: ignore[assignment]
        try:
            out = io.StringIO()
            self.assertEqual(rs.read_line("$ ", fake_tty, out, input_fn=lambda _p: "echo ok"), "echo ok\n")
            def _eof(_p: str) -> str:
                raise EOFError
            self.assertEqual(rs.read_line("$ ", fake_tty, out, input_fn=_eof), "")
        finally:
            sys.stdin = orig_stdin
            if orig_term is None:
                os.environ.pop("TERM", None)
            else:
                os.environ["TERM"] = orig_term

        with Sandbox() as sb:
            out, err = io.StringIO(), io.StringIO()
            ex = Executor(ShellState(env={"HOME": str(sb.home)}), stdout=out, stderr=err)
            ex.state.cwd = str(sb.work)
            ex.execute(parse("echo -e 'a\\nb\\tc\\r\\\\'; echo -n no_nl"))
            ex.execute(parse("sleep 0.05 & wait %1"))
            ex.execute(parse("test 2 -ge 2; test 2 -eq 2; test 1 -lt 2; test -n abc; test -z ''"))
            ex.execute(parse("{ echo x; } < missing_grp_in.txt"))

            jt = JobTable()
            ja = jt.add_job(2001, "ja", [2001], background=True)
            jb = jt.add_job(2002, "jb", [2002], background=True)
            jt.mark_process_status(2001, 9)  # WIFSIGNALED(SIGKILL)
            self.assertEqual(ja.exit_status(), 137)
            self.assertEqual(jt.format_job(jb, pids_only=True), "2002")
            self.assertEqual(jt.get_job("%+"), jb)
            self.assertEqual(jt.get_job("%-"), ja)

            ex.execute(parse("set -u; case $UNDEF_CASE in *) echo no;; esac"))
            ex.execute(parse("set -u; for x in $UNDEF_FOR; do echo no; done"))

            ctx_r = BuiltinContext(
                state=ex.state,
                stdin=io.StringIO("a b c d\n"),
                stdout=out,
                stderr=err,
            )
            self.assertEqual(builtin_read(["A", "B"], ctx_r), 0)
            self.assertEqual(ex.state.get("B"), "b c d")
            ex.state.positional = ["-z"]
            ex.state.set_var("OPTIND", "1")
            self.assertEqual(builtin_getopts(["ab:", "OPT"], ctx_r), 0)
            self.assertEqual(ex.state.get("OPT"), "?")
            self.assertEqual(builtin_printf(["%s\\t%d\\n", "hi", "9"], ctx_r), 0)

            self.assertEqual(builtin_test(["a", "=", "a"], ctx_r), 0)
            self.assertEqual(builtin_test(["-f", "missing_f"], ctx_r), 1)
            self.assertEqual(builtin_test([], ctx_r), 1)
            self.assertEqual(builtin_test(["5", "-ge", "5"], ctx_r), 0)
            self.assertEqual(builtin_test(["5", "-le", "5"], ctx_r), 0)
            self.assertEqual(builtin_test(["5", "-ne", "6"], ctx_r), 0)
            self.assertEqual(builtin_test(["6", "-gt", "5"], ctx_r), 0)
            self.assertEqual(builtin_test(["4", "-lt", "5"], ctx_r), 0)
            self.assertEqual(builtin_test(["a", "!=", "b"], ctx_r), 0)
            comp = CarapaceCompleter(ex.state)
            self.assertTrue(len(comp.candidates("$", "echo $")) >= 1)
            self.assertEqual(comp.candidates("no_such_dir/x", "cat no_such_dir/x"), [])
            ex.execute(parse("export; readonly; unset -f no_such_fn"))

            self.assertEqual(builtin_printf(["%x %o %u %c %%\\n", "16", "9", "7", "Z"], ctx_r), 0)
            ex.execute(parse("echo -e '\\a\\b\\f\\v'; echo $0 $#:$$:$-:$@"))
            ex.execute(parse("echo piped_b | cat > pb.txt"))
            ex.execute(parse("alias; unalias no_such_al; history -c"))
            ex.execute(parse("cd a b; HOME=''; cd"))
            from carapace.explain import explain_command
            self.assertIn("<empty>", explain_command(""))


if __name__ == "__main__":
    unittest.main()
