"""Sandboxed test execution harness for Carapace."""

from __future__ import annotations

import os
import resource
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = PROJECT_ROOT / "src"
MINIMAL_PATH = "/usr/bin:/bin"
DEFAULT_UMASK = 0o077
DEFAULT_TIMEOUT = 5.0
DEFAULT_MAX_PROCS = 32


def _apply_child_limits(max_procs: int, cpu_seconds: int, umask_val: int) -> None:
    """Apply restrictive umask and resource limits inside a child process."""
    os.umask(umask_val)
    if sys.platform != "darwin" and hasattr(resource, "RLIMIT_NPROC"):
        soft, hard = resource.getrlimit(resource.RLIMIT_NPROC)
        target = min(max_procs, hard) if hard != resource.RLIM_INFINITY else max_procs
        if soft == resource.RLIM_INFINITY or target < soft:
            try:
                resource.setrlimit(resource.RLIMIT_NPROC, (target, hard))
            except (ValueError, OSError):
                pass
    if hasattr(resource, "RLIMIT_CPU"):
        soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
        target = min(cpu_seconds, hard) if hard != resource.RLIM_INFINITY else cpu_seconds
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (target, hard))
        except (ValueError, OSError):
            pass


class Sandbox:
    """Isolated temporary directory and environment for running Carapace tests."""

    def __init__(
        self,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        max_procs: int = DEFAULT_MAX_PROCS,
        umask_val: int = DEFAULT_UMASK,
    ) -> None:
        """Initialize sandbox configuration."""
        self.timeout = timeout
        self.max_procs = max_procs
        self.umask_val = umask_val
        self._tmpdir: tempfile.TemporaryDirectory[str] | None = None
        self.root: Path = Path()
        self.home: Path = Path()
        self.work: Path = Path()
        self._prev_umask: int | None = None

    def __enter__(self) -> Sandbox:
        """Create temporary sandbox directories and apply restrictive umask."""
        self._tmpdir = tempfile.TemporaryDirectory(prefix="carapace-sandbox-")
        self.root = Path(self._tmpdir.name).resolve()
        self.home = self.root / "home"
        self.work = self.root / "work"
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.work.mkdir(mode=0o755, parents=True, exist_ok=True)
        self._prev_umask = os.umask(self.umask_val)
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """Restore umask and remove the temporary sandbox directory."""
        if self._prev_umask is not None:
            os.umask(self._prev_umask)
            self._prev_umask = None
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
            self._tmpdir = None

    @property
    def env(self) -> dict[str, str]:
        """Return a minimal, sanitized environment for sandboxed processes."""
        return {
            "HOME": str(self.home),
            "PATH": MINIMAL_PATH,
            "TERM": "dumb",
            "LANG": "C",
            "LC_ALL": "C",
        }

    def resolve_inside(self, relative_path: str | Path) -> Path:
        """Resolve a relative path and verify it stays inside the sandbox root."""
        candidate = (self.work / relative_path).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ValueError(f"Path escapes sandbox: {relative_path}")
        return candidate

    def run_command(
        self,
        args: Sequence[str],
        *,
        stdin_data: str = "",
        timeout: float | None = None,
        cwd: Path | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Execute an argument list inside the sandbox with resource limits."""
        target_cwd = (cwd or self.work).resolve()
        if target_cwd != self.root and self.root not in target_cwd.parents:
            raise ValueError(f"Working directory escapes sandbox: {target_cwd}")

        env = self.env
        if extra_env:
            env.update(extra_env)

        effective_timeout = timeout if timeout is not None else self.timeout
        cpu_limit = max(1, int(effective_timeout) + 1)

        return subprocess.run(
            list(args),
            input=stdin_data,
            text=True,
            capture_output=True,
            cwd=str(target_cwd),
            env=env,
            timeout=effective_timeout,
            shell=False,
            preexec_fn=lambda: _apply_child_limits(self.max_procs, cpu_limit, self.umask_val),
            check=False,
        )

    def run_carapace(
        self,
        args: Sequence[str] = (),
        *,
        stdin_data: str = "",
        timeout: float | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Run the Carapace module inside the sandbox."""
        return self.run_command(
            [sys.executable, "-m", "carapace", *args],
            stdin_data=stdin_data,
            timeout=timeout,
            extra_env={"PYTHONPATH": str(SRC_ROOT)},
        )
