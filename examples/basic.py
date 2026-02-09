"""Example: Basic usage of BashTool."""

import asyncio

from bash_tool import create_bash_toolkit
from bash_tool.types import CreateBashToolkitOptions


async def main():
    """Demonstrate basic BashTool usage."""
    # Create toolkit with some files
    toolkit = await create_bash_toolkit(
        CreateBashToolkitOptions(
            files={
                "hello.py": "print('Hello from BashTool!')",
                "data.txt": "line1\nline2\nline3",
            }
        )
    )

    print("=== Bash Tool Example ===")

    # Run a command
    result = await toolkit.tools["bash"].execute({"action": "run", "command": "ls -la"})
    print(f"Files in workspace:\n{result['stdout']}")

    # Run Python script
    result = await toolkit.tools["bash"].execute({"action": "run", "command": "python3 hello.py"})
    print(f"Python output: {result['stdout'].strip()}")

    # Read file via unified bash tool
    read_result = await toolkit.tools["bash"].execute(
        {"action": "read", "path": "data.txt"}
    )
    print(f"File content:\n{read_result['content']}")

    # Write new file via unified bash tool
    await toolkit.tools["bash"].execute(
        {"action": "write", "path": "new.txt", "content": "This is new content"}
    )

    # Verify it was written
    result = await toolkit.tools["bash"].execute({"action": "run", "command": "cat new.txt"})
    print(f"New file content: {result['stdout'].strip()}")

    # Cleanup
    if hasattr(toolkit.sandbox, "cleanup"):
        await toolkit.sandbox.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
