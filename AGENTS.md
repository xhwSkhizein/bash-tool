# AGENTS.md

This document is for contributors and agent implementations working inside this repository.
Keep it short, practical, and aligned with the current code.

## 1. Project Map

### Core public entrypoints
- `bash_tool/__init__.py`
  - Public exports used by consumers (`create_bash_toolkit`, types, sandboxes, adapter).
- `bash_tool/factory.py`
  - Toolkit construction (`create_bash_toolkit`, `create_bash_toolkit_sync`).
  - Validates file limits and writes initial inline files into sandbox.
- `bash_tool/tool.py`
  - Unified `BashTool` implementation.
  - Single execution entry with action routing.
- `bash_tool/types.py`
  - Shared dataclasses and protocols (`Sandbox`, `ProcessSandbox`, options, result models).
- `bash_tool/adapter.py`
  - `BashBaseToolAdapter` to bridge unified `BashTool` into BaseTool-style runtimes.

### Sandbox internals
- `bash_tool/sandbox/local.py`
  - Local subprocess sandbox for command execution + file I/O.
  - Path escape protection and timeout handling.
- `bash_tool/sandbox/process.py`
  - Process-capable sandbox extending local sandbox.
  - Adds background process lifecycle APIs.
- `bash_tool/sandbox/registry.py`
  - Process registry and log management (`stdout`/`stderr` files + registry JSON).

### Secondary module
- `bash_tool/skills.py`
  - Utility parser for skill packages (not required by core bash execution path).

### Tests
- `tests/test_tools.py`: unit tests for unified tool behavior.
- `tests/test_process.py`: process lifecycle tests.
- `tests/test_sandbox.py`: sandbox safety and file/command behavior.
- `tests/test_integration.py`: factory and end-to-end creation behavior.
- `tests/test_skills.py`: skill parser tests.

## 2. Coding Style and Conventions

### General
- Target: Python `>=3.10`.
- Keep modules focused and small; prefer explicit data models over implicit dict contracts.
- Prefer async APIs at public execution boundaries.
- Keep default behavior conservative and predictable.

### Unified tool contract (important)
- There is **one** tool name: `bash`.
- Use `BashTool.execute(parameters: dict)` with `action` routing.
- Supported actions today:
  - `run`, `status`, `logs`, `stop`, `list`, `read`, `write`
- Background execution is explicit: `{"action": "run", "detached": true, ...}`.
- Tool responses are dict payloads and should consistently include:
  - `ok` (boolean)
  - `action` (string)
  - action-specific fields (`stdout`, `process_id`, etc.)

### Hook conventions
- Hooks are synchronous callbacks in `CreateBashToolkitOptions`:
  - `on_before_bash_call`
  - `on_after_bash_call`
- Keep hook side effects minimal and deterministic.

### Sandbox conventions
- Never allow file path escape outside workspace.
- Keep timeout behavior explicit for foreground commands.
- Process logs are read from registry-managed files, not in-memory stream caches.

## 3. Common Build/Test Commands

From repo root:

```bash
pip install -e ".[dev]"
pytest -q
pytest --cov=bash_tool
mypy bash_tool
ruff check bash_tool tests
python -m compileall -q bash_tool
```

Run examples:

```bash
python examples/basic.py
python examples/hooks.py
python examples/processes.py
python examples/skills.py
```

## 4. Development Notes, Decisions, and Tradeoffs

### Current decisions
- **Simplified architecture**: removed prompt/loader pipeline and extra toolkit split layers.
- **Single entry API**: all operations are routed through one `bash` tool.
- **Explicit detached mode**: no command-string magic; use `detached=true`.
- **Default sandbox**: `LocalProcessSandbox` for unified foreground/background support.

### Tradeoffs
- This is a local subprocess sandbox, not a hardened isolation boundary.
- Process registry is pragmatic (JSON + local files), not high-availability state management.
- API is optimized for agent ergonomics, not strict shell parity.

### Non-goals (for now)
- Production-grade security guarantees.
- Cross-machine distributed process orchestration.
- Full terminal emulation semantics.

## 5. Documentation and Change Recording Rules

When changing core behavior, update docs in the same PR.

### Must-update files by change type
- Public API changes (`action` schema, return shape, options):
  - `README.md`
  - `AGENTS.md`
  - relevant tests in `tests/`
- Internal architecture or module moves:
  - `AGENTS.md` Project Map
  - `README.md` Architecture/Structure sections
- Safety/behavioral changes in sandbox/process lifecycle:
  - `AGENTS.md` Decisions/Tradeoffs
  - `README.md` Limitations/Safety notes

### Keep AGENTS.md simple
- Only document stable rules and current architecture.
- Avoid historical narrative and long migration notes.
- Prefer small bullet updates over large rewrites.
- If a rule is removed from code, remove it from AGENTS.md in the same change.

### Minimal checklist before merge
- Tests pass (`pytest -q`).
- New/changed behavior is covered by tests.
- README examples match actual code paths.
- AGENTS.md still reflects the current module names and contracts.
