"""Workspace-scoped tools the agents can call."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from agents import function_tool

MAX_READ_CHARS = 50_000
MAX_WRITE_BYTES = 1_000_000
PYTHON_TIMEOUT_SECONDS = 90
TEXT_SUFFIXES = {
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".py",
    ".html",
    ".css",
    ".js",
    ".svg",
}


class WorkspaceError(ValueError):
    """Raised when a tool path is missing or leaves the workspace."""


@dataclass
class Workspace:
    """A folder the agents may read, write, and run Python in."""

    root: Path

    def __post_init__(self) -> None:
        self.root = self.root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative_path: str) -> Path:
        raw = (relative_path or "").strip()
        if not raw:
            raise WorkspaceError("Path is empty.")
        if Path(raw).is_absolute() or raw.startswith("~"):
            raise WorkspaceError("Use a path relative to the workspace.")
        candidate = (self.root / raw).resolve()
        if not candidate.is_relative_to(self.root):
            raise WorkspaceError("Path escapes the workspace.")
        return candidate

    def list_entries(self) -> list[str]:
        entries: list[str] = []
        for path in sorted(self.root.rglob("*")):
            if path.is_file():
                rel = path.relative_to(self.root).as_posix()
                entries.append(f"{rel} ({path.stat().st_size} bytes)")
        return entries

    def snapshot(self) -> str:
        entries = self.list_entries()
        if not entries:
            return "(workspace is empty)"
        return "\n".join(entries)

    def read_text(self, relative_path: str) -> str:
        target = self.resolve(relative_path)
        if not target.exists() or not target.is_file():
            raise WorkspaceError(f"File not found: {relative_path}")
        if target.suffix.lower() not in TEXT_SUFFIXES:
            return f"[binary file: {relative_path}, {target.stat().st_size} bytes]"
        text = target.read_text(encoding="utf-8", errors="replace")
        if len(text) > MAX_READ_CHARS:
            return text[:MAX_READ_CHARS] + "\n...[truncated]"
        return text

    def write_text(self, relative_path: str, content: str) -> str:
        target = self.resolve(relative_path)
        data = content.encode("utf-8")
        if len(data) > MAX_WRITE_BYTES:
            raise WorkspaceError("File is too large to write.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {relative_path} ({len(data)} bytes)."

    def run_python(self, code: str) -> str:
        env = os.environ.copy()
        env["MPLBACKEND"] = "Agg"
        for key in ("DEEPSEEK_API_KEY", "OPENAI_API_KEY"):
            env.pop(key, None)
        completed = subprocess.run(
            [sys.executable, "-c", code],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=PYTHON_TIMEOUT_SECONDS,
            env=env,
        )
        parts = [
            f"exit_code={completed.returncode}",
            "stdout:",
            completed.stdout or "(empty)",
            "stderr:",
            completed.stderr or "(empty)",
        ]
        return "\n".join(parts)


def build_tools(workspace: Workspace) -> tuple[list, list]:
    """Worker gets all four tools. Reviewer can only inspect."""

    @function_tool
    def list_files() -> str:
        """List every file currently in the workspace, with sizes."""
        return workspace.snapshot()

    @function_tool
    def read_file(path: str) -> str:
        """Read a workspace file. Images and other binaries return size only."""
        return workspace.read_text(path)

    @function_tool
    def write_file(path: str, content: str) -> str:
        """Write text to a workspace file. Creates parent folders if needed."""
        return workspace.write_text(path, content)

    @function_tool
    def run_python(code: str) -> str:
        """Run Python in the workspace folder and return stdout/stderr.

        Use this for analysis, calculations, and creating charts. The working
        directory is the workspace. Do not access files outside it.
        """
        return workspace.run_python(code)

    worker_tools = [list_files, read_file, write_file, run_python]
    reviewer_tools = [list_files, read_file]
    return worker_tools, reviewer_tools
