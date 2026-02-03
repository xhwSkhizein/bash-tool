"""Tests for bash tool and hooks."""

import pytest

from python_bash_tool.sandbox.local_subprocess import LocalSubprocessSandbox
from python_bash_tool.tools import BashTool, BashToolConfig, truncate_output
from python_bash_tool.types import (
    AfterBashCallInput,
    AfterBashCallOutput,
    BeforeBashCallInput,
    BeforeBashCallOutput,
)


class TestTruncateOutput:
    """Tests for truncate_output function."""

    def test_no_truncation_needed(self) -> None:
        result = truncate_output("short text", 100, "stdout")
        assert result == "short text"

    def test_truncation_adds_message(self) -> None:
        long_text = "a" * 200
        result = truncate_output(long_text, 100, "stderr")

        assert len(result) <= 150  # 100 + message overhead
        assert "[stderr truncated" in result
        assert "100 characters removed" in result

    def test_exactly_at_limit(self) -> None:
        text = "a" * 100
        result = truncate_output(text, 100, "stdout")
        assert result == text


class TestBashTool:
    """Tests for BashTool."""

    @pytest.mark.asyncio
    async def test_basic_execution(self) -> None:
        sandbox = LocalSubprocessSandbox()
        config = BashToolConfig(sandbox=sandbox, cwd="/workspace", files=[])
        tool = BashTool(config)

        result = await tool.execute("echo hello")

        assert result.exit_code == 0
        assert result.stdout.strip() == "hello"

    @pytest.mark.asyncio
    async def test_truncation_applied(self) -> None:
        sandbox = LocalSubprocessSandbox()
        config = BashToolConfig(
            sandbox=sandbox,
            cwd="/workspace",
            files=[],
            max_output_length=50,
        )
        tool = BashTool(config)

        result = await tool.execute("python3 -c \"print('x' * 200)\"")

        assert len(result.stdout) < 100
        assert "[stdout truncated" in result.stdout

    @pytest.mark.asyncio
    async def test_before_hook_modifies_command(self) -> None:
        sandbox = LocalSubprocessSandbox()

        def before_hook(input_data: BeforeBashCallInput) -> BeforeBashCallOutput:
            modified = input_data.command.replace("hello", "world")
            return BeforeBashCallOutput(command=modified)

        config = BashToolConfig(
            sandbox=sandbox,
            cwd="/workspace",
            files=[],
            on_before_bash_call=before_hook,
        )
        tool = BashTool(config)

        result = await tool.execute("echo hello")

        assert "world" in result.stdout
        assert "hello" not in result.stdout

    @pytest.mark.asyncio
    async def test_after_hook_modifies_result(self) -> None:
        sandbox = LocalSubprocessSandbox()

        def after_hook(input_data: AfterBashCallInput) -> AfterBashCallOutput:
            from python_bash_tool.types import CommandResult

            modified = CommandResult(
                stdout=input_data.result.stdout.upper(),
                stderr=input_data.result.stderr,
                exit_code=input_data.result.exit_code,
            )
            return AfterBashCallOutput(result=modified)

        config = BashToolConfig(
            sandbox=sandbox,
            cwd="/workspace",
            files=[],
            on_after_bash_call=after_hook,
        )
        tool = BashTool(config)

        result = await tool.execute("echo hello")

        assert "HELLO" in result.stdout

    @pytest.mark.asyncio
    async def test_hook_can_return_none(self) -> None:
        sandbox = LocalSubprocessSandbox()

        def before_hook(input_data: BeforeBashCallInput) -> None:
            return None

        def after_hook(input_data: AfterBashCallInput) -> None:
            return None

        config = BashToolConfig(
            sandbox=sandbox,
            cwd="/workspace",
            files=[],
            on_before_bash_call=before_hook,
            on_after_bash_call=after_hook,
        )
        tool = BashTool(config)

        result = await tool.execute("echo hello")

        assert result.exit_code == 0
        assert "hello" in result.stdout

    def test_tool_description_includes_prompt(self) -> None:
        sandbox = LocalSubprocessSandbox()
        config = BashToolConfig(
            sandbox=sandbox,
            cwd="/workspace",
            files=[],
            tool_prompt="Available tools: ls, cat",
            extra_instructions="Extra: be careful",
        )
        tool = BashTool(config)

        desc = tool.description

        assert "Available tools: ls, cat" in desc
        assert "Extra: be careful" in desc

    def test_to_function_def_format(self) -> None:
        sandbox = LocalSubprocessSandbox()
        config = BashToolConfig(sandbox=sandbox, cwd="/workspace", files=[])
        tool = BashTool(config)

        func_def = tool.to_function_def()

        assert func_def["name"] == "bash"
        assert "description" in func_def
        assert "parameters" in func_def
        assert func_def["parameters"]["type"] == "object"
