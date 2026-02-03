"""Extended sandbox with process management capabilities."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Literal

from python_bash_tool.sandbox.local_subprocess import LocalSubprocessSandbox
from python_bash_tool.sandbox.process_registry import ProcessRegistry
from python_bash_tool.types import (
    CommandResult,
    ProcessInfo,
    ProcessLogInfo,
    ProcessSandbox,
    ProcessStatus,
    WriteFileSpec,
)


class LocalProcessSandbox(LocalSubprocessSandbox, ProcessSandbox):
    """Local sandbox with process management capabilities.

    Extends LocalSubprocessSandbox with support for long-running processes
    that can be started, monitored, stopped, and resumed.
    """

    def __init__(
        self,
        workspace_dir: str | None = None,
        max_processes: int = 10,
    ) -> None:
        """Initialize the process sandbox.

        Args:
            workspace_dir: Custom workspace directory.
            max_processes: Maximum number of concurrent processes.
        """
        super().__init__(workspace_dir)
        self.max_processes = max_processes
        logs_dir = self.workspace / ".bash_tool" / "logs"
        self._registry = ProcessRegistry(logs_dir)

    async def execute_command(self, command: str, cwd: str | None = None) -> CommandResult:
        """Execute a command in the sandbox."""
        return await super().execute_command(command, cwd)

    async def read_file(self, path: str) -> str:
        """Read a file from the sandbox."""
        return await super().read_file(path)

    async def write_files(self, files: list[WriteFileSpec]) -> None:
        """Write files to the sandbox."""
        await super().write_files(files)

    async def start_process(
        self,
        command: str,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> str:
        """Start a long-running process.

        Args:
            command: The command to execute.
            cwd: Working directory relative to workspace root.
            env: Environment variables.

        Returns:
            process_id: Unique identifier for the process.

        Raises:
            RuntimeError: If max processes limit reached.
        """
        # Check process limit
        running = await self.list_processes(state="running")
        if len(running) >= self.max_processes:
            sample = running[:5]
            running_list = ", ".join([p.process_id for p in sample])
            if len(running) > 5:
                running_list += f" and {len(running) - 5} more"
            raise RuntimeError(
                f"Too many running processes (limit: {self.max_processes}). "
                f"Stop one first. Currently running: {running_list}. "
                "Use process_list to inspect and process_stop to terminate."
            )

        working_dir = str(self.workspace)
        if cwd:
            working_dir = str(self.workspace / cwd)

        process_id = self._registry.start_process(
            command=command,
            cwd=working_dir,
            env=env,
        )
        return process_id

    async def attach_process(self, process_id: str) -> ProcessInfo:
        """Attach to an existing process."""
        return self._registry.attach_process(process_id)

    async def get_process_status(self, process_id: str) -> ProcessStatus:
        """Get the status of a process."""
        return self._registry.get_process_status(process_id)

    async def stop_process(self, process_id: str, signal: str = "TERM") -> None:
        """Stop a running process."""
        self._registry.stop_process(process_id, signal)

    async def list_processes(
        self,
        state: Literal["running", "all"] = "all",
    ) -> list[ProcessInfo]:
        """List processes managed by this sandbox."""
        return self._registry.list_processes(state)

    async def get_process_logs_info(self, process_id: str) -> ProcessLogInfo:
        """Get log file paths for a process."""
        return self._registry.get_process_logs_info(process_id)
