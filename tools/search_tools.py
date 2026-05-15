"""搜索工具：grep、find_files。"""

import os
import re
import fnmatch
from pathlib import Path
from typing import Optional


def grep_search(
    pattern: str,
    path: str = ".",
    glob: Optional[str] = None,
    ignore_case: bool = False,
    *,
    workspace: str,
) -> str:
    """
    Search file contents for a regex pattern.
    Supports glob filtering and case-insensitive mode.
    """
    dirpath = Path(workspace) / path
    if not dirpath.exists():
        return f"Error: path not found: {path}"

    flags = re.IGNORECASE if ignore_case else 0
    try:
        regex = re.compile(pattern, flags)
    except re.error as e:
        return f"Error: invalid regex pattern: {e}"

    results: list[str] = []
    file_count = 0
    match_limit = 50

    for root, dirs, _files in os.walk(dirpath):
        # Skip hidden dirs and common ignores
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", ".git")]
        for fname in sorted(_files):
            if glob and not fnmatch.fnmatch(fname, glob):
                continue
            fpath = os.path.join(root, fname)
            try:
                with open(fpath, encoding="utf-8", errors="replace") as f:
                    for i, line in enumerate(f, 1):
                        if regex.search(line):
                            rel = os.path.relpath(fpath, workspace)
                            results.append(f"{rel}:{i}: {line.rstrip()[:200]}")
                            if len(results) >= match_limit:
                                results.append(f"... ({match_limit} matches reached, truncated)")
                                return "\n".join(results)
            except OSError:
                continue
            file_count += 1

    if not results:
        return f"No matches for '{pattern}' in {file_count} files under {path}"
    return f"{len(results)} matches in {file_count} files:\n" + "\n".join(results)


def find_files(
    pattern: str = "*",
    path: str = ".",
    *,
    workspace: str,
) -> str:
    """Find files matching a glob pattern (case-insensitive on Windows)."""
    dirpath = Path(workspace) / path
    if not dirpath.exists():
        return f"Error: path not found: {path}"

    results: list[str] = []
    limit = 100

    for root, dirs, _files in os.walk(dirpath):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", ".git")]
        for fname in sorted(_files):
            if fnmatch.fnmatch(fname.lower(), pattern.lower()):
                rel = os.path.relpath(os.path.join(root, fname), workspace)
                results.append(rel)
                if len(results) >= limit:
                    results.append(f"... ({limit} results reached, truncated)")
                    return f"Found {len(results)} files matching '{pattern}':\n" + "\n".join(results)

    return f"Found {len(results)} files matching '{pattern}':\n" + "\n".join(results)
