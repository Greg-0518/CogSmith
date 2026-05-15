"""Shell 执行工具。"""

import subprocess
import os
from typing import Optional


def exec_shell(
    command: str,
    cwd: Optional[str] = None,
    timeout_sec: int = 60,
    *,
    workspace: str,
) -> str:
    """
    Run a shell command. Uses bash on Unix, cmd on Windows.
    Command runs inside the workspace directory by default.
    """
    workdir = cwd or workspace
    if not os.path.isdir(workdir):
        return f"Error: working directory not found: {workdir}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=workdir,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {timeout_sec}s"
    except OSError as e:
        return f"Error executing command: {e}"

    out = result.stdout.strip()
    err = result.stderr.strip()
    parts = [f"exit code: {result.returncode}"]
    if out:
        parts.append(f"stdout:\n{out[:4000]}")
    if err:
        parts.append(f"stderr:\n{err[:2000]}")
    return "\n".join(parts)
