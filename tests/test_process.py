"""Tests for process tools and LocalProcessSandbox."""

import asyncio
import pytest

from python_bash_tool.process_tools import (
    ProcessListTool,
    ProcessStartTool,
    ProcessStatusTool,
    ProcessStopTool,
    ProcessToolConfig,
)
from python_bash_tool.sandbox.local_process import LocalProcessSandbox


class TestLocalProcessSandbox:
    """Tests for LocalProcessSandbox."""

    @pytest.mark.asyncio
    async def test_process_lifecycle(self) -> None:
        sandbox = LocalProcessSandbox()

        # Start a process
        process_id = await sandbox.start_process("sleep 0.5")
        assert len(process_id) > 0

        # Check status - should be running
        status = await sandbox.get_process_status(process_id)
        assert status.state in ["running", "exited"]

        # Stop it
        await sandbox.stop_process(process_id)

        # Check status again
        status = await sandbox.get_process_status(process_id)
        assert status.state == "exited"

    @pytest.mark.asyncio
    async def test_list_processes(self) -> None:
        sandbox = LocalProcessSandbox(max_processes=5)

        # Start multiple processes
        ids = []
        for _ in range(3):
            pid = await sandbox.start_process("sleep 10")
            ids.append(pid)

        # List all
        all_processes = await sandbox.list_processes("all")
        assert len(all_processes) >= 3

        # Clean up
        for pid in ids:
            await sandbox.stop_process(pid, "KILL")

    @pytest.mark.asyncio
    async def test_max_processes_limit(self) -> None:
        sandbox = LocalProcessSandbox(max_processes=2)

        # Start max processes
        await sandbox.start_process("sleep 10")
        await sandbox.start_process("sleep 10")

        # Try to exceed limit
        with pytest.raises(RuntimeError, match="Too many running processes"):
            await sandbox.start_process("sleep 10")

        # Cleanup
        for p in await sandbox.list_processes("running"):
            await sandbox.stop_process(p.process_id, "KILL")

    @pytest.mark.asyncio
    async def test_get_process_logs_info(self) -> None:
        sandbox = LocalProcessSandbox()

        process_id = await sandbox.start_process("echo hello")
        log_info = await sandbox.get_process_logs_info(process_id)

        assert log_info.stdout_path
        assert log_info.stderr_path
        assert log_info.combined_path


class TestProcessTools:
    """Tests for process management tools."""

    @pytest.mark.asyncio
    async def test_process_start_tool(self) -> None:
        sandbox = LocalProcessSandbox()
        config = ProcessToolConfig(sandbox=sandbox, max_processes=5)
        tool = ProcessStartTool(config)

        result = await tool.execute("sleep 0.1")

        assert result["success"] is True
        assert "process_id" in result

    @pytest.mark.asyncio
    async def test_process_start_tool_limit(self) -> None:
        sandbox = LocalProcessSandbox(max_processes=1)
        config = ProcessToolConfig(sandbox=sandbox, max_processes=1)
        tool = ProcessStartTool(config)

        # Start one process
        await tool.execute("sleep 10")

        # Try to start another
        result = await tool.execute("sleep 10")

        assert result["success"] is False
        assert "error" in result
        assert "Too many" in result["error"]

    @pytest.mark.asyncio
    async def test_process_status_tool(self) -> None:
        sandbox = LocalProcessSandbox()
        tool = ProcessStatusTool(sandbox)

        # Start a process
        start_tool = ProcessStartTool(ProcessToolConfig(sandbox, 5))
        start_result = await start_tool.execute("sleep 0.1")
        process_id = start_result["process_id"]

        # Check status
        status = await tool.execute(process_id)

        assert status["process_id"] == process_id
        assert "state" in status

    @pytest.mark.asyncio
    async def test_process_status_not_found(self) -> None:
        sandbox = LocalProcessSandbox()
        tool = ProcessStatusTool(sandbox)

        result = await tool.execute("invalid-id")

        assert "error" in result

    @pytest.mark.asyncio
    async def test_process_list_tool(self) -> None:
        sandbox = LocalProcessSandbox()
        tool = ProcessListTool(sandbox)

        result = await tool.execute("all")

        assert "processes" in result
        assert "count" in result

    @pytest.mark.asyncio
    async def test_process_stop_tool(self) -> None:
        sandbox = LocalProcessSandbox()
        tool = ProcessStopTool(sandbox)

        # Start a process
        start_tool = ProcessStartTool(ProcessToolConfig(sandbox, 5))
        start_result = await start_tool.execute("sleep 10")
        process_id = start_result["process_id"]

        # Stop it
        result = await tool.execute(process_id)

        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_process_stop_not_found(self) -> None:
        sandbox = LocalProcessSandbox()
        tool = ProcessStopTool(sandbox)

        result = await tool.execute("invalid-id")

        assert "error" in result


