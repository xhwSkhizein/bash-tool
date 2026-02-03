"""Main entry point for creating BashToolkit."""

from __future__ import annotations

import asyncio
from pathlib import Path

from python_bash_tool.loader import iter_files, list_paths
from python_bash_tool.prompt import create_tool_prompt
from python_bash_tool.sandbox.local_subprocess import LocalSubprocessSandbox
from python_bash_tool.tools import BashTool, BashToolConfig, ReadFileTool, WriteFileTool
from python_bash_tool.types import (
    BashToolkit,
    CreateBashToolkitOptions,
    Sandbox,
    WriteFileSpec,
)

DEFAULT_DESTINATION = "/workspace"
WRITE_BATCH_SIZE = 20
DEFAULT_MAX_FILES = 1000


async def create_bash_toolkit(
    options: CreateBashToolkitOptions | None = None,
) -> BashToolkit:
    """Create a bash toolkit with tools for AI agents.

    This is the main entry point for creating a bash execution environment
    with file management capabilities.

    Args:
        options: Configuration options for the toolkit.

    Returns:
        BashToolkit containing tools and sandbox.

    Example:
        # Simple usage with inline files
        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                files={"src/main.py": "print('hello')"}
            )
        )
        result = await toolkit.tools["bash"].execute("ls -la")

        # Upload a directory from disk
        toolkit = await create_bash_toolkit(
            CreateBashToolkitOptions(
                upload_directory=UploadDirectorySpec(
                    source="./my-project",
                    include="**/*.py"
                )
            )
        )
    """
    opts = options or CreateBashToolkitOptions()

    # Create or use provided sandbox
    sandbox: Sandbox
    file_list: list[str] = []

    if opts.sandbox:
        # Use provided sandbox - use destination as specified
        sandbox = opts.sandbox
        destination = opts.destination or DEFAULT_DESTINATION
        working_dir = destination
    else:
        # Create local subprocess sandbox - files go directly to workspace root
        sandbox = LocalSubprocessSandbox()
        destination = ""  # Files written directly to temp dir root
        working_dir = str(sandbox.workspace_path)

    # Get file paths for validation and tool prompt
    file_list = list_paths(
        files=opts.files,
        upload_directory=opts.upload_directory,
    )

    # Check file limit
    max_files = opts.max_files if opts.max_files != 0 else float("inf")
    if len(file_list) > max_files:
        raise ValueError(
            f"Too many files to upload: {len(file_list)} files exceeds the limit of {opts.max_files}. "
            "Either increase max_files, use a more restrictive include pattern in upload_directory, "
            "or write files to the sandbox yourself before calling create_bash_toolkit."
        )

    # Write files to sandbox in batches
    async def write_files_task() -> None:
        batch: list[WriteFileSpec] = []

        async for file_entry in iter_files(
            files=opts.files,
            upload_directory=opts.upload_directory,
        ):
            full_path = f"{destination}/{file_entry.path}".replace("//", "/")
            batch.append(WriteFileSpec(path=full_path, content=file_entry.content))

            if len(batch) >= WRITE_BATCH_SIZE:
                await sandbox.write_files(batch)
                batch = []

        # Write remaining files
        if batch:
            await sandbox.write_files(batch)

    # Run file writing and tool prompt generation concurrently
    await write_files_task()

    # Generate tool prompt
    custom_prompt = None
    if opts.prompt_options:
        custom_prompt = opts.prompt_options.tool_prompt

    tool_prompt = await create_tool_prompt(
        sandbox=sandbox,
        filenames=file_list,
        custom_prompt=custom_prompt,
    )

    # Create tools
    bash_config = BashToolConfig(
        sandbox=sandbox,
        cwd=working_dir,
        files=file_list,
        tool_prompt=tool_prompt,
        extra_instructions=opts.extra_instructions,
        on_before_bash_call=opts.on_before_bash_call,
        on_after_bash_call=opts.on_after_bash_call,
        max_output_length=opts.max_output_length,
    )

    tools = {
        "bash": BashTool(bash_config),
        "read_file": ReadFileTool(sandbox, working_dir),
        "write_file": WriteFileTool(sandbox, working_dir),
    }

    return BashToolkit(tools=tools, sandbox=sandbox)


# Synchronous wrapper for convenience
def create_bash_toolkit_sync(
    options: CreateBashToolkitOptions | None = None,
) -> BashToolkit:
    """Synchronous version of create_bash_toolkit.

    Args:
        options: Configuration options for the toolkit.

    Returns:
        BashToolkit containing tools and sandbox.
    """
    return asyncio.run(create_bash_toolkit(options))
