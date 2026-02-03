# Python BashTool

Python implementation of bash execution toolkit for AI agents. Inspired by the TypeScript `bash-tool` project.

## Features

- **Core Tools**: `bash`, `read_file`, `write_file` for AI agent interaction
- **Sandbox Abstraction**: Pluggable backend with default local subprocess implementation
- **File Management**: Upload directories and inline files with glob filtering
- **Prompt Enhancement**: Auto-discover available tools and format-specific hints
- **Hooks**: `on_before_bash_call` / `on_after_bash_call` for security and observability
- **Process Management**: Long-running background processes (optional)
- **Skills**: Loadable skill packages with instructions and scripts (optional)

## Installation

```bash
cd python-impl
pip install -e ".[dev]"
```

## Quick Start

### Basic Usage

```python
import asyncio
from python_bash_tool import create_bash_toolkit

async def main():
    # Create toolkit with inline files
    toolkit = await create_bash_toolkit({
        "files": {
            "hello.py": "print('Hello, World!')"
        }
    })

    # Execute bash command
    result = await toolkit.tools["bash"].execute("python hello.py")
    print(result.stdout)  # Hello, World!

    # Read file
    content = await toolkit.tools["read_file"].execute("hello.py")
    print(content)  # print('Hello, World!')

    # Write file
    await toolkit.tools["write_file"].execute("new.txt", "New content")

asyncio.run(main())
```

### Upload Directory

```python
from python_bash_tool import create_bash_toolkit
from python_bash_tool.types import CreateBashToolkitOptions, UploadDirectorySpec

toolkit = await create_bash_toolkit(
    CreateBashToolkitOptions(
        upload_directory=UploadDirectorySpec(
            source="./my-project",
            include="**/*.py"
        )
    )
)
```

### With Hooks

```python
from python_bash_tool.types import (
    BeforeBashCallInput,
    BeforeBashCallOutput,
    AfterBashCallInput,
    AfterBashCallOutput,
)

# Block dangerous commands
def before_hook(input_data: BeforeBashCallInput) -> BeforeBashCallOutput | None:
    if "rm -rf /" in input_data.command:
        return BeforeBashCallOutput(command="echo 'Blocked dangerous command'")
    return None

# Log commands
def after_hook(input_data: AfterBashCallInput) -> AfterBashCallOutput | None:
    print(f"Command '{input_data.command}' exited with code {input_data.result.exit_code}")
    return None

toolkit = await create_bash_toolkit(
    CreateBashToolkitOptions(
        on_before_bash_call=before_hook,
        on_after_bash_call=after_hook,
    )
)
```

### Process Management (Long-running Tasks)

```python
from python_bash_tool.process_toolkit import create_process_toolkit

toolkit = await create_process_toolkit()

# Start a background process
result = await toolkit.tools["process_start"].execute("python -m http.server 8080")
process_id = result["process_id"]

# Check status
status = await toolkit.tools["process_status"].execute(process_id)
print(status["state"])  # running

# View logs
logs = await toolkit.tools["process_logs"].execute(
    process_id,
    log_command="tail -n 50"
)
print(logs["output"])

# Stop process
await toolkit.tools["process_stop"].execute(process_id)
```

## Project Structure

```
python_bash_tool/
├── __init__.py           # Main exports
├── types.py              # Type definitions and protocols
├── toolkit.py            # create_bash_toolkit factory
├── loader.py             # File loading from disk/inline
├── tools.py              # bash, read_file, write_file tools
├── prompt.py             # Tool discovery and prompt generation
├── process_tools.py      # Long-running process management
├── process_toolkit.py    # Extended toolkit with process tools
├── skills.py             # Skill package parser
├── sandbox/
│   ├── local_subprocess.py    # Default local sandbox
│   ├── local_process.py       # Local sandbox with process support
│   └── process_registry.py    # Process registry and log management
```

## Architecture

### Sandbox Protocol

The `Sandbox` protocol abstracts execution and file operations:

```python
class Sandbox(Protocol):
    async def execute_command(self, command: str, cwd: str | None = None) -> CommandResult: ...
    async def read_file(self, path: str) -> str: ...
    async def write_files(self, files: list[WriteFileSpec]) -> None: ...
```

Implement your own sandbox (e.g., Docker, VM, remote) by implementing this protocol.

### ProcessSandbox Protocol

Extended protocol for long-running processes:

```python
class ProcessSandbox(Sandbox, Protocol):
    async def start_process(self, command: str, ...) -> str: ...
    async def get_process_status(self, process_id: str) -> ProcessStatus: ...
    async def stop_process(self, process_id: str, signal: str) -> None: ...
    ...
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=python_bash_tool

# Run specific test file
pytest tests/test_sandbox.py
```

## Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `destination` | str | "/workspace" | Workspace directory in sandbox |
| `files` | dict | None | Inline files {path: content} |
| `upload_directory` | UploadDirectorySpec | None | Directory to upload from disk |
| `sandbox` | Sandbox | None | Custom sandbox implementation |
| `max_files` | int | 1000 | Maximum files to upload |
| `max_output_length` | int | 30000 | Truncate threshold for command output |
| `max_processes` | int | 10 | Maximum concurrent processes |
| `on_before_bash_call` | callable | None | Hook before command execution |
| `on_after_bash_call` | callable | None | Hook after command execution |
| `prompt_options.tool_prompt` | str | None | Custom tool prompt (disable auto-discovery) |
| `extra_instructions` | str | None | Extra text appended to bash tool description |

## License

MIT