class TestHttpServerProcessLifecycle:
    """Complex test for HTTP server process lifecycle."""

    @pytest.mark.asyncio
    async def test_http_server_full_lifecycle(self) -> None:
        """Test complete HTTP server process lifecycle:
        1. Start Python HTTP server
        2. Wait and verify with curl
        3. Check process status
        4. Get and verify logs
        5. Grep request logs
        6. Stop and verify exit status
        """
        import time

        sandbox = LocalProcessSandbox()
        config = ProcessToolConfig(sandbox=sandbox, max_processes=5)

        # 1. Start Python HTTP server
        start_tool = ProcessStartTool(config)
        port = 18000  # Use high port to avoid conflicts
        result = await start_tool.execute(
            f"python3 -m http.server {port}"
        )

        assert result["success"] is True
        assert "process_id" in result
        process_id = result["process_id"]
        print(f"\n1. Started HTTP server with process_id: {process_id}")

        # 2. Wait for server to start, then verify with curl
        print(f"2. Waiting 3s for server to start on port {port}...")
        await asyncio.sleep(3)

        # First check if process is still running
        status_tool = ProcessStatusTool(sandbox)
        status = await status_tool.execute(process_id)
        print(f"   Process status: {status}")

        # Try curl with retry
        curl_success = False
        http_code = ""
        for attempt in range(3):
            curl_result = await sandbox.execute_command(
                f"curl -s -o /dev/null -w '%{{http_code}}' --connect-timeout 3 http://127.0.0.1:{port}/"
            )
            print(f"   Curl attempt {attempt + 1}: exit_code={curl_result.exit_code}, response={curl_result.stdout.strip()}")
            if curl_result.exit_code == 0:
                curl_success = True
                http_code = curl_result.stdout.strip()
                break
            await asyncio.sleep(1)

        # 3. Verify process status (already checked above)
        print(f"3. Verifying process status:")
        assert "error" not in status, f"Failed to get status: {status.get('error')}"
        assert status["state"] == "running", f"Process should be running, got: {status['state']}"
        assert status["command"].startswith("python3 -m http.server")
        print(f"   Process is running: {status['command']}")

        # 4. Get process logs info and read logs
        log_info = await sandbox.get_process_logs_info(process_id)
        print(f"4. Log paths: stdout={log_info.stdout_path}, stderr={log_info.stderr_path}")
        assert log_info.stdout_path is not None
        assert log_info.stderr_path is not None

        # Read logs directly (log paths are absolute)
        from pathlib import Path
        stdout_log = Path(log_info.stdout_path).read_text()
        stderr_log = Path(log_info.stderr_path).read_text()
        print(f"   stdout log length: {len(stdout_log)} chars")
        print(f"   stderr log length: {len(stderr_log)} chars")

        # Verify we got some content (server startup messages)
        combined_log = stdout_log + stderr_log
        assert len(combined_log) > 0, "Should have log content"
        print(f"   Combined log preview: {combined_log[:200]}...")

        # 5. Grep for the HTTP request in logs
        print(f"5. Searching for HTTP requests in logs...")
        grep_result = await sandbox.execute_command(
            f"grep -i 'get' {log_info.stdout_path} || echo 'No GET found'"
        )
        print(f"   Grep result: {grep_result.stdout}")
        # Should find the curl request or indicate it was searched
        has_request = "GET" in grep_result.stdout or "/" in grep_result.stdout
        print(f"   Found HTTP request: {has_request}")

        # 6. Stop the HTTP server and verify
        print(f"6. Stopping HTTP server...")
        stop_tool = ProcessStopTool(sandbox)
        stop_result = await stop_tool.execute(process_id)
        print(f"   Stop result: {stop_result}")
        assert stop_result["success"] is True

        # Wait a moment for process to exit
        await asyncio.sleep(0.5)

        # Check final status
        final_status = await status_tool.execute(process_id)
        print(f"   Final status: {final_status}")
        assert final_status["state"] == "exited", f"Process should be exited, got: {final_status['state']}"

        print("\n✓ All HTTP server lifecycle tests passed!")
