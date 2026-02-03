"""Tool prompt generation with available tools discovery."""

from __future__ import annotations

from python_bash_tool.types import Sandbox

# Default whitelist of useful tools
BASH_TOOLS_WHITELIST = {
    "ls",
    "cat",
    "grep",
    "find",
    "sed",
    "awk",
    "cut",
    "sort",
    "uniq",
    "wc",
    "head",
    "tail",
    "jq",
    "curl",
    "wget",
    "python3",
    "python",
    "node",
    "npm",
    "pip",
    "git",
    "tar",
    "gzip",
    "gunzip",
    "zip",
    "unzip",
    "diff",
    "patch",
    "xargs",
    "tee",
    "tr",
    "basename",
    "dirname",
    "realpath",
    "readlink",
}

# Format to recommended tools mapping
FORMAT_TOOLS = {
    "json": ["jq", "python3 -m json.tool", "grep", "sed"],
    "yaml": ["yq", "python3 -c 'import yaml; ...'", "grep"],
    "xml": ["xmllint", "grep", "sed"],
    "csv": ["csvcut", "awk -F,", "cut -d,", "python3 -c 'import csv; ...'"],
    "html": ["pup", "grep", "sed"],
    "toml": ["toml-cli", "python3 -c 'import tomllib; ...'"],
    "text": ["grep", "sed", "awk", "cat", "head", "tail"],
}


def detect_format(filename: str) -> str | None:
    """Detect file format from filename.

    Args:
        filename: The filename to analyze.

    Returns:
        Format name or None if unknown.
    """
    ext = filename.lower().split(".")[-1] if "." in filename else ""

    format_map = {
        "json": "json",
        "yaml": "yaml",
        "yml": "yaml",
        "xml": "xml",
        "csv": "csv",
        "html": "html",
        "htm": "html",
        "toml": "toml",
        "txt": "text",
        "md": "text",
        "py": "text",
        "js": "text",
        "ts": "text",
        "sh": "text",
    }

    return format_map.get(ext)


async def discover_available_tools(sandbox: Sandbox) -> list[str]:
    """Discover available tools in the sandbox.

    Args:
        sandbox: The sandbox to check.

    Returns:
        List of available tool names.
    """
    common_paths = "/usr/bin /usr/local/bin /bin /sbin /usr/sbin"
    result = await sandbox.execute_command(f"ls {common_paths} 2>/dev/null")

    if result.exit_code != 0:
        return []

    # Parse and filter tools
    tools = set()
    for line in result.stdout.split("\n"):
        tool = line.strip()
        if tool and tool in BASH_TOOLS_WHITELIST:
            tools.add(tool)

    return sorted(tools)


async def create_tool_prompt(
    sandbox: Sandbox,
    filenames: list[str],
    custom_prompt: str | None = None,
) -> str:
    """Create tool prompt for bash tool description.

    Args:
        sandbox: The sandbox instance.
        filenames: List of files in the workspace.
        custom_prompt: Custom prompt to use instead of auto-generating.

    Returns:
        Tool prompt string.
    """
    # Use custom prompt if provided
    if custom_prompt is not None:
        return custom_prompt

    # Discover available tools
    available_tools = await discover_available_tools(sandbox)

    if not available_tools:
        return ""

    lines: list[str] = []

    # Main available tools line
    lines.append(f"Available tools: {', '.join(available_tools)}")
    lines.append("")

    # Detect formats and add format-specific hints
    detected_formats: set[str] = set()
    for filename in filenames:
        fmt = detect_format(filename)
        if fmt:
            detected_formats.add(fmt)

    if detected_formats:
        lines.append("Format-specific tool recommendations:")
        for fmt in sorted(detected_formats):
            tools = FORMAT_TOOLS.get(fmt, FORMAT_TOOLS["text"])
            lines.append(f"  - For {fmt.upper()}: {', '.join(tools[:3])}")
        lines.append("")

    return "\n".join(lines)
