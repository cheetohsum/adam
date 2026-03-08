"""MCP server — exposes AutoDev as MCP tools for Claude Code."""

from __future__ import annotations

import asyncio
import json
import os
import threading
from pathlib import Path

from fastmcp import FastMCP

mcp = FastMCP("AutoDev", description="Autonomous Software Development via Iterative Evaluation")

# State
_loop_task: asyncio.Task | None = None
_loop_thread: threading.Thread | None = None


@mcp.tool()
async def start_autodev(
    program_path: str = "program.md",
    max_iterations: int = 100,
) -> str:
    """Start an autonomous development session.

    Args:
        program_path: Path to program.md (default: program.md)
        max_iterations: Maximum iterations to run (default: 100)
    """
    global _loop_thread

    if _loop_thread and _loop_thread.is_alive():
        return "AutoDev is already running. Use stop_autodev() first."

    from run import run_loop

    def _run():
        asyncio.run(run_loop(
            program_path=Path(program_path),
            max_iterations=max_iterations,
        ))

    _loop_thread = threading.Thread(target=_run, daemon=True)
    _loop_thread.start()

    return f"AutoDev started with program={program_path}, max_iterations={max_iterations}"


@mcp.tool()
async def get_status() -> str:
    """Get the current status of the AutoDev session.

    Returns current iteration, best score, task states, and recent history.
    """
    from run import RESULTS_FILE, TASKS_FILE, load_history, load_tasks

    history = load_history()
    tasks_data = load_tasks()

    status = {
        "running": _loop_thread is not None and _loop_thread.is_alive(),
        "total_iterations": len(history),
        "best_score": max((float(h.get("composite", 0)) for h in history), default=0.0),
    }

    if history:
        last = history[-1]
        status["last_iteration"] = {
            "iteration": last.get("iteration"),
            "task_id": last.get("task_id"),
            "composite": last.get("composite"),
            "kept": last.get("kept"),
        }

    # Task summary
    tasks = tasks_data.get("tasks", [])
    status["tasks"] = {
        "total": len(tasks),
        "backlog": sum(1 for t in tasks if t.get("status") == "backlog"),
        "in_progress": sum(1 for t in tasks if t.get("status") == "in_progress"),
        "done": sum(1 for t in tasks if t.get("status") == "done"),
        "blocked": sum(1 for t in tasks if t.get("status") == "blocked"),
    }

    return json.dumps(status, indent=2)


@mcp.tool()
async def get_results(last_n: int = 10) -> str:
    """Get recent iteration results.

    Args:
        last_n: Number of recent results to return (default: 10)
    """
    from run import load_history

    history = load_history()
    recent = history[-last_n:] if history else []
    return json.dumps(recent, indent=2, default=str)


@mcp.tool()
async def stop_autodev() -> str:
    """Stop the AutoDev session gracefully after the current iteration."""
    from run import stop

    stop()
    return "Stop signal sent. AutoDev will finish the current iteration and stop."


@mcp.tool()
async def set_program(content: str) -> str:
    """Update program.md content. Changes take effect on the next iteration.

    Args:
        content: New content for program.md
    """
    from run import PROGRAM_FILE

    PROGRAM_FILE.write_text(content, encoding="utf-8")
    return "program.md updated. Changes will take effect on the next iteration."


@mcp.tool()
async def get_tasks() -> str:
    """Get all tasks with their current states (kanban data)."""
    from run import load_tasks

    return json.dumps(load_tasks(), indent=2)


@mcp.tool()
async def pause_autodev() -> str:
    """Pause the AutoDev loop. The current iteration will complete."""
    from run import pause

    pause()
    return "AutoDev paused. Use resume_autodev() to continue."


@mcp.tool()
async def resume_autodev() -> str:
    """Resume a paused AutoDev loop."""
    from run import resume

    resume()
    return "AutoDev resumed."


if __name__ == "__main__":
    mcp.run()
