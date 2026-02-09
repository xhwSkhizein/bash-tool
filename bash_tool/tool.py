"""Unified BashTool implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, cast

from bash_tool.types import (
    AfterBashCallInput,
    AfterBashCallOutput,
    BeforeBashCallInput,
    BeforeBashCallOutput,
    CommandResult,
    ProcessSandbox,
    Sandbox,
    WriteFileSpec,
)


@dataclass
class BashToolConfig:
    """Configuration for BashTool."""

    sandbox: Sandbox
    cwd: str
    extra_instructions: str | None = None
    on_before_bash_call: Callable[[BeforeBashCallInput], BeforeBashCallOutput | None] | None = None
    on_after_bash_call: Callable[[AfterBashCallInput], AfterBashCallOutput | None] | None = None
    max_output_length: int = 30000


def truncate_output(output: str, limit: int, stream: str) -> str:
    """Truncate output when it exceeds the configured size limit."""
    if len(output) <= limit:
        return output
    removed = len(output) - limit
    return f"{output[:limit]}\n[{stream} truncated: {removed} characters removed]"


def _to_process_sandbox(sandbox: Sandbox) -> ProcessSandbox | None:
    required = (
        "start_process",
        "attach_process",
        "get_process_status",
        "stop_process",
        "list_processes",
        "get_process_logs_info",
    )
    if all(callable(getattr(sandbox, method, None)) for method in required):
        return cast(ProcessSandbox, sandbox)
    return None


class BashTool:
    """Single tool entry for command, file, and process operations."""

    cacheable: bool = False
    timeout_seconds: int = 30

    def __init__(self, config: BashToolConfig) -> None:
        self.config = config

    @property
    def name(self) -> str:
        return "bash"

    @property
    def description(self) -> str:
        lines = [
            "Unified bash tool with one execute entry.",
            "Actions: run | status | logs | stop | list | read | write.",
            "Use detached=true for long-running background commands.",
            "",
        ]
        if self.config.extra_instructions:
            lines.append(self.config.extra_instructions)
        return "\n".join(lines)

    @property
    def parameters(self) -> dict[str, Any]:
        return self.get_parameters()

    def get_name(self) -> str:
        return self.name

    def get_description(self) -> str:
        return self.description

    def get_parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["run", "status", "logs", "stop", "list", "read", "write"],
                    "default": "run",
                },
                "command": {"type": "string", "description": "Shell command for action=run."},
                "cwd": {
                    "type": "string",
                    "description": "Working directory relative to workspace root.",
                },
                "detached": {
                    "type": "boolean",
                    "default": False,
                    "description": "Run command in background.",
                },
                "timeout": {
                    "type": "number",
                    "description": "Timeout seconds for action=run foreground mode.",
                },
                "process_id": {
                    "type": "string",
                    "description": "Process id for action=status|logs|stop.",
                },
                "log_command": {
                    "type": "string",
                    "description": "Shell pipeline for action=logs (default tail -n 200).",
                },
                "stream": {
                    "type": "string",
                    "enum": ["combined", "stdout", "stderr"],
                    "default": "combined",
                },
                "state": {"type": "string", "enum": ["all", "running"], "default": "all"},
                "force": {"type": "boolean", "default": False},
                "path": {
                    "type": "string",
                    "description": "Relative file path for action=read|write.",
                },
                "content": {"type": "string", "description": "Content for action=write."},
            },
        }

    def is_concurrency_safe(self) -> bool:
        return True

    def to_function_def(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }

    async def execute(
        self,
        parameters: dict[str, Any],
        context: Any = None,
        abort_signal: Any = None,
    ) -> dict[str, Any]:
        """Execute one action on the unified tool entry."""
        del context, abort_signal
        if not isinstance(parameters, dict):
            return self._error("run", "parameters must be an object")

        action = str(parameters.get("action", "run"))
        handlers = {
            "run": self._run,
            "status": self._status,
            "logs": self._logs,
            "stop": self._stop,
            "list": self._list,
            "read": self._read,
            "write": self._write,
        }
        handler = handlers.get(action)
        if handler is None:
            return self._error(action, f"unknown action: {action}")

        try:
            return await handler(parameters)
        except TimeoutError:
            return self._error(action, "command timed out")
        except Exception as exc:
            return self._error(action, str(exc))

    async def _run(self, parameters: dict[str, Any]) -> dict[str, Any]:
        command = str(parameters.get("command", "")).strip()
        if not command:
            return self._error("run", "command is required for action=run")

        command = self._apply_before_hook(command)
        cwd = cast(str | None, parameters.get("cwd") or self.config.cwd or None)
        detached = bool(parameters.get("detached", False))

        if detached:
            process_sandbox = self._require_process_sandbox("run")
            if isinstance(process_sandbox, dict):
                return process_sandbox
            process_id = await process_sandbox.start_process(command, cwd=cwd)
            return {
                "ok": True,
                "action": "run",
                "detached": True,
                "process_id": process_id,
                "command": command,
                "state": "running",
            }

        result = await self.config.sandbox.execute_command(
            command,
            cwd=cwd,
            timeout=cast(float | None, parameters.get("timeout")),
        )
        result = self._apply_after_hook(command, result)
        return {
            "ok": result.exit_code == 0,
            "action": "run",
            "detached": False,
            "command": command,
            "stdout": truncate_output(result.stdout, self.config.max_output_length, "stdout"),
            "stderr": truncate_output(result.stderr, self.config.max_output_length, "stderr"),
            "exit_code": result.exit_code,
        }

    async def _status(self, parameters: dict[str, Any]) -> dict[str, Any]:
        process_id = str(parameters.get("process_id", "")).strip()
        if not process_id:
            return self._error("status", "process_id is required for action=status")

        process_sandbox = self._require_process_sandbox("status")
        if isinstance(process_sandbox, dict):
            return process_sandbox

        try:
            status = await process_sandbox.get_process_status(process_id)
            info = await process_sandbox.attach_process(process_id)
        except KeyError:
            return self._error("status", f"process not found: {process_id}")

        return {
            "ok": True,
            "action": "status",
            "process_id": process_id,
            "state": status.state,
            "command": info.command,
            "started_at": status.started_at,
            "exit_code": status.exit_code,
        }

    async def _logs(self, parameters: dict[str, Any]) -> dict[str, Any]:
        process_id = str(parameters.get("process_id", "")).strip()
        if not process_id:
            return self._error("logs", "process_id is required for action=logs")

        process_sandbox = self._require_process_sandbox("logs")
        if isinstance(process_sandbox, dict):
            return process_sandbox

        stream = str(parameters.get("stream", "combined"))
        if stream not in {"combined", "stdout", "stderr"}:
            return self._error("logs", f"unsupported stream: {stream}")

        try:
            log_info = await process_sandbox.get_process_logs_info(process_id)
        except KeyError:
            return self._error("logs", f"process not found: {process_id}")

        log_command = str(parameters.get("log_command") or "tail -n 200")
        if stream == "combined":
            if "{stdout}" in log_command or "{stderr}" in log_command:
                command = log_command.replace("{stdout}", log_info.stdout_path).replace(
                    "{stderr}", log_info.stderr_path
                )
            elif "{log}" in log_command:
                command = log_command.replace(
                    "{log}", f'"{log_info.stdout_path}" "{log_info.stderr_path}"'
                )
            else:
                command = f'cat "{log_info.stdout_path}" "{log_info.stderr_path}" | {log_command}'
        else:
            path = log_info.stdout_path if stream == "stdout" else log_info.stderr_path
            command = (
                log_command.replace("{log}", path)
                if "{log}" in log_command
                else f'{log_command} "{path}"'
            )

        result = await self.config.sandbox.execute_command(command)
        return {
            "ok": result.exit_code == 0,
            "action": "logs",
            "process_id": process_id,
            "stream": stream,
            "command": command,
            "output": truncate_output(result.stdout, self.config.max_output_length, "stdout"),
            "stderr": truncate_output(result.stderr, self.config.max_output_length, "stderr"),
            "exit_code": result.exit_code,
        }

    async def _stop(self, parameters: dict[str, Any]) -> dict[str, Any]:
        process_id = str(parameters.get("process_id", "")).strip()
        if not process_id:
            return self._error("stop", "process_id is required for action=stop")

        process_sandbox = self._require_process_sandbox("stop")
        if isinstance(process_sandbox, dict):
            return process_sandbox

        signal = "KILL" if bool(parameters.get("force", False)) else "TERM"
        try:
            await process_sandbox.stop_process(process_id, signal=signal)
        except KeyError:
            return self._error("stop", f"process not found: {process_id}")

        return {
            "ok": True,
            "action": "stop",
            "process_id": process_id,
            "signal": signal,
        }

    async def _list(self, parameters: dict[str, Any]) -> dict[str, Any]:
        process_sandbox = self._require_process_sandbox("list")
        if isinstance(process_sandbox, dict):
            return process_sandbox

        state = str(parameters.get("state", "all"))
        if state not in {"all", "running"}:
            state = "all"

        processes = await process_sandbox.list_processes(state=cast(Any, state))
        return {
            "ok": True,
            "action": "list",
            "state": state,
            "count": len(processes),
            "processes": [
                {
                    "process_id": item.process_id,
                    "state": item.state,
                    "command": item.command,
                    "started_at": item.started_at,
                    "exit_code": item.exit_code,
                }
                for item in processes
            ],
        }

    async def _read(self, parameters: dict[str, Any]) -> dict[str, Any]:
        path = str(parameters.get("path", "")).strip()
        if not path:
            return self._error("read", "path is required for action=read")

        content = await self.config.sandbox.read_file(path)
        return {
            "ok": True,
            "action": "read",
            "path": path,
            "content": truncate_output(content, self.config.max_output_length, "content"),
        }

    async def _write(self, parameters: dict[str, Any]) -> dict[str, Any]:
        path = str(parameters.get("path", "")).strip()
        content = parameters.get("content")
        if not path:
            return self._error("write", "path is required for action=write")
        if content is None:
            return self._error("write", "content is required for action=write")

        await self.config.sandbox.write_files(
            [WriteFileSpec(path=path, content=cast(str | bytes, content))]
        )
        byte_count = len(content.encode("utf-8")) if isinstance(content, str) else len(content)
        return {
            "ok": True,
            "action": "write",
            "path": path,
            "bytes_written": byte_count,
        }

    def _apply_before_hook(self, command: str) -> str:
        callback = self.config.on_before_bash_call
        if callback is None:
            return command
        output = callback(BeforeBashCallInput(command=command))
        return command if output is None else output.command

    def _apply_after_hook(self, command: str, result: CommandResult) -> CommandResult:
        callback = self.config.on_after_bash_call
        if callback is None:
            return result
        output = callback(AfterBashCallInput(command=command, result=result))
        return result if output is None else output.result

    def _require_process_sandbox(self, action: str) -> ProcessSandbox | dict[str, Any]:
        process_sandbox = _to_process_sandbox(self.config.sandbox)
        if process_sandbox is None:
            return self._error(action, "sandbox does not support process operations")
        return process_sandbox

    @staticmethod
    def _error(action: str, message: str) -> dict[str, Any]:
        return {"ok": False, "action": action, "error": message}
