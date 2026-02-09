"""Example: Long-running process management."""

import asyncio

from bash_tool import create_bash_toolkit
from bash_tool.types import CreateBashToolkitOptions


async def main():
    """Demonstrate process management capabilities."""
    print("=== Process Management Example ===\n")

    toolkit = await create_bash_toolkit(
        CreateBashToolkitOptions(max_processes=5)
    )
    bash = toolkit.tools["bash"]

    # Start a background HTTP server
    print("1. Starting background server...")
    result = await bash.execute(
        {
            "action": "run",
            "command": "python3 -m http.server 8888",
            "detached": True,
        }
    )

    if not result["ok"]:
        print(f"Failed to start: {result.get('error')}")
        return

    server_id = result["process_id"]
    print(f"   Started server with process_id: {server_id}\n")

    # Wait a moment for server to start
    await asyncio.sleep(1)

    # Check status
    print("2. Checking server status...")
    status = await bash.execute({"action": "status", "process_id": server_id})
    print(f"   State: {status['state']}")
    if status.get('started_at'):
        print(f"   Started at: {status['started_at']}\n")

    # View logs (combined stdout+stderr)
    print("3. Server logs (tail -n 5):")
    logs = await bash.execute(
        {
            "action": "logs",
            "process_id": server_id,
            "log_command": "tail -n 5",
        }
    )
    print(f"   {logs['output'] or '(no output yet)'}\n")

    # Start another process
    print("4. Starting counter process...")
    counter_result = await bash.execute(
        {
            "action": "run",
            "command": "bash -c 'for i in {1..10}; do echo \"Count: $i\"; sleep 1; done'",
            "detached": True,
        }
    )
    counter_id = counter_result["process_id"]
    print(f"   Started counter with process_id: {counter_id}\n")

    # List all processes
    print("5. Listing all processes:")
    processes = await bash.execute({"action": "list", "state": "all"})
    for proc in processes["processes"]:
        print(f"   - {proc['process_id']}: {proc['state']} ({proc['command'][:40]}...)")
    print()

    # Wait and check counter logs
    await asyncio.sleep(2)
    print("6. Counter logs:")
    logs = await bash.execute(
        {
            "action": "logs",
            "process_id": counter_id,
            "log_command": "tail -n 3",
        }
    )
    print(f"   {logs['output']}\n")

    # Stop the server
    print("7. Stopping server...")
    stop_result = await bash.execute({"action": "stop", "process_id": server_id})
    print(f"   Stopped: {stop_result['ok']}\n")

    # Check server status again
    print("8. Checking server status after stop:")
    status = await bash.execute({"action": "status", "process_id": server_id})
    print(f"   State: {status['state']}")
    if status.get('exit_code') is not None:
        print(f"   Exit code: {status['exit_code']}\n")

    # Clean up remaining processes
    print("9. Cleaning up remaining processes...")
    processes = await bash.execute({"action": "list", "state": "running"})
    for proc in processes["processes"]:
        await bash.execute({"action": "stop", "process_id": proc["process_id"], "force": True})
        print(f"   Stopped: {proc['process_id']}")

    print("\nDone!")

    # Cleanup
    if hasattr(toolkit.sandbox, "cleanup"):
        await toolkit.sandbox.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
