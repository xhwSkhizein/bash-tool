"""Extended toolkit with process management tools."""

from __future__ import annotations

from python_bash_tool.process_tools import (
    ProcessListTool,
    ProcessLogsTool,
    ProcessStartTool,
    ProcessStatusTool,
    ProcessStopTool,
    ProcessToolConfig,
)
from python_bash_tool.sandbox.local_process import LocalProcessSandbox
from python_bash_tool.toolkit import create_bash_toolkit
from python_bash_tool.types import (
    BashToolkit,
    CreateBashToolkitOptions,
    ProcessSandbox,
)


async def create_process_toolkit(
    options: CreateBashToolkitOptions | None = None,
) -> BashToolkit:
    """Create a bash toolkit with process management capabilities.

    Similar to create_bash_toolkit but uses LocalProcessSandbox which
    supports long-running background processes.

    Args:
        options: Configuration options.

    Returns:
        BashToolkit with additional process management tools.
    """
    opts = options or CreateBashToolkitOptions()

    # Force use of LocalProcessSandbox
    if opts.sandbox is not None and not isinstance(opts.sandbox, ProcessSandbox):
        raise ValueError(
            "create_process_toolkit requires a ProcessSandbox. "
            "Use create_bash_toolkit for regular Sandbox."
        )

    # Create ProcessSandbox if not provided
    sandbox = opts.sandbox
    if sandbox is None:
        sandbox = LocalProcessSandbox(max_processes=opts.max_processes)
        opts.sandbox = sandbox

    # Create base toolkit
    toolkit = await create_bash_toolkit(opts)

    # Add process management tools
    config = ProcessToolConfig(sandbox=sandbox, max_processes=opts.max_processes)

    process_tools = {
        "process_start": ProcessStartTool(config),
        "process_status": ProcessStatusTool(sandbox),
        "process_logs": ProcessLogsTool(sandbox),
        "process_stop": ProcessStopTool(sandbox),
        "process_list": ProcessListTool(sandbox),
    }

    # Merge with existing tools
    toolkit.tools.update(process_tools)

    return toolkit
