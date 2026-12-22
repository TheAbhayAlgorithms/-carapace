"""Command execution engine for Carapace (single-threaded, fork/execve)."""

from __future__ import annotations

import fnmatch
import os
import shlex
import signal
import sys
from collections.abc import Mapping, Sequence
from typing import TextIO

from carapace.ast import (
    AndOrList,
    CaseClause,
    CommandList,
    CommandNode,
    ForClause,
    FunctionDef,
    Group,
    IfClause,
    Pipeline,
    Redirect,
    SimpleCommand,
    Subshell,
    UntilClause,
    WhileClause,
)
from carapace.builtins import (
    BuiltinContext,
    FunctionReturn,
    LoopBreak,
    LoopContinue,
    ShellExit,
    is_special_builtin,
    lookup_builtin,
)
from carapace.builtins import (
    control as _builtins_control,  # noqa: F401
    env_misc as _builtins_env_misc,  # noqa: F401
    introspect as _builtins_introspect,  # noqa: F401
    io as _builtins_io,  # noqa: F401
    jobs as _builtins_jobs,  # noqa: F401
    nav as _builtins_nav,  # noqa: F401
    vars as _builtins_vars,  # noqa: F401
)
from carapace.display import sanitize_display
from carapace.expand import ExpansionError, expand_heredoc_body, expand_scalar, expand_words
from carapace.history import HistoryStore
from carapace.jobs import (
    Job,
    JobController,
    JobStatus,
    JobTable,
    set_pgid_safe,
)
from carapace.parser import ParseError, parse
from carapace.redirect import RedirectError, SavedFds, apply_redirects
from carapace.tokens import LexerError
from carapace.safe import check_destructive_command, resolve_safe_path
from carapace.variables import ReadonlyVariableError, ShellState

_CHILD_SIGNALS = (
    signal.SIGINT,
    signal.SIGQUIT,
    signal.SIGTSTP,
    signal.SIGTTIN,
    signal.SIGTTOU,
    signal.SIGPIPE,
)


def set_cloexec(fd: int) -> None:
    """Mark a file descriptor close-on-exec so it does not leak to children."""
    os.set_inheritable(fd, False)


def _restore_child_signals() -> None:
    """Restore default signal handlers inside a forked child before exec."""
    for sig in _CHILD_SIGNALS:
        signal.signal(sig, signal.SIG_DFL)


def _is_executable_file(path: str) -> bool:
    """Return True if path exists, is not a directory, and is executable."""
    return os.path.isfile(path) and os.access(path, os.X_OK)


def resolve_executable(
    name: str,
    state: ShellState,
    stderr: TextIO | None = None,
) -> tuple[str | None, int]:
    """Resolve a command name via direct path, command hash, or safe PATH lookup.

    Returns:
        Tuple of (resolved_path_or_none, error_status_if_failed).
    """
    err = stderr if stderr is not None else sys.stderr
    if not name:
        return None, 127

    if "/" in name:
        if not os.path.exists(name):
            print(f"carapace: {sanitize_display(name)}: No such file or directory", file=err)
            return None, 127
        if os.path.isdir(name):
            print(f"carapace: {sanitize_display(name)}: Is a directory", file=err)
            return None, 126
        if not os.access(name, os.X_OK):
            print(f"carapace: {sanitize_display(name)}: Permission denied", file=err)
            return None, 126
        return name, 0

    cached = state.command_hash.get(name)
    if cached is not None and _is_executable_file(cached):
        return cached, 0

    dirs, warnings = resolve_safe_path(state.get("PATH"), safe_mode=state.safe_mode)
    for warn in warnings:
        print(sanitize_display(warn), file=err)

    for directory in dirs:
        candidate = os.path.join(directory, name)
        if _is_executable_file(candidate):
            state.command_hash[name] = candidate
            return candidate, 0

    print(f"carapace: {sanitize_display(name)}: command not found", file=err)
    return None, 127


def spawn_external(
    exe_path: str,
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    cwd: str | None = None,
    pgid: int | None = None,
    set_pgid: bool = False,
) -> int:
    """Fork and execve an external program with an argument list only.

    Returns:
        Child process PID in the parent.
    """
    pid = os.fork()
    if pid == 0:
        try:
            _restore_child_signals()
            if set_pgid:
                target_pgid = os.getpid() if pgid is None else pgid
                set_pgid_safe(0, target_pgid)
            if cwd is not None:
                os.chdir(cwd)
            os.execve(exe_path, list(argv), dict(env))
        except OSError:
            os._exit(126)
    if set_pgid:
        target_pgid = pid if pgid is None else pgid
        set_pgid_safe(pid, target_pgid)
    return pid


