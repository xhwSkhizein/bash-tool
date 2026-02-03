---
name: bash-tool
description: Python bash execution toolkit for AI agents. Use this skill when you need to execute shell commands, manage files, run long-running processes, or create sandboxed execution environments in Python projects. Provides bash, read_file, write_file tools with optional hooks for security and observability.
---

# BashTool Skill

Python implementation of bash execution toolkit for AI agents.

## Quick Start

```python
from bash_tool import create_bash_toolkit
from bash_tool.types import CreateBashToolkitOptions

# Basic toolkit
toolkit = await create_bash_toolkit()

# With inline files
toolkit = await create_bash_toolkit(
    CreateBashToolkitOptions(
        files={"script.py": "print('hello')"}
    )
)
```

## Core Tools

| Tool | Usage | Returns |
|------|-------|---------|
| `bash` | `await toolkit.tools["bash"].execute("ls -la")` | `CommandResult(stdout, stderr, exit_code)` |
| `read_file` | `await toolkit.tools["read_file"].execute("path/to/file")` | `str` (file content) |
| `write_file` | `await toolkit.tools["write_file"].execute("path", "content")` | `{"status": "success", "path": ...}` |

## Common Patterns

### Execute Commands

```python
result = await toolkit.tools["bash"].execute("python script.py")
print(result.stdout)  # Command output
print(result.exit_code)  # 0 for success
```

### File Operations

```python
# Write files
await toolkit.tools["write_file"].execute("config.json", '{"key": "value"}')

# Read files
content = await toolkit.tools["read_file"].execute("config.json")
```

### Upload Directory

```python
from bash_tool.types import CreateBashToolkitOptions, UploadDirectorySpec

toolkit = await create_bash_toolkit(
    CreateBashToolkitOptions(
        upload_directory=UploadDirectorySpec(
            source="./my-project",
            include="**/*.py"  # Glob pattern
        )
    )
)
```

### Security Hooks

```python
from bash_tool.types import BeforeBashCallInput, BeforeBashCallOutput

def block_dangerous(input_data: BeforeBashCallInput) -> BeforeBashCallOutput | None:
    if "rm -rf /" in input_data.command:
        return BeforeBashCallOutput(command="echo 'Blocked'")
    return None

toolkit = await create_bash_toolkit(
    CreateBashToolkitOptions(on_before_bash_call=block_dangerous)
)
```

### Process Management

```python
from bash_tool.process_toolkit import create_process_toolkit

toolkit = await create_process_toolkit()

# Start background process
result = await toolkit.tools["process_start"].execute("python -m http.server 8080")
process_id = result["process_id"]

# Check status
status = await toolkit.tools["process_status"].execute(process_id)

# Stop process
await toolkit.tools["process_stop"].execute(process_id)
```

## Key Types

- `CreateBashToolkitOptions` - Configuration for toolkit creation
- `CommandResult` - Result of bash command execution
- `Sandbox` - Protocol for execution backend
- `UploadDirectorySpec` - Directory upload specification

## Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `destination` | "/workspace" | Workspace directory |
| `max_output_length` | 30000 | Truncate threshold |
| `max_files` | 1000 | Max files to upload |
| `max_processes` | 10 | Max concurrent processes |
