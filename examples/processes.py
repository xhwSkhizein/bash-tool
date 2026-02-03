"""Example: Long-running process management."""

import asyncio

from python_bash_tool.process_toolkit import create_process_toolkit
from python_bash_tool.types import CreateBashToolkitOptions


async def main():
    """Demonstrate process management capabilities."""
    print("=== Process Management Example ===\n")

    toolkit = await create_process_toolkit(
        CreateBashToolkitOptions(max_processes=5)
    )

    # Start a background HTTP server
    print("1. Starting background server...")
    result = await toolkit.tools["process_start"].execute(
        "python3 -m http.server 8888"
    )

    if not result["success"]:
        print(f"Failed to start: {result.get('error')}")
        return

    server_id = result["process_id"]
    print(f"   Started server with process_id: {server_id}\n")

    # Wait a moment for server to start
    await asyncio.sleep(1)

    # Check status
    print("2. Checking server status...")
    status = await toolkit.tools["process_status"].execute(server_id)
    print(f"   State: {status['state']}")
    if status.get('started_at'):
        print(f"   Started at: {status['started_at']}\n")

    # View logs (combined stdout+stderr)
    print("3. Server logs (tail -n 5):")
    logs = await toolkit.tools["process_logs"].execute(
        server_id,
        log_command="tail -n 5"
    )
    print(f"   {logs['output'] or '(no output yet)'}\n")

    # Start another process
    print("4. Starting counter process...")
    counter_result = await toolkit.tools["process_start"].execute(
        "bash -c 'for i in {1..10}; do echo \"Count: $i\"; sleep 1; done'"
    )
    counter_id = counter_result["process_id"]
    print(f"   Started counter with process_id: {counter_id}\n")

    # List all processes
    print("5. Listing all processes:")
    processes = await toolkit.tools["process_list"].execute("all")
    for proc in processes["processes"]:
        print(f"   - {proc['process_id']}: {proc['state']} ({proc['command'][:40]}...)")
    print()

    # Wait and check counter logs
    await asyncio.sleep(2)
    print("6. Counter logs:")
    logs = await toolkit.tools["process_logs"].execute(
        counter_id,
        log_command="tail -n 3"
    )
    print(f"   {logs['output']}\n")

    # Stop the server
    print("7. Stopping server...")
    stop_result = await toolkit.tools["process_stop"].execute(server_id)
    print(f"   Stopped: {stop_result['success']}\n")

    # Check server status again
    print("8. Checking server status after stop:")
    status = await toolkit.tools["process_status"].execute(server_id)
    print(f"   State: {status['state']}")
    if status.get('exit_code') is not None:
        print(f"   Exit code: {status['exit_code']}\n")

    # Clean up remaining processes
    print("9. Cleaning up remaining processes...")
    processes = await toolkit.tools["process_list"].execute("running")
    for proc in processes["processes"]:
        await toolkit.tools["process_stop"].execute(proc["process_id"], force=True)
        print(f"   Stopped: {proc['process_id']}")

    print("\nDone!")

    # Cleanup
    if hasattr(toolkit.sandbox, 'cleanup'):
        await toolkit.sandbox.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
