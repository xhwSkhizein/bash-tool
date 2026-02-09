"""Main entry point for creating BashToolkit."""

from __future__ import annotations

import asyncio

from bash_tool.sandbox.process import LocalProcessSandbox
from bash_tool.tool import BashTool, BashToolConfig
from bash_tool.types import (
    BashToolkit,
    CreateBashToolkitOptions,
    Sandbox,
    WriteFileSpec,
)

DEFAULT_DESTINATION = "/workspace"
WRITE_BATCH_SIZE = 20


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
        result = await toolkit.tools["bash"].execute(
            {"action": "run", "command": "ls -la"}
        )
    """
    opts = options or CreateBashToolkitOptions()

    # Create or use provided sandbox
    sandbox: Sandbox

    if opts.sandbox:
        # Use provided sandbox - use destination as specified
        sandbox = opts.sandbox
        destination = opts.destination or DEFAULT_DESTINATION
        # Local sandboxes should use workspace-relative cwd.
        if hasattr(sandbox, "workspace_path"):
            destination = destination.lstrip("/")
        working_dir = destination
    else:
        # Create local process-capable sandbox - files go directly to workspace root
        sandbox = LocalProcessSandbox(max_processes=opts.max_processes)
        destination = ""  # Files written directly to temp dir root
        working_dir = ""

    file_count = len(opts.files) if opts.files else 0

    # Check file limit
    max_files = opts.max_files if opts.max_files != 0 else float("inf")
    if file_count > max_files:
        raise ValueError(
            f"Too many files to upload: {file_count} files exceeds the limit of {opts.max_files}. "
            "Either increase max_files or reduce the number of inline files, "
            "or write files to the sandbox yourself before calling create_bash_toolkit."
        )

    if opts.files:
        pending: list[WriteFileSpec] = []
        for path, content in opts.files.items():
            full_path = f"{destination}/{path}".replace("//", "/")
            pending.append(WriteFileSpec(path=full_path, content=content))
            if len(pending) >= WRITE_BATCH_SIZE:
                await sandbox.write_files(pending)
                pending = []
        if pending:
            await sandbox.write_files(pending)

    # Create tools
    bash_config = BashToolConfig(
        sandbox=sandbox,
        cwd=working_dir,
        extra_instructions=opts.extra_instructions,
        on_before_bash_call=opts.on_before_bash_call,
        on_after_bash_call=opts.on_after_bash_call,
        max_output_length=opts.max_output_length,
    )

    bash_tool = BashTool(bash_config)
    tools = {"bash": bash_tool}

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
