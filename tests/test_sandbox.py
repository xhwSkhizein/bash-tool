"""Tests for LocalSubprocessSandbox."""

import pytest

from python_bash_tool.sandbox.local_subprocess import LocalSubprocessSandbox
from python_bash_tool.types import WriteFileSpec


class TestLocalSubprocessSandbox:
    """Tests for LocalSubprocessSandbox."""

    @pytest.mark.asyncio
    async def test_execute_command_basic(self) -> None:
        sandbox = LocalSubprocessSandbox()

        result = await sandbox.execute_command("echo hello")

        assert result.exit_code == 0
        assert result.stdout.strip() == "hello"
        assert result.stderr == ""

    @pytest.mark.asyncio
    async def test_execute_command_with_cwd(self) -> None:
        sandbox = LocalSubprocessSandbox()

        # Create a subdirectory
        await sandbox.write_files([WriteFileSpec(path="subdir/test.txt", content="test")])

        result = await sandbox.execute_command("pwd", cwd="subdir")

        assert result.exit_code == 0
        assert "subdir" in result.stdout

    @pytest.mark.asyncio
    async def test_execute_command_stderr(self) -> None:
        sandbox = LocalSubprocessSandbox()

        result = await sandbox.execute_command("echo error >&2")

        assert result.exit_code == 0
        assert "error" in result.stderr

    @pytest.mark.asyncio
    async def test_execute_command_failure(self) -> None:
        sandbox = LocalSubprocessSandbox()

        result = await sandbox.execute_command("exit 1")

        assert result.exit_code == 1

    @pytest.mark.asyncio
    async def test_read_write_files(self) -> None:
        sandbox = LocalSubprocessSandbox()

        # Write file
        await sandbox.write_files([
            WriteFileSpec(path="test.txt", content="hello world"),
        ])

        # Read file
        content = await sandbox.read_file("test.txt")
        assert content == "hello world"

    @pytest.mark.asyncio
    async def test_write_nested_files(self) -> None:
        sandbox = LocalSubprocessSandbox()

        await sandbox.write_files([
            WriteFileSpec(path="a/b/c/nested.txt", content="nested"),
        ])

        content = await sandbox.read_file("a/b/c/nested.txt")
        assert content == "nested"

    @pytest.mark.asyncio
    async def test_read_nonexistent_file(self) -> None:
        sandbox = LocalSubprocessSandbox()

        with pytest.raises(FileNotFoundError):
            await sandbox.read_file("nonexistent.txt")

    @pytest.mark.asyncio
    async def test_path_escape_prevention(self) -> None:
        sandbox = LocalSubprocessSandbox()

        # Attempt to escape workspace
        with pytest.raises(ValueError):
            await sandbox.read_file("../../../etc/passwd")

    @pytest.mark.asyncio
    async def test_absolute_path_normalized(self) -> None:
        sandbox = LocalSubprocessSandbox()

        # Write with absolute-like path
        await sandbox.write_files([
            WriteFileSpec(path="/tmp/test.txt", content="test"),
        ])

        # Should be relative to workspace
        content = await sandbox.read_file("tmp/test.txt")
        assert content == "test"

    @pytest.mark.asyncio
    async def test_binary_content(self) -> None:
        sandbox = LocalSubprocessSandbox()

        binary_data = b"\x00\x01\x02\x03"
        await sandbox.write_files([
            WriteFileSpec(path="binary.bin", content=binary_data),
        ])

        # Read as binary and verify
        file_path = sandbox.workspace_path / "binary.bin"
        assert file_path.read_bytes() == binary_data
