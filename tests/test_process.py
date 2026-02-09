"""Tests for process-capable sandbox and unified BashTool actions."""

import asyncio
from pathlib import Path

import pytest

from bash_tool.sandbox.process import LocalProcessSandbox
from bash_tool.tool import BashTool, BashToolConfig


def _make_tool(max_processes: int = 10) -> tuple[BashTool, LocalProcessSandbox]:
    sandbox = LocalProcessSandbox(max_processes=max_processes)
    tool = BashTool(BashToolConfig(sandbox=sandbox, cwd=""))
    return tool, sandbox


class TestLocalProcessSandbox:
    @pytest.mark.asyncio
    async def test_process_lifecycle(self) -> None:
        sandbox = LocalProcessSandbox()
        process_id = await sandbox.start_process("sleep 0.5")
        status = await sandbox.get_process_status(process_id)
        assert status.state in ["running", "exited"]

        await sandbox.stop_process(process_id)
        status = await sandbox.get_process_status(process_id)
        assert status.state == "exited"

    @pytest.mark.asyncio
    async def test_list_processes(self) -> None:
        sandbox = LocalProcessSandbox(max_processes=5)
        process_ids = [await sandbox.start_process("sleep 10") for _ in range(3)]

        all_processes = await sandbox.list_processes("all")
        assert len(all_processes) >= 3

        for process_id in process_ids:
            await sandbox.stop_process(process_id, "KILL")

    @pytest.mark.asyncio
    async def test_max_processes_limit(self) -> None:
        sandbox = LocalProcessSandbox(max_processes=2)
        await sandbox.start_process("sleep 10")
        await sandbox.start_process("sleep 10")

        with pytest.raises(RuntimeError, match="Too many running processes"):
            await sandbox.start_process("sleep 10")

    @pytest.mark.asyncio
    async def test_get_process_logs_info(self) -> None:
        sandbox = LocalProcessSandbox()
        process_id = await sandbox.start_process("echo hello")
        log_info = await sandbox.get_process_logs_info(process_id)
        assert log_info.stdout_path
        assert log_info.stderr_path


class TestUnifiedProcessActions:
    @pytest.mark.asyncio
    async def test_start_status_stop(self) -> None:
        tool, _ = _make_tool()
        start = await tool.execute(
            {"action": "run", "command": "sleep 10", "detached": True}
        )
        assert start["ok"] is True
        process_id = start["process_id"]

        status = await tool.execute({"action": "status", "process_id": process_id})
        assert status["ok"] is True
        assert status["state"] in ["running", "exited"]

        stop = await tool.execute({"action": "stop", "process_id": process_id})
        assert stop["ok"] is True

    @pytest.mark.asyncio
    async def test_logs_action(self) -> None:
        tool, _ = _make_tool()
        start = await tool.execute(
            {"action": "run", "command": "echo hello", "detached": True}
        )
        process_id = start["process_id"]
        await asyncio.sleep(0.1)

        logs = await tool.execute(
            {
                "action": "logs",
                "process_id": process_id,
                "stream": "stdout",
                "log_command": "cat",
            }
        )
        assert logs["ok"] is True
        assert "hello" in logs["output"]

    @pytest.mark.asyncio
    async def test_list_action(self) -> None:
        tool, _ = _make_tool()
        result = await tool.execute({"action": "list", "state": "all"})
        assert result["ok"] is True
        assert "processes" in result
        assert "count" in result

    @pytest.mark.asyncio
    async def test_stop_not_found(self) -> None:
        tool, _ = _make_tool()
        result = await tool.execute({"action": "stop", "process_id": "invalid-id"})
        assert result["ok"] is False
        assert "not found" in result["error"]


class TestHttpServerProcessLifecycle:
    @pytest.mark.asyncio
    async def test_http_server_full_lifecycle(self) -> None:
        tool, sandbox = _make_tool(max_processes=5)
        port = 18000
        start = await tool.execute(
            {
                "action": "run",
                "command": f"python3 -m http.server {port}",
                "detached": True,
            }
        )
        assert start["ok"] is True
        process_id = start["process_id"]

        await asyncio.sleep(3)
        status = await tool.execute({"action": "status", "process_id": process_id})
        assert "error" not in status

        if status.get("state") == "exited":
            log_info = await sandbox.get_process_logs_info(process_id)
            stderr_log = Path(log_info.stderr_path).read_text()
            if "Operation not permitted" in stderr_log or "Permission denied" in stderr_log:
                pytest.skip("Environment disallows binding local TCP ports")

        assert status["state"] == "running"

        curl_ok = False
        for _ in range(3):
            curl = await sandbox.execute_command(
                f"curl -s -o /dev/null -w '%{{http_code}}' --connect-timeout 3 http://127.0.0.1:{port}/"
            )
            if curl.exit_code == 0:
                curl_ok = True
                break
            await asyncio.sleep(1)
        assert curl_ok

        logs = await tool.execute(
            {
                "action": "logs",
                "process_id": process_id,
                "stream": "stderr",
                "log_command": "tail -n 200",
            }
        )
        assert "not found" not in logs.get("output", "").lower()

        stop = await tool.execute({"action": "stop", "process_id": process_id})
        assert stop["ok"] is True

        await asyncio.sleep(0.5)
        final_status = await tool.execute({"action": "status", "process_id": process_id})
        assert final_status["state"] == "exited"
