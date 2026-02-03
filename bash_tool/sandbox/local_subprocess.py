"""Local subprocess sandbox implementation."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from pathlib import Path

from bash_tool.types import CommandResult, Sandbox, WriteFileSpec


class LocalSubprocessSandbox(Sandbox):
    """Default sandbox implementation using local subprocess.

    Creates a temporary workspace directory and executes commands within it.
    Note: This provides minimal isolation. For strong isolation, use DockerSandbox.
    """

    def __init__(self, workspace_dir: str | None = None) -> None:
        """Initialize the sandbox.

        Args:
            workspace_dir: Custom workspace directory. If None, creates a temp directory.
        """
        self._temp_dir: tempfile.TemporaryDirectory | None = None
        if workspace_dir:
            self.workspace = Path(workspace_dir).resolve()
            self.workspace.mkdir(parents=True, exist_ok=True)
        else:
            self._temp_dir = tempfile.TemporaryDirectory(prefix="bash_tool_")
            # Resolve the temp directory path (handles macOS /private prefix)
            self.workspace = Path(self._temp_dir.name).resolve()

    @property
    def workspace_path(self) -> Path:
        """Get the workspace directory path."""
        return self.workspace

    async def execute_command(
        self,
        command: str,
        cwd: str | None = None,
        timeout: float | None = None,
    ) -> CommandResult:
        """Execute a command in the sandbox workspace.

        Args:
            command: The shell command to execute.
            cwd: Working directory relative to workspace root.
            timeout: Maximum execution time in seconds. None for no timeout.

        Returns:
            CommandResult with stdout, stderr, and exit code.

        Raises:
            TimeoutError: If command execution exceeds timeout.
        """
        working_dir = self.workspace
        if cwd:
            working_dir = self.workspace / cwd

        working_dir = working_dir.resolve()

        # Security: Ensure cwd is within workspace
        try:
            working_dir.relative_to(self.workspace)
        except ValueError:
            working_dir = self.workspace

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(working_dir),
            )

            # Wait for process with optional timeout
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                # Kill the process if it times out
                process.kill()
                try:
                    await asyncio.wait_for(process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    pass  # Process didn't terminate, force kill already sent
                raise TimeoutError(f"Command timed out after {timeout} seconds: {command}")

            return CommandResult(
                stdout=stdout_bytes.decode("utf-8", errors="replace"),
                stderr=stderr_bytes.decode("utf-8", errors="replace"),
                exit_code=process.returncode or 0,
            )
        except TimeoutError:
            raise
        except Exception as e:
            return CommandResult(
                stdout="",
                stderr=f"Failed to execute command: {e}",
                exit_code=1,
            )

    async def read_file(self, path: str) -> str:
        """Read a file from the sandbox.

        Args:
            path: Relative path to the file within the workspace.

        Returns:
            File content as string.

        Raises:
            FileNotFoundError: If file doesn't exist.
            ValueError: If path attempts to escape workspace.
        """
        file_path = self._resolve_path(path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        if not file_path.is_file():
            raise IsADirectoryError(f"Path is a directory: {path}")

        return file_path.read_text(encoding="utf-8")

    async def write_files(self, files: list[WriteFileSpec]) -> None:
        """Write multiple files to the sandbox.

        Args:
            files: List of file specifications to write.
        """
        for spec in files:
            file_path = self._resolve_path(spec.path)

            # Ensure parent directory exists
            file_path.parent.mkdir(parents=True, exist_ok=True)

            if isinstance(spec.content, str):
                file_path.write_text(spec.content, encoding="utf-8")
            else:
                file_path.write_bytes(spec.content)

    def _resolve_path(self, path: str) -> Path:
        """Resolve a path relative to workspace, preventing escape.

        Args:
            path: The path to resolve.

        Returns:
            Resolved Path within workspace.

        Raises:
            ValueError: If path attempts to escape workspace.
        """
        # Normalize the path
        if path.startswith("/"):
            # Absolute path - treat as relative to workspace for security
            path = path.lstrip("/")

        target = (self.workspace / path).resolve()

        # Security check: ensure path is within workspace
        try:
            target.relative_to(self.workspace)
        except ValueError:
            raise ValueError(f"Path escapes workspace: {path}")

        return target

    async def cleanup(self) -> None:
        """Clean up the sandbox workspace."""
        if self._temp_dir:
            self._temp_dir.cleanup()
            self._temp_dir = None

    def __del__(self) -> None:
        """Destructor to ensure cleanup."""
        if self._temp_dir:
            self._temp_dir.cleanup()
