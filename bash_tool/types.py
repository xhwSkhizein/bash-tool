"""Type definitions for BashTool."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Literal, Protocol


@dataclass
class CommandResult:
    """Result of a command execution."""

    stdout: str
    stderr: str
    exit_code: int


@dataclass
class WriteFileSpec:
    """Specification for writing a file."""

    path: str
    content: str | bytes


class Sandbox(Protocol):
    """Abstract protocol for sandbox implementations."""

    async def execute_command(self, command: str, cwd: str | None = None, timeout: float | None = None) -> CommandResult:
        """Execute a command in the sandbox.

        Args:
            command: The command to execute.
            cwd: Working directory for the command (relative to sandbox root).
            timeout: Maximum execution time in seconds. None for no timeout.

        Returns:
            CommandResult with stdout, stderr, and exit code.

        Raises:
            TimeoutError: If command execution exceeds timeout.
        """
        ...

    async def read_file(self, path: str) -> str:
        """Read a file from the sandbox.

        Args:
            path: Relative path to the file within the sandbox.

        Returns:
            File content as string.
        """
        ...

    async def write_files(self, files: list[WriteFileSpec]) -> None:
        """Write multiple files to the sandbox.

        Args:
            files: List of file specifications to write.
        """
        ...


@dataclass
class ProcessInfo:
    """Information about a running or completed process."""

    process_id: str
    state: Literal["running", "exited", "unknown"]
    command: str
    started_at: str | None = None
    exit_code: int | None = None


@dataclass
class ProcessStatus:
    """Status of a process."""

    state: Literal["running", "exited", "unknown"]
    exit_code: int | None = None
    started_at: str | None = None


@dataclass
class ProcessLogInfo:
    """Log file paths for a process."""

    stdout_path: str
    stderr_path: str
    combined_path: str


class ProcessSandbox(Sandbox, Protocol):
    """Extended sandbox protocol with process management capabilities."""

    async def start_process(
        self,
        command: str,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> str:
        """Start a long-running process.

        Args:
            command: The command to execute.
            cwd: Working directory for the process.
            env: Environment variables for the process.

        Returns:
            process_id: Unique identifier for the process.
        """
        ...

    async def attach_process(self, process_id: str) -> ProcessInfo:
        """Attach to an existing process.

        Args:
            process_id: The process ID to attach to.

        Returns:
            ProcessInfo with process metadata.
        """
        ...

    async def get_process_status(self, process_id: str) -> ProcessStatus:
        """Get the status of a process.

        Args:
            process_id: The process ID to query.

        Returns:
            ProcessStatus with current state.
        """
        ...

    async def stop_process(self, process_id: str, signal: str = "TERM") -> None:
        """Stop a running process.

        Args:
            process_id: The process ID to stop.
            signal: Signal to send (e.g., "TERM", "KILL").
        """
        ...

    async def list_processes(
        self,
        state: Literal["running", "all"] = "all",
    ) -> list[ProcessInfo]:
        """List processes managed by this sandbox.

        Args:
            state: Filter by process state.

        Returns:
            List of ProcessInfo objects.
        """
        ...

    async def get_process_logs_info(self, process_id: str) -> ProcessLogInfo:
        """Get log file paths for a process.

        Args:
            process_id: The process ID to query.

        Returns:
            ProcessLogInfo with log file paths.
        """
        ...


@dataclass
class BeforeBashCallInput:
    """Input for on_before_bash_call callback."""

    command: str


@dataclass
class BeforeBashCallOutput:
    """Output from on_before_bash_call callback."""

    command: str


@dataclass
class AfterBashCallInput:
    """Input for on_after_bash_call callback."""

    command: str
    result: CommandResult


@dataclass
class AfterBashCallOutput:
    """Output from on_after_bash_call callback."""

    result: CommandResult


@dataclass
class PromptOptions:
    """Options for customizing tool prompt generation."""

    tool_prompt: str | None = None


@dataclass
class UploadDirectorySpec:
    """Specification for uploading a directory."""

    source: str
    include: str = "**/*"


@dataclass
class CreateBashToolkitOptions:
    """Options for creating a BashToolkit."""

    destination: str | None = None
    files: dict[str, str] | None = None
    upload_directory: UploadDirectorySpec | None = None
    sandbox: Sandbox | None = None
    extra_instructions: str | None = None
    prompt_options: PromptOptions | None = None
    on_before_bash_call: Callable[[BeforeBashCallInput], BeforeBashCallOutput | None] | None = None
    on_after_bash_call: Callable[[AfterBashCallInput], AfterBashCallOutput | None] | None = None
    max_output_length: int = 30000
    max_files: int = 1000
    max_processes: int = 10


class BashToolkit:
    """Container for bash tools and sandbox."""

    def __init__(
        self,
        tools: dict[str, Any],
        sandbox: Sandbox,
    ) -> None:
        self.tools = tools
        self.sandbox = sandbox

    def __getitem__(self, key: str) -> Any:
        """Allow dict-like access to tools."""
        return self.tools[key]
