"""Process management tools for long-running tasks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from python_bash_tool.types import ProcessSandbox


@dataclass
class ProcessToolConfig:
    """Configuration for process tools."""

    sandbox: ProcessSandbox
    max_processes: int = 10


class ProcessStartTool:
    """Tool to start a long-running process."""

    def __init__(self, config: ProcessToolConfig) -> None:
        self.config = config

    @property
    def name(self) -> str:
        return "process_start"

    @property
    def description(self) -> str:
        return (
            "Start a long-running background process and return a process_id. "
            "Use process_status to check state, process_logs to view output, "
            "and process_stop to terminate. "
            f"Maximum {self.config.max_processes} concurrent processes allowed."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The command to execute",
                },
                "cwd": {
                    "type": "string",
                    "description": "Working directory relative to workspace (optional)",
                },
            },
            "required": ["command"],
        }

    async def execute(self, command: str, cwd: str | None = None) -> dict[str, Any]:
        """Start a process."""
        try:
            process_id = await self.config.sandbox.start_process(command, cwd)
            return {
                "success": True,
                "process_id": process_id,
                "command": command,
            }
        except RuntimeError as e:
            return {
                "success": False,
                "error": str(e),
            }

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ProcessStatusTool:
    """Tool to check process status."""

    def __init__(self, sandbox: ProcessSandbox) -> None:
        self.sandbox = sandbox

    @property
    def name(self) -> str:
        return "process_status"

    @property
    def description(self) -> str:
        return "Check the status of a running or completed process."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "process_id": {
                    "type": "string",
                    "description": "The process ID to check",
                },
            },
            "required": ["process_id"],
        }

    async def execute(self, process_id: str) -> dict[str, Any]:
        """Get process status."""
        try:
            status = await self.sandbox.get_process_status(process_id)
            # Get process info for command details
            process_info = await self.sandbox.attach_process(process_id)
            result: dict[str, Any] = {
                "process_id": process_id,
                "state": status.state,
                "command": process_info.command,
            }
            if status.exit_code is not None:
                result["exit_code"] = status.exit_code
            if status.started_at:
                result["started_at"] = status.started_at
            return result
        except KeyError:
            return {"error": f"Process not found: {process_id}"}

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ProcessLogsTool:
    """Tool to view process logs using shell commands."""

    def __init__(self, sandbox: ProcessSandbox) -> None:
        self.sandbox = sandbox

    @property
    def name(self) -> str:
        return "process_logs"

    @property
    def description(self) -> str:
        return (
            "View logs from a process using shell commands like tail, head, grep. "
            "Supports: tail -n 200, head -n 50, grep -n 'ERROR', etc. "
            "Log path is automatically inserted."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "process_id": {
                    "type": "string",
                    "description": "The process ID",
                },
                "log_command": {
                    "type": "string",
                    "description": "Shell command like 'tail -n 200' or 'grep -n ERROR'",
                },
                "stream": {
                    "type": "string",
                    "enum": ["combined", "stdout", "stderr"],
                    "default": "combined",
                    "description": "Which log stream to view",
                },
            },
            "required": ["process_id", "log_command"],
        }

    async def execute(
        self,
        process_id: str,
        log_command: str,
        stream: str = "combined",
    ) -> dict[str, Any]:
        """View process logs."""
        try:
            log_info = await self.sandbox.get_process_logs_info(process_id)

            # Select log path based on stream
            log_path = {
                "stdout": log_info.stdout_path,
                "stderr": log_info.stderr_path,
            }.get(stream, log_info.combined_path)

            # Build command with log path
            if "{log}" in log_command:
                command = log_command.replace("{log}", log_path)
            else:
                command = f"{log_command} \"{log_path}\""

            result = await self.sandbox.execute_command(command)

            return {
                "process_id": process_id,
                "stream": stream,
                "output": result.stdout,
                "error": result.stderr if result.stderr else None,
                "exit_code": result.exit_code,
            }
        except KeyError:
            return {"error": f"Process not found: {process_id}"}

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ProcessStopTool:
    """Tool to stop a process."""

    def __init__(self, sandbox: ProcessSandbox) -> None:
        self.sandbox = sandbox

    @property
    def name(self) -> str:
        return "process_stop"

    @property
    def description(self) -> str:
        return "Stop a running process. Sends SIGTERM by default, or SIGKILL if force=true."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "process_id": {
                    "type": "string",
                    "description": "The process ID to stop",
                },
                "force": {
                    "type": "boolean",
                    "default": False,
                    "description": "If true, send SIGKILL instead of SIGTERM",
                },
            },
            "required": ["process_id"],
        }

    async def execute(self, process_id: str, force: bool = False) -> dict[str, Any]:
        """Stop a process."""
        try:
            signal = "KILL" if force else "TERM"
            await self.sandbox.stop_process(process_id, signal)
            return {
                "success": True,
                "process_id": process_id,
                "signal": signal,
            }
        except KeyError:
            return {"error": f"Process not found: {process_id}"}

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }


class ProcessListTool:
    """Tool to list processes."""

    def __init__(self, sandbox: ProcessSandbox) -> None:
        self.sandbox = sandbox

    @property
    def name(self) -> str:
        return "process_list"

    @property
    def description(self) -> str:
        return "List all managed processes with their state and info."

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "enum": ["all", "running"],
                    "default": "all",
                    "description": "Filter by process state",
                },
            },
        }

    async def execute(self, state: str = "all") -> dict[str, Any]:
        """List processes."""
        processes = await self.sandbox.list_processes(state)  # type: ignore[arg-type]
        return {
            "processes": [
                {
                    "process_id": p.process_id,
                    "state": p.state,
                    "command": p.command,
                    "started_at": p.started_at,
                    "exit_code": p.exit_code,
                }
                for p in processes
            ],
            "count": len(processes),
        }

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }
