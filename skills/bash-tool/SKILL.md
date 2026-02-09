---
name: bash-tool
description: Python bash execution toolkit for AI agents. Use this skill when you need to execute shell commands, manage files, run long-running processes, or create sandboxed execution environments in Python projects. Provides a single unified bash tool entry.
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

## Core Tool

| Tool | Usage | Returns |
|------|-------|---------|
| `bash` | `await toolkit.tools["bash"].execute({...})` | `dict` with `ok`, `action`, and action-specific fields |

## Common Patterns

### Execute Commands

```python
result = await toolkit.tools["bash"].execute(
    {"action": "run", "command": "python script.py"}
)
print(result["stdout"])  # Command output
print(result["exit_code"])  # 0 for success
```

### File Operations

```python
await toolkit.tools["bash"].execute(
    {"action": "write", "path": "config.json", "content": '{"key": "value"}'}
)
result = await toolkit.tools["bash"].execute(
    {"action": "read", "path": "config.json"}
)
content = result["content"]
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
toolkit = await create_bash_toolkit()
bash = toolkit.tools["bash"]

# Start background process
result = await bash.execute(
    {
        "action": "run",
        "command": "python -m http.server 8080",
        "detached": True,
    }
)
process_id = result["process_id"]

# Check status
status = await bash.execute({"action": "status", "process_id": process_id})

# Stop process
await bash.execute({"action": "stop", "process_id": process_id})
```

## Key Types

- `CreateBashToolkitOptions` - Configuration for toolkit creation
- `Sandbox` - Protocol for execution backend

## Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `destination` | "/workspace" | Workspace directory |
| `max_output_length` | 30000 | Truncate threshold |
| `max_files` | 1000 | Max files to upload |
| `max_processes` | 10 | Max concurrent processes |
