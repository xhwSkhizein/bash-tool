"""Integration tests for toolkit."""

import pytest

from python_bash_tool.toolkit import create_bash_toolkit, create_bash_toolkit_sync
from python_bash_tool.types import (
    CreateBashToolkitOptions,
    UploadDirectorySpec,
)


class TestCreateBashToolkit:
    """Integration tests for create_bash_toolkit."""

    @pytest.mark.asyncio
    async def test_basic_toolkit_creation(self) -> None:
        toolkit = await create_bash_toolkit()

        assert "bash" in toolkit.tools
        assert "read_file" in toolkit.tools
        assert "write_file" in toolkit.tools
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

        assert len(toolkit.tools["bash"].config.files) == 5

    @pytest.mark.asyncio
    async def test_tool_prompt_generation(self) -> None:
        toolkit = await create_bash_toolkit()

        # Should have discovered tools
        bash_tool = toolkit.tools["bash"]
        assert "echo" in bash_tool.description or "Available tools" in bash_tool.description

    @pytest.mark.asyncio
    async def test_custom_tool_prompt(self) -> None:
        from python_bash_tool.types import PromptOptions

        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                prompt_options=PromptOptions(tool_prompt="Custom prompt here"),
            )
        )

        assert "Custom prompt here" in toolkit.tools["bash"].description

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
        assert "read_file" in toolkit.tools
        assert "write_file" in toolkit.tools


class TestToolkitWithUploadDirectory:
    """Tests for upload_directory functionality."""

    @pytest.mark.asyncio
    async def test_upload_directory(self, tmp_path) -> None:
        # Create test files
        (tmp_path / "file1.txt").write_text("content1")
        (tmp_path / "subdir").mkdir()
        (tmp_path / "subdir" / "file2.txt").write_text("content2")

        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                upload_directory=UploadDirectorySpec(
                    source=str(tmp_path),
                    include="**/*",
                )
            )
        )

        # Verify files were uploaded (relative paths for local sandbox)
        content1 = await toolkit.sandbox.read_file("file1.txt")
        assert content1 == "content1"

        content2 = await toolkit.sandbox.read_file("subdir/file2.txt")
        assert content2 == "content2"

    @pytest.mark.asyncio
    async def test_inline_overrides_upload(self, tmp_path) -> None:
        # Create file on disk
        (tmp_path / "override.txt").write_text("from disk")

        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                files={"override.txt": "from inline"},
                upload_directory=UploadDirectorySpec(
                    source=str(tmp_path),
                    include="**/*",
                )
            )
        )

        # Inline should win (relative path for local sandbox)
        content = await toolkit.sandbox.read_file("override.txt")
        assert content == "from inline"
