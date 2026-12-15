"""File & folder management and safety-guarded shell command execution."""

from __future__ import annotations

import platform
import re
import subprocess
from pathlib import Path
from typing import Any

IS_WINDOWS = platform.system().lower() == "windows"

# Block obviously destructive shell commands
BLOCKED_PATTERNS = [
    r"\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+/(?:\s|$|\*)",
    r"\brm\s+-[a-z]*f[a-z]*r[a-z]*\s+/(?:\s|$|\*)",
    r"\bformat\s+[a-z]:",
    r"\bdel\s+/[fqs]+\s+[a-z]:\\",
    r"\bremove-item\b.*-recurse.*-force\s+[a-z]:\\",
    r"\bshutdown\b",
    r"\brestart-computer\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
]


def _resolve_path(raw_path: str) -> Path:
    expanded = Path(raw_path).expanduser()
    if not expanded.is_absolute():
        return (Path.home() / expanded).resolve()
    return expanded.resolve()


def list_directory(path: str = "~") -> dict[str, Any]:
    """List files and subdirectories in a folder."""
    target = _resolve_path(path)
    if not target.exists():
        return {"ok": False, "error": f"Path does not exist: {target}"}
    if not target.is_dir():
        return {"ok": False, "error": f"Not a directory: {target}"}

    items = []
    for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:60]:
        items.append(
            {
                "name": entry.name,
                "type": "dir" if entry.is_dir() else "file",
                "size_bytes": entry.stat().st_size if entry.is_file() else None,
            }
        )
    return {"ok": True, "path": str(target), "count": len(items), "items": items}


def create_folder(path: str) -> dict[str, Any]:
    """Create a folder (including parent directories if needed)."""
    target = _resolve_path(path)
    target.mkdir(parents=True, exist_ok=True)
    return {"ok": True, "path": str(target)}


def create_file(path: str, content: str = "") -> dict[str, Any]:
    """Create or overwrite a text file with content."""
    target = _resolve_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(target), "bytes_written": len(content.encode("utf-8"))}


def read_file(path: str, max_chars: int = 4000) -> dict[str, Any]:
    """Read text from a file (truncated to max_chars)."""
    target = _resolve_path(path)
    if not target.exists() or not target.is_file():
        return {"ok": False, "error": f"File not found: {target}"}
    text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > max_chars
    return {
        "ok": True,
        "path": str(target),
        "content": text[:max_chars],
        "truncated": truncated,
    }


def search_files(directory: str = "~", pattern: str = "*") -> dict[str, Any]:
    """Search for files matching a glob pattern inside a directory."""
    root = _resolve_path(directory)
    if not root.exists() or not root.is_dir():
        return {"ok": False, "error": f"Directory not found: {root}"}

    matches: list[str] = []
    for match in root.rglob(pattern):
        matches.append(str(match))
        if len(matches) >= 30:
            break
    return {"ok": True, "directory": str(root), "pattern": pattern, "matches": matches}


def run_shell_command(command: str, timeout_seconds: int = 15) -> dict[str, Any]:
    """Run a PowerShell (Windows) or bash (Linux/macOS) command with destructive-command guards."""
    cleaned = command.strip()
    if not cleaned:
        return {"ok": False, "error": "Empty command."}

    lower = cleaned.lower()
    for pat in BLOCKED_PATTERNS:
        if re.search(pat, lower):
            return {
                "ok": False,
                "blocked": True,
                "error": "Blocked potentially destructive command for safety.",
            }

    try:
        if IS_WINDOWS:
            args = ["powershell", "-NoProfile", "-Command", cleaned]
        else:
            args = ["bash", "-lc", cleaned]

        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=max(1, min(30, timeout_seconds)),
        )
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout[:3000].strip(),
            "stderr": proc.stderr[:1500].strip(),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Command timed out after {timeout_seconds}s."}
    except Exception as exc:
        return {"ok": False, "error": f"Command failed: {exc}"}
