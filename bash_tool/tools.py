"""Tool implementations for bash, read_file, write_file."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Awaitable, Callable

if TYPE_CHECKING:
    from python_bash_tool.types import (
        AfterBashCallInput,
        AfterBashCallOutput,
        BeforeBashCallInput,
        BeforeBashCallOutput,
        CommandResult,
        Sandbox,
    )


@dataclass
class BashToolConfig:
    """Configuration for bash tool."""

    sandbox: Sandbox
    cwd: str
    files: list[str]
    tool_prompt: str = ""
    extra_instructions: str | None = None
    on_before_bash_call: Callable[[BeforeBashCallInput], BeforeBashCallOutput | None] | None = None
    on_after_bash_call: Callable[[AfterBashCallInput], AfterBashCallOutput | None] | None = None
    max_output_length: int = 30000


def truncate_output(output: str, max_length: int, stream_name: str) -> str:
    """Truncate output if it exceeds max_length.

    Args:
        output: The output string to truncate.
        max_length: Maximum allowed length.
        stream_name: Name of the stream (stdout/stderr) for the message.

    Returns:
        Truncated output with message if truncated.
    """
    if len(output) <= max_length:
        return output

    truncated_len = len(output) - max_length
    return (
        output[:max_length]
        + f"\n[{stream_name} truncated: {truncated_len} characters removed]"
    )


class BashTool:
    """Bash execution tool."""

    def __init__(self, config: BashToolConfig) -> None:
        self.config = config

    @property
    def name(self) -> str:
        return "bash"

    @property
    def description(self) -> str:
        lines = [
            "Execute bash commands in a sandboxed environment.",
            "The command runs in a workspace directory where you can also read/write files.",
            "",
        ]

        if self.config.tool_prompt:
            lines.append(self.config.tool_prompt)
            lines.append("")

        if self.config.files:
            lines.append(f"Current workspace has {len(self.config.files)} files.")
            lines.append("")

        if self.config.extra_instructions:
            lines.append(self.config.extra_instructions)

        return "\n".join(lines)

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The bash command to execute",
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory relative to workspace root (optional)",
                },
            },
            "required": ["command"],
        }

    async def execute(self, command: str, cwd: str | None = None) -> CommandResult:
        """Execute a bash command.

        Args:
            command: The command to execute.
            cwd: Working directory (relative to workspace).

        Returns:
            CommandResult with stdout, stderr, and exit code.
        """
        # Apply before hook
        if self.config.on_before_bash_call:
            from python_bash_tool.types import BeforeBashCallInput, BeforeBashCallOutput

            input_data = BeforeBashCallInput(command=command)
            output = self.config.on_before_bash_call(input_data)
            if output:
                command = output.command

        # Execute command
        working_dir = cwd or self.config.cwd
        result = await self.config.sandbox.execute_command(command, cwd=working_dir)

        # Apply after hook
        if self.config.on_after_bash_call:
            from python_bash_tool.types import AfterBashCallInput, AfterBashCallOutput

            input_data = AfterBashCallInput(command=command, result=result)
            output = self.config.on_after_bash_call(input_data)
            if output:
                result = output.result

        # Truncate output
        result.stdout = truncate_output(
            result.stdout, self.config.max_output_length, "stdout"
        )
        result.stderr = truncate_output(
            result.stderr, self.config.max_output_length, "stderr"
        )

        return result

    def to_function_def(self) -> dict[str, Any]:
        """Convert to function definition format for LLM frameworks."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ReadFileTool:
    """Read file tool."""

    def __init__(self, sandbox: Sandbox, cwd: str) -> None:
        self.sandbox = sandbox
        self.cwd = cwd

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read a file from the workspace. Returns the file content as string."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file (relative to workspace root)",
                },
            },
            "required": ["path"],
        }

    async def execute(self, path: str) -> str:
        """Read a file.

        Args:
            path: Path to the file (relative to workspace root).

        Returns:
            File content.
        """
        # Pass relative path - sandbox will resolve against its workspace
        return await self.sandbox.read_file(path)

    def to_function_def(self) -> dict[str, Any]:
        """Convert to function definition format for LLM frameworks."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class WriteFileTool:
    """Write file tool."""

    def __init__(self, sandbox: Sandbox, cwd: str) -> None:
        self.sandbox = sandbox
        self.cwd = cwd

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Write content to a file in the workspace. Creates parent directories if needed."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file (relative to workspace root)",
                },
                "content": {
                    "type": "string",
                    "description": "Content to write to the file",
                },
            },
            "required": ["path", "content"],
        }

    async def execute(self, path: str, content: str) -> dict[str, str]:
        """Write a file.

        Args:
            path: Path to the file (relative to workspace root).
            content: Content to write.

        Returns:
            Status message.
        """
        from python_bash_tool.types import WriteFileSpec

        # Pass relative path - sandbox will resolve against its workspace
        await self.sandbox.write_files([WriteFileSpec(path=path, content=content)])
        return {"status": "success", "path": path}

    def to_function_def(self) -> dict[str, Any]:
        """Convert to function definition format for LLM frameworks."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }
