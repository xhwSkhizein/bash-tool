"""Example: Using hooks for security and logging."""

import asyncio

from bash_tool import create_bash_toolkit
from bash_tool.types import (
    AfterBashCallInput,
    AfterBashCallOutput,
    BeforeBashCallInput,
    BeforeBashCallOutput,
    CommandResult,
    CreateBashToolkitOptions,
)


# Dangerous patterns to block
DANGEROUS_PATTERNS = [
    "rm -rf /",
    "rm -rf ~",
    ":(){ :|:& };:",  # Fork bomb
    "mkfs",
    "dd if=/dev/zero",
]


def security_hook(input_data: BeforeBashCallInput) -> BeforeBashCallOutput | None:
    """Block dangerous commands."""
    command = input_data.command.lower()

    for pattern in DANGEROUS_PATTERNS:
        if pattern in command:
            print(f"BLOCKED dangerous command: {input_data.command}")
            return BeforeBashCallOutput(
                command=f"echo 'Security: Blocked dangerous command containing: {pattern}'"
            )

    # Allow normal commands
    return None


def logging_hook(input_data: AfterBashCallInput) -> None:
    """Log all command executions."""
    cmd = input_data.command
    result = input_data.result

    status = "ok" if result.exit_code == 0 else "failed"
    print(f"{status} [{cmd[:50]}...] -> exit_code={result.exit_code}")

    # Log errors
    if result.stderr:
        print(f"  stderr: {result.stderr[:100]}")


def transform_hook(input_data: AfterBashCallInput) -> AfterBashCallOutput:
    """Transform output - trim whitespace and add metadata."""
    original = input_data.result

    modified = CommandResult(
        stdout=original.stdout.strip(),
        stderr=original.stderr.strip() if original.stderr else "",
        exit_code=original.exit_code,
    )

    return AfterBashCallOutput(result=modified)


async def main():
    """Demonstrate hooks usage."""
    toolkit = await create_bash_toolkit(
        CreateBashToolkitOptions(
            on_before_bash_call=security_hook,
            on_after_bash_call=lambda x: (logging_hook(x), None)[1],
        )
    )

    print("=== Hooks Example ===\n")
    bash = toolkit.tools["bash"]

    # Normal command - should work
    print("1. Normal command:")
    result = await bash.execute({"action": "run", "command": "echo 'Hello World'"})
    print(f"   Output: {result['stdout']}\n")

    # Dangerous command - should be blocked
    print("2. Dangerous command (blocked):")
    result = await bash.execute({"action": "run", "command": "rm -rf / important_data"})
    print(f"   Output: {result['stdout']}\n")

    # Command with stderr
    print("3. Command with error:")
    result = await bash.execute({"action": "run", "command": "cat nonexistent_file.txt"})
    print(f"   Exit code: {result['exit_code']}\n")

    # Cleanup
    if hasattr(toolkit.sandbox, "cleanup"):
        await toolkit.sandbox.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
