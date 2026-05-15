"""文件读写工具。"""

import os
import re
from pathlib import Path
from typing import Optional


def _resolve_path(filepath: str, workspace: str) -> str:
    """Resolve a path safely within the workspace."""
    p = Path(filepath)
    if not p.is_absolute():
        p = Path(workspace) / p
    resolved = p.resolve()
    ws = Path(workspace).resolve()
    if not str(resolved).startswith(str(ws)):
        raise ValueError(f"Path escape denied: {resolved} is outside workspace {ws}")
    return str(resolved)


def read_file(
    filepath: str,
    offset: Optional[int] = None,
    limit: Optional[int] = None,
    *,
    workspace: str,
) -> str:
    """
    Read a file's contents. Optionally specify offset (start line, 1-indexed)
    and limit (max lines). Modeled after OpenClaw's read tool.
    """
    path = _resolve_path(filepath, workspace)
    if not os.path.isfile(path):
        return f"Error: file not found: {filepath}"
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        return f"Error reading {filepath}: {e}"

    total = len(lines)
    if offset is not None and limit is not None:
        start = max(0, offset - 1)
        end = min(total, start + limit)
        lines = lines[start:end]
        header = f"{filepath} (lines {start + 1}-{end}/{total}):\n"
    elif offset is not None:
        start = max(0, offset - 1)
        lines = lines[start:]
        header = f"{filepath} (from line {start + 1}/{total}):\n"
    elif limit is not None:
        lines = lines[:limit]
        header = f"{filepath} (first {min(limit, total)}/{total} lines):\n"
    else:
        header = f"{filepath} ({total} lines):\n"

    content = "".join(lines)
    if not content.endswith("\n"):
        content += "\n"
    return header + content


def write_file(filepath: str, content: str, *, workspace: str) -> str:
    """Create or overwrite a file."""
    path = _resolve_path(filepath, workspace)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        size = os.path.getsize(path)
        return f"OK: wrote {filepath} ({size} bytes, {content.count(chr(10))} lines)"
    except OSError as e:
        return f"Error writing {filepath}: {e}"


def edit_file(filepath: str, old_string: str, new_string: str, *, workspace: str) -> str:
    """Replace old_string with new_string in a file. Fails if old_string is not unique."""
    path = _resolve_path(filepath, workspace)
    if not os.path.isfile(path):
        return f"Error: file not found: {filepath}"
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            original = f.read()
    except OSError as e:
        return f"Error reading {filepath}: {e}"

    count = original.count(old_string)
    if count == 0:
        return f"Error: old_string not found in {filepath}. No changes made."
    if count > 1:
        return (
            f"Error: old_string appears {count} times in {filepath}. "
            f"Provide more surrounding context to make it unique."
        )

    updated = original.replace(old_string, new_string)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(updated)
        return f"OK: replaced 1 occurrence in {filepath}"
    except OSError as e:
        return f"Error writing {filepath}: {e}"


def list_files(directory: str = ".", *, workspace: str) -> str:
    """List files in a directory (non-recursive)."""
    path = _resolve_path(directory, workspace)
    if not os.path.isdir(path):
        return f"Error: not a directory: {directory}"
    try:
        entries = sorted(os.listdir(path))
    except OSError as e:
        return f"Error listing {directory}: {e}"

    lines = [f"{directory} ({len(entries)} entries):"]
    for name in entries:
        full = os.path.join(path, name)
        tag = "/" if os.path.isdir(full) else ""
        lines.append(f"  {name}{tag}")
    return "\n".join(lines)
