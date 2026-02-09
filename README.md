# python-bash-tool

> Personal toy project for experimenting with agent-friendly bash tooling.
>
> **Not production-ready.** This project uses local subprocess execution and does not provide hardened sandbox isolation.

Python implementation of a unified bash tool for AI/agent workflows.
The design goal is a small, predictable API surface: one tool, one execute entry, explicit actions.

## Status

- Stage: early alpha / toy project
- Intended use: local experiments, prototyping, integration spikes
- Not suitable for: untrusted multi-tenant production workloads

## Why this project

Most agent toolkits split shell/file/process operations into many tools with inconsistent arguments.
This project intentionally collapses everything into one tool (`bash`) with a common action schema.

## Core Design

### 1. Single tool entry

All capabilities are routed through:

```python
await toolkit.tools["bash"].execute({...})
```

Actions:
- `run`: foreground command or background process (`detached=True`)
- `status`: process status lookup
- `logs`: process log inspection
- `stop`: process termination
- `list`: process listing
- `read`: file read
- `write`: file write

### 2. Explicit background mode

No command-string flags like `-d`.
Background execution is explicit and typed:

```python
{"action": "run", "command": "python -m http.server 8080", "detached": True}
```

### 3. Minimal architecture

Core runtime is intentionally compact:

- `bash_tool/factory.py`: toolkit creation and optional seed file writes
- `bash_tool/tool.py`: unified action router and tool contract
- `bash_tool/sandbox/local.py`: local command/file sandbox
- `bash_tool/sandbox/process.py`: process lifecycle support
- `bash_tool/sandbox/registry.py`: process metadata + logs
- `bash_tool/adapter.py`: BaseTool-style adapter for external agent frameworks

## Installation

```bash
pip install -e ".[dev]"
```

## Quick Start

```python
import asyncio
from bash_tool import create_bash_toolkit
from bash_tool.types import CreateBashToolkitOptions


async def main() -> None:
    toolkit = await create_bash_toolkit(
        CreateBashToolkitOptions(
            files={"hello.py": "print('hello')"}
        )
    )
    bash = toolkit.tools["bash"]

    run_result = await bash.execute({"action": "run", "command": "python3 hello.py"})
    print(run_result["stdout"])

    await bash.execute({"action": "write", "path": "notes.txt", "content": "demo"})
    read_result = await bash.execute({"action": "read", "path": "notes.txt"})
    print(read_result["content"])


asyncio.run(main())
```

## Process Example

```python
bash = toolkit.tools["bash"]

start = await bash.execute(
    {
        "action": "run",
        "command": "python3 -m http.server 8888",
        "detached": True,
    }
)
process_id = start["process_id"]

status = await bash.execute({"action": "status", "process_id": process_id})
logs = await bash.execute({"action": "logs", "process_id": process_id, "log_command": "tail -n 50"})
await bash.execute({"action": "stop", "process_id": process_id})
```

## API Highlights

### Factory

- `create_bash_toolkit(options: CreateBashToolkitOptions | None = None)`
- `create_bash_toolkit_sync(options: CreateBashToolkitOptions | None = None)`

### `CreateBashToolkitOptions`

- `files: dict[str, str | bytes] | None`
- `sandbox: Sandbox | None`
- `destination: str | None`
- `max_files: int`
- `max_processes: int`
- `max_output_length: int`
- `extra_instructions: str | None`
- `on_before_bash_call`, `on_after_bash_call`

### Tool request schema (conceptual)

```python
{
  "action": "run|status|logs|stop|list|read|write",
  "command": "...",
  "detached": False,
  "process_id": "...",
  "path": "...",
  "content": "...",
  ...
}
```

## Development

```bash
pytest -q
pytest --cov=bash_tool
mypy bash_tool
ruff check bash_tool tests
python -m compileall -q bash_tool
```

## Limitations and Known Gaps

- Local subprocess sandbox is not a secure isolation boundary.
- Process management uses local JSON/file-based registry, not durable distributed state.
- No built-in policy engine for command allow/deny; hooks are user-provided.
- Error shapes are pragmatic and may evolve.

## What still needs work

- Stronger security model (container/VM isolation backends)
- Richer policy and auditing primitives
- Better cross-platform process semantics and observability
- More robust API versioning and compatibility guarantees

## Contributing

This is a personal learning project, but issues and PRs are welcome.
Please keep changes small, tested, and consistent with `AGENTS.md`.

## License

MIT
