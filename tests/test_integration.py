"""Integration tests for toolkit."""

import pytest

from bash_tool.factory import create_bash_toolkit, create_bash_toolkit_sync
from bash_tool.types import CreateBashToolkitOptions


class TestCreateBashToolkit:
    """Integration tests for create_bash_toolkit."""

    @pytest.mark.asyncio
    async def test_basic_toolkit_creation(self) -> None:
        toolkit = await create_bash_toolkit()

        assert "bash" in toolkit.tools
        assert len(toolkit.tools) == 1
        assert toolkit.sandbox is not None

    @pytest.mark.asyncio
    async def test_with_inline_files(self) -> None:
        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                files={
                    "test.txt": "hello world",
                    "src/main.py": "print('main')",
                }
            )
        )

        # Read back the files (relative paths for local sandbox)
        content = await toolkit.sandbox.read_file("test.txt")
        assert content == "hello world"

        content = await toolkit.sandbox.read_file("src/main.py")
        assert content == "print('main')"

    @pytest.mark.asyncio
    async def test_max_files_limit(self) -> None:
        # Create too many files
        files = {f"file{i}.txt": f"content {i}" for i in range(15)}

        with pytest.raises(ValueError, match="Too many files"):
            await create_bash_toolkit(
                CreateBashToolkitOptions(
                    files=files,
                    max_files=10,
                )
            )

    @pytest.mark.asyncio
    async def test_custom_max_files(self) -> None:
        files = {f"file{i}.txt": f"content {i}" for i in range(5)}

        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                files=files,
                max_files=10,
            )
        )

        for i in range(5):
            content = await toolkit.sandbox.read_file(f"file{i}.txt")
            assert content == f"content {i}"

    @pytest.mark.asyncio
    async def test_extra_instructions(self) -> None:
        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                extra_instructions="Remember to check errors.",
            )
        )

        assert "Remember to check errors." in toolkit.tools["bash"].description

    def test_sync_version(self) -> None:
        toolkit = create_bash_toolkit_sync()

        assert "bash" in toolkit.tools
        assert len(toolkit.tools) == 1