def wait_to_exit_code(status: int) -> int:
    """Convert a POSIX waitpid status integer into a shell exit code."""
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def wait_for_child(pid: int) -> int:
    """Wait synchronously for pid and return its shell exit code."""
    while True:
        try:
            _, status = os.waitpid(pid, 0)
            return wait_to_exit_code(status)
        except InterruptedError:
            continue


def reap_children() -> list[tuple[int, int]]:
    """Reap any finished child processes without blocking so no zombies remain."""
    reaped: list[tuple[int, int]] = []
    while True:
        try:
            pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            break
        if pid == 0:
            break
        reaped.append((pid, wait_to_exit_code(status)))
    return reaped


class Executor:
    """Executes parsed Carapace AST nodes against a ShellState."""

    def __init__(
        self,
        state: ShellState | None = None,
        *,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
        job_table: JobTable | None = None,
        job_controller: JobController | None = None,
        history_store: HistoryStore | None = None,
        in_child: bool = False,
    ) -> None:
        """Initialize the executor with a ShellState and I/O streams."""
        self.state = state if state is not None else ShellState()
        self.stdin = stdin if stdin is not None else sys.stdin
        self.stdout = stdout if stdout is not None else sys.stdout
        self.stderr = stderr if stderr is not None else sys.stderr
        self.job_table = job_table if job_table is not None else JobTable()
        self.job_controller = job_controller if job_controller is not None else JobController()
        self.history_store = history_store if history_store is not None else HistoryStore()
        self._in_child = in_child
        self._in_condition = False
        self._errexit_eligible = False
        self._func_depth = 0
        self.max_function_depth = 100
        self._running_traps: set[str] = set()
        self._pending_traps: list[str] = []

    def wait_foreground_job(self, job: Job) -> int:
        """Give terminal to job, wait with WUNTRACED, and reclaim terminal."""
        self.job_controller.give_terminal_to(job.pgid, job.tmodes)
        try:
            while not job.is_completed() and not job.is_stopped():
                try:
                    pid, raw_status = os.waitpid(-job.pgid, os.WUNTRACED)
                except InterruptedError:
                    continue
                except ChildProcessError:
                    for proc in job.processes:
                        if not proc.completed and not proc.stopped:
                            proc.completed = True
                    job.status = JobStatus.DONE
                    break
                self.job_table.mark_process_status(pid, raw_status)
        finally:
            self.job_controller.take_terminal_back(job if job.is_stopped() else None)

        if job.is_stopped():
            job.background = False
            print(f"\n{self.job_table.format_job(job)}", file=self.stderr)
            return job.exit_status()
        status = job.exit_status()
        self.job_table.remove_job(job.job_id)
        return status

    def _noclobber_enabled(self) -> bool:
        """Return True if noclobber is enabled via set -C or safe_mode."""
        return ("C" in self.state.options) or self.state.safe_mode

    def _run_subshell_text(self, cmd_text: str, sub_state: ShellState) -> int:
        """Parse and execute command_text inside a subshell ShellState."""
        try:
            tree = parse(cmd_text)
        except (LexerError, ParseError) as exc:
            print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
            return 2
        if not tree.items:
            return 0
        return Executor(sub_state, stderr=self.stderr).execute(tree)

    def _expand_redirects(self, redirects: list[Redirect]) -> list[Redirect]:
        """Expand redirect target words."""
        expanded: list[Redirect] = []
        for redir in redirects:
            target = (
                redir.target
                if redir.op in ("<<", "<<-")
                else expand_scalar(redir.target, self.state, cmd_runner=self._run_subshell_text)
            )
            heredoc_body = redir.heredoc_body
            if (
                redir.op in ("<<", "<<-")
                and not redir.heredoc_quoted
                and heredoc_body is not None
            ):
                heredoc_body = expand_heredoc_body(
                    heredoc_body,
                    self.state,
                    cmd_runner=self._run_subshell_text,
                )
            expanded.append(
                Redirect(
                    fd=redir.fd,
                    op=redir.op,
                    target=target,
                    line=redir.line,
                    column=redir.column,
                    heredoc_body=heredoc_body,
                    heredoc_quoted=redir.heredoc_quoted,
                )
            )
        return expanded

    def execute_simple_command(self, cmd: SimpleCommand) -> int:
        """Execute a SimpleCommand (assignments, builtin, or external) and update $?."""
        try:
            words, warnings = expand_words(
                cmd.words,
                self.state,
                cmd_runner=self._run_subshell_text,
            )
            for warn in warnings:
                print(warn, file=self.stderr)
            assignments = [
                (a.name, expand_scalar(a.value, self.state, cmd_runner=self._run_subshell_text))
                for a in cmd.assignments
            ]
            redirects = self._expand_redirects(cmd.redirects)
        except ExpansionError as exc:
            print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
            self.state.last_status = 1
            if "u" in self.state.options and "unbound variable" in str(exc) and not self.job_controller.interactive:
                raise ShellExit(1) from None
            return 1

        if not words:
            for name, val in assignments:
                try:
                    self.state.set_var(name, val)
                except ReadonlyVariableError:
                    print(
                        f"carapace: {sanitize_display(name)}: readonly variable",
                        file=self.stderr,
                    )
                    self.state.last_status = 1
                    return 1
            if redirects:
                try:
                    with SavedFds() as saved:
                        apply_redirects(
                            redirects,
                            saved,
                            noclobber=self._noclobber_enabled(),
                            cwd=self.state.cwd,
                        )
                except RedirectError as exc:
                    print(f"carapace: {exc}", file=self.stderr)
                    self.state.last_status = 1
                    return 1
            self.state.last_status = 0
            return 0

        if "x" in self.state.options:
            trace_parts = [f"{name}={val}" for name, val in assignments] + list(words)
            print(f"+ {sanitize_display(' '.join(trace_parts))}", file=self.stderr)

        seen_aliases: set[str] = set()
        while words and words[0] in self.state.aliases and words[0] not in seen_aliases:
            alias_name = words[0]
            seen_aliases.add(alias_name)
            try:
                alias_parts = shlex.split(self.state.aliases[alias_name])
            except ValueError:
                break
            if not alias_parts:
                break
            words = alias_parts + words[1:]

        if self.state.safe_mode:
            reason = check_destructive_command(words)
            if reason is not None:
                self.stderr.write(
                    f"carapace: --safe: confirm {reason} ({sanitize_display(' '.join(words))}) [y/N]: "
                )
                self.stderr.flush()
                reply = self.stdin.readline()
                if reply.strip().lower() not in ("y", "yes"):
                    print("carapace: --safe: aborted destructive command", file=self.stderr)
                    self.state.last_status = 1
                    return 1

        exe_name = words[0]
        builtin_fn = lookup_builtin(exe_name)
        if builtin_fn is not None and is_special_builtin(exe_name):
            return self._invoke_builtin(builtin_fn, words[1:], redirects)

        func_body = self.state.functions.get(exe_name)
        if isinstance(func_body, (Group, Subshell, IfClause, WhileClause, UntilClause, ForClause, CaseClause, SimpleCommand)):
            return self.call_function(exe_name, func_body, words[1:], redirects)

        if builtin_fn is not None:
            return self._invoke_builtin(builtin_fn, words[1:], redirects)

        exe_path, err_status = resolve_executable(exe_name, self.state, stderr=self.stderr)
        if exe_path is None:
            self.state.last_status = err_status
            return err_status

        overrides = dict(assignments)
        env = self.state.export_env(overrides=overrides)
        try:
            with SavedFds() as saved:
                apply_redirects(
                    redirects,
                    saved,
                    noclobber=self._noclobber_enabled(),
                    cwd=self.state.cwd,
                )
                use_jc = self.job_controller.interactive and not self._in_child
                pid = spawn_external(
                    exe_path,
                    words,
                    env,
                    cwd=self.state.cwd,
                    set_pgid=use_jc,
                )
                if use_jc:
                    job = self.job_table.add_job(pid, " ".join(words), [pid], background=False)
                    status = self.wait_foreground_job(job)
                else:
                    status = wait_for_child(pid)
                reap_children()
        except RedirectError as exc:
            print(f"carapace: {exc}", file=self.stderr)
            status = 1
        self.state.last_status = status
        return status

    def execute_subshell(self, node: Subshell) -> int:
        """Execute a Subshell in a forked child process, isolating vars and cwd."""
        use_jc = self.job_controller.interactive and not self._in_child
        pid = os.fork()
        if pid == 0:
            try:
                _restore_child_signals()
                if use_jc:
                    set_pgid_safe(0, os.getpid())
                sub_state = self.state.clone_for_subshell()
                if node.redirects:
                    with SavedFds() as saved:
                        apply_redirects(
                            node.redirects,
                            saved,
                            noclobber=self._noclobber_enabled(),
                            cwd=sub_state.cwd,
                        )
                        sub_exec = Executor(sub_state, stderr=self.stderr, in_child=True)
                        code = sub_exec.execute(node.body)
                else:
                    sub_exec = Executor(sub_state, stderr=self.stderr, in_child=True)
                    code = sub_exec.execute(node.body)
                os._exit(code)
            except RedirectError as exc:
                print(f"carapace: {exc}", file=self.stderr)
                os._exit(1)
            except BaseException:
                os._exit(1)
        if use_jc:
            set_pgid_safe(pid, pid)
            job = self.job_table.add_job(pid, "(subshell)", [pid], background=False)
            status = self.wait_foreground_job(job)
        else:
            status = wait_for_child(pid)
        reap_children()
        self.state.last_status = status
        return status

    def _run_with_redirects(
        self,
        redirects: list[Redirect],
        body: CommandList,
    ) -> int:
        """Execute body with optional compound-command redirections applied."""
        if not redirects:
            return self.execute(body)
        try:
            expanded_redirs = self._expand_redirects(redirects)
            with SavedFds() as saved:
                apply_redirects(
                    expanded_redirs,
                    saved,
                    noclobber=self._noclobber_enabled(),
                    cwd=self.state.cwd,
                )
                return self.execute(body)
        except (RedirectError, ExpansionError) as exc:
            print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
            self.state.last_status = 1
            return 1

    def _eval_condition(self, cond: CommandList) -> int:
        """Evaluate a loop/if condition with errexit temporarily suppressed."""
        prev = self._in_condition
        self._in_condition = True
        try:
            return self.execute(cond)
        finally:
            self._in_condition = prev

    def execute_if(self, node: IfClause) -> int:
        """Execute an IfClause (if/elif/else/fi) and return the taken branch's status."""
        def _run_branches() -> int:
            for cond, body in node.branches:
                if self._eval_condition(cond) == 0:
                    return self.execute(body)
            if node.else_body is not None:
                return self.execute(node.else_body)
            self.state.last_status = 0
            return 0

        if not node.redirects:
            return _run_branches()
        try:
            expanded_redirs = self._expand_redirects(node.redirects)
            with SavedFds() as saved:
                apply_redirects(
                    expanded_redirs,
                    saved,
                    noclobber=self._noclobber_enabled(),
                    cwd=self.state.cwd,
                )
                return _run_branches()
        except (RedirectError, ExpansionError) as exc:
            print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
            self.state.last_status = 1
            return 1

    def _run_loop_with_redirects(
        self,
        redirects: list[Redirect],
        runner: object,
    ) -> int:
        """Apply optional loop redirections around a loop runner callable."""
        if not redirects:
            return runner()  # type: ignore[operator]
        try:
            expanded_redirs = self._expand_redirects(redirects)
            with SavedFds() as saved:
                apply_redirects(
                    expanded_redirs,
                    saved,
                    noclobber=self._noclobber_enabled(),
                    cwd=self.state.cwd,
                )
                return runner()  # type: ignore[operator]
        except (RedirectError, ExpansionError) as exc:
            print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
            self.state.last_status = 1
            return 1

    def execute_while_until(self, node: WhileClause | UntilClause) -> int:
        """Execute a WhileClause (until=False) or UntilClause (until=True)."""
        is_until = isinstance(node, UntilClause)

        def _run() -> int:
            status = 0
            while True:
                cond_status = self._eval_condition(node.condition)
                should_run = (cond_status != 0) if is_until else (cond_status == 0)
                if not should_run:
                    break
                try:
                    status = self.execute(node.body)
                except LoopContinue as cont:
                    if cont.levels > 1:
                        raise LoopContinue(cont.levels - 1) from None
                    status = 0
                    continue
                except LoopBreak as brk:
                    if brk.levels > 1:
                        raise LoopBreak(brk.levels - 1) from None
                    status = 0
                    break
            self.state.last_status = status
            return status

        return self._run_loop_with_redirects(node.redirects, _run)

    def execute_for(self, node: ForClause) -> int:
        """Execute a ForClause (for name [in words...] do body done)."""
        def _run() -> int:
            if node.words is None:
                items = list(self.state.positional)
            else:
                try:
                    items, warns = expand_words(
                        node.words,
                        self.state,
                        cmd_runner=self._run_subshell_text,
                    )
                    for warn in warns:
                        print(warn, file=self.stderr)
                except ExpansionError as exc:
                    print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
                    self.state.last_status = 1
                    return 1

            status = 0
            for val in items:
                self.state.set_var(node.name, val)
                try:
                    status = self.execute(node.body)
                except LoopContinue as cont:
                    if cont.levels > 1:
                        raise LoopContinue(cont.levels - 1) from None
                    status = 0
                    continue
                except LoopBreak as brk:
                    if brk.levels > 1:
                        raise LoopBreak(brk.levels - 1) from None
                    status = 0
                    break
            self.state.last_status = status
            return status

        return self._run_loop_with_redirects(node.redirects, _run)

    def execute_case(self, node: CaseClause) -> int:
        """Execute a CaseClause (case word in ... esac) using fnmatch pattern matching."""
        def _run() -> int:
            try:
                word_val = expand_scalar(
                    node.word,
                    self.state,
                    cmd_runner=self._run_subshell_text,
                )
            except ExpansionError as exc:
                print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
                self.state.last_status = 1
                return 1

            for item in node.items:
                for raw_pat in item.patterns:
                    try:
                        pat_val = expand_scalar(
                            raw_pat,
                            self.state,
                            cmd_runner=self._run_subshell_text,
                        )
                    except ExpansionError as exc:
                        print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
                        self.state.last_status = 1
                        return 1
                    if fnmatch.fnmatchcase(word_val, pat_val):
                        return self.execute(item.body)
            self.state.last_status = 0
            return 0

        return self._run_loop_with_redirects(node.redirects, _run)

    def _invoke_builtin(
        self,
        builtin_fn: object,
        args: Sequence[str],
        redirects: list[Redirect],
    ) -> int:
        """Invoke a builtin with redirections applied."""
        try:
            with SavedFds() as saved:
                apply_redirects(
                    redirects,
                    saved,
                    noclobber=self._noclobber_enabled(),
                    cwd=self.state.cwd,
                )
                ctx = BuiltinContext(
                    state=self.state,
                    stdin=self.stdin,
                    stdout=self.stdout,
                    stderr=self.stderr,
                    executor=self,
                )
                status = builtin_fn(args, ctx)  # type: ignore[operator]
        except RedirectError as exc:
            print(f"carapace: {exc}", file=self.stderr)
            status = 1
        self.state.last_status = status
        return status

    def call_function(
        self,
        name: str,
        body: CommandNode,
        args: Sequence[str],
        redirects: list[Redirect],
    ) -> int:
        """Invoke a shell function with local scoping, positional params, and recursion limit."""
        if self._func_depth >= self.max_function_depth:
            print(
                f"carapace: {sanitize_display(name)}: maximum function recursion depth exceeded",
                file=self.stderr,
            )
            self.state.last_status = 1
            return 1

        old_pos = list(self.state.positional)
        self.state.positional = list(args)
        self.state.push_local_scope()
        self._func_depth += 1
        try:
            if not redirects:
                status = self.execute_node(body)
            else:
                with SavedFds() as saved:
                    apply_redirects(
                        redirects,
                        saved,
                        noclobber=self._noclobber_enabled(),
                        cwd=self.state.cwd,
                    )
                    status = self.execute_node(body)
        except FunctionReturn as ret:
            status = ret.code
        except RedirectError as exc:
            print(f"carapace: {exc}", file=self.stderr)
            status = 1
        finally:
            self._func_depth -= 1
            self.state.pop_local_scope()
            self.state.positional = old_pos
        self.state.last_status = status
        return status

    def execute_node(self, node: CommandNode) -> int:
        """Execute a single AST CommandNode."""
        if isinstance(node, SimpleCommand):
            return self.execute_simple_command(node)
        if isinstance(node, Group):
            return self._run_with_redirects(node.redirects, node.body)
        if isinstance(node, Subshell):
            return self.execute_subshell(node)
        if isinstance(node, IfClause):
            return self.execute_if(node)
        if isinstance(node, (WhileClause, UntilClause)):
            return self.execute_while_until(node)
        if isinstance(node, ForClause):
            return self.execute_for(node)
        if isinstance(node, CaseClause):
            return self.execute_case(node)
        if isinstance(node, FunctionDef):
            self.state.functions[node.name] = node.body
            self.state.last_status = 0
            return 0
        raise NotImplementedError(f"Execution for {type(node).__name__} not yet implemented")

    def _run_pipeline_stage_child(self, node: CommandNode) -> int:
        """Execute a single pipeline stage inside an already-forked child process."""
        if isinstance(node, SimpleCommand) and node.words:
            exe_name = node.words[0]
            if lookup_builtin(exe_name) is None:
                exe_path, err_status = resolve_executable(exe_name, self.state, stderr=self.stderr)
                if exe_path is None:
                    return err_status
                overrides = {a.name: a.value for a in node.assignments}
                env = self.state.export_env(overrides=overrides)
                try:
                    with SavedFds() as saved:
                        apply_redirects(
                            node.redirects,
                            saved,
                            noclobber=self._noclobber_enabled(),
                            cwd=self.state.cwd,
                        )
                        os.chdir(self.state.cwd)
                        os.execve(exe_path, list(node.words), env)
                except (RedirectError, OSError) as exc:
                    print(f"carapace: {sanitize_display(str(exc))}", file=self.stderr)
                    return 126
        sub_exec = Executor(
            self.state.clone_for_subshell(),
            stdin=sys.stdin,
            stdout=sys.stdout,
            stderr=sys.stderr,
        )
        return sub_exec.execute_node(node)

    def execute_pipeline(self, pipe: Pipeline) -> int:
        """Execute a single- or multi-stage Pipeline and apply ! negation if set."""
        if len(pipe.commands) == 1:
            status = self.execute_node(pipe.commands[0])
        else:
            prev_read: int | None = None
            pids: list[int] = []
            pgid: int | None = None
            use_jc = self.job_controller.interactive and not self._in_child
            last_idx = len(pipe.commands) - 1
            for idx, stage in enumerate(pipe.commands):
                next_read: int | None = None
                next_write: int | None = None
                if idx < last_idx:
                    next_read, next_write = os.pipe()
                    set_cloexec(next_read)
                    set_cloexec(next_write)

                pid = os.fork()
                if pid == 0:
                    try:
                        _restore_child_signals()
                        if use_jc:
                            child_pgid = os.getpid() if pgid is None else pgid
                            set_pgid_safe(0, child_pgid)
                        if prev_read is not None:
                            os.dup2(prev_read, 0)
                            os.close(prev_read)
                        if next_write is not None:
                            os.dup2(next_write, 1)
                            os.close(next_write)
                        if next_read is not None:
                            os.close(next_read)
                        os._exit(self._run_pipeline_stage_child(stage))
                    except BaseException:
                        os._exit(1)

                if pgid is None:
                    pgid = pid
                if use_jc:
                    set_pgid_safe(pid, pgid)
                pids.append(pid)
                if prev_read is not None:
                    os.close(prev_read)
                if next_write is not None:
                    os.close(next_write)
                prev_read = next_read

            if use_jc and pgid is not None:
                job = self.job_table.add_job(pgid, "pipeline", pids, background=False)
                self.wait_foreground_job(job)
                statuses = [
                    (
                        os.WEXITSTATUS(p.status)
                        if p.status is not None and os.WIFEXITED(p.status)
                        else (128 + os.WTERMSIG(p.status) if p.status is not None and os.WIFSIGNALED(p.status) else 1)
                    )
                    for p in job.processes
                ]
                if job.is_stopped():
                    statuses = [job.exit_status()]
            else:
                statuses = [wait_for_child(p) for p in pids]
            reap_children()
            if "pipefail" in self.state.options:
                non_zero = [s for s in statuses if s != 0]
                status = non_zero[-1] if non_zero else 0
            else:
                status = statuses[-1] if statuses else 0

        if pipe.negated:
            status = 1 if status == 0 else 0
            self._errexit_eligible = False
        else:
            self._errexit_eligible = True
        self.state.last_status = status
        return status

    def execute_and_or(self, and_or: AndOrList) -> int:
        """Execute an AndOrList with short-circuit && and || semantics."""
        status = self.execute_pipeline(and_or.first)
        if not and_or.rest:
            return status
        last_ran = True
        for op, pipe in and_or.rest:
            if op == "&&" and status != 0:
                last_ran = False
                continue
            if op == "||" and status == 0:
                last_ran = False
                continue
            last_ran = True
            status = self.execute_pipeline(pipe)
        if not last_ran:
            self._errexit_eligible = False
        self.state.last_status = status
        return status

    def _summarize_and_or(self, and_or: AndOrList) -> str:
        """Return a short human-readable summary of an AndOrList for job listings."""
        first_cmd = and_or.first.commands[0] if and_or.first.commands else None
        if isinstance(first_cmd, SimpleCommand) and first_cmd.words:
            summary = " ".join(first_cmd.words)
        elif isinstance(first_cmd, Subshell):
            summary = "(subshell)"
        elif isinstance(first_cmd, Group):
            summary = "{ ...; }"
        else:
            summary = "job"
        if len(and_or.first.commands) > 1 or and_or.rest:
            summary += " ..."
        return summary

    def execute_background(self, and_or: AndOrList) -> int:
        """Launch an AndOrList asynchronously in its own process group and update $!."""
        pid = os.fork()
        if pid == 0:
            try:
                _restore_child_signals()
                set_pgid_safe(0, os.getpid())
                sub_state = self.state.clone_for_subshell()
                sub_exec = Executor(sub_state, stderr=self.stderr, in_child=True)
                os._exit(sub_exec.execute_and_or(and_or))
            except BaseException:
                os._exit(1)

        set_pgid_safe(pid, pid)
        job = self.job_table.add_job(
            pid,
            self._summarize_and_or(and_or),
            [pid],
            background=True,
        )
        self.state.last_bg_pid = pid
        if self.job_controller.interactive:
            print(f"[{job.job_id}] {job.pgid}", file=self.stderr)
        self.state.last_status = 0
        return 0

    def run_trap(self, key: str) -> None:
        """Execute a registered trap action (EXIT, ERR, or signal name), preserving $?."""
        action = self.state.traps.get(key)
        if not action or key in self._running_traps:
            return
        saved_status = self.state.last_status
        self._running_traps.add(key)
        try:
            tree = parse(action)
            if tree.items:
                self.execute(tree)
        except (LexerError, ParseError) as exc:
            print(f"carapace: trap: {sanitize_display(str(exc))}", file=self.stderr)
        finally:
            self._running_traps.discard(key)
            self.state.last_status = saved_status

    def install_signal_trap(self, key: str, action: str) -> None:
        """Register an OS signal handler that queues key for safe trap execution."""
        sig = getattr(signal, f"SIG{key}", None)
        if not isinstance(sig, int):
            return
        if action == "-":
            signal.signal(sig, signal.SIG_DFL)
            return
        if action == "":
            signal.signal(sig, signal.SIG_IGN)
            return

        def _handler(_signum: int, _frame: object) -> None:
            self._pending_traps.append(key)

        signal.signal(sig, _handler)

    def run_pending_traps(self) -> None:
        """Execute any queued signal traps at a safe command boundary."""
        while self._pending_traps:
            key = self._pending_traps.pop(0)
            self.run_trap(key)

    def execute(self, cmd_list: CommandList) -> int:
        """Execute a top-level CommandList and return the final exit status."""
        if "n" in self.state.options and not self.job_controller.interactive:
            return 0
        status = self.state.last_status
        for item in cmd_list.items:
            self.run_pending_traps()
            if item.background:
                status = self.execute_background(item.and_or)
            else:
                self._errexit_eligible = True
                status = self.execute_and_or(item.and_or)
                if (
                    not self._in_condition
                    and self._errexit_eligible
                    and status != 0
                ):
                    if "ERR" in self.state.traps:
                        self.run_trap("ERR")
                    if "e" in self.state.options:
                        raise ShellExit(status)
        self.run_pending_traps()
        return status
