"""FastAPI backend for the React GUI — bridges the dashboard and the orchestrator."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from run import (
    PROGRAM_FILE,
    RESULTS_FILE,
    TASKS_FILE,
    WORKSPACE,
    add_event_listener,
    load_history,
    load_tasks,
    parse_program,
    remove_event_listener,
    save_tasks,
)

app = FastAPI(title="AutoDev API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

_loop_task: asyncio.Task | None = None
_ws_connections: list[WebSocket] = []


async def _broadcast(event_type: str, data: dict):
    """Send an event to all connected WebSocket clients."""
    message = json.dumps({"type": event_type, "data": data})
    dead = []
    for ws in _ws_connections:
        try:
            await ws.send_text(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _ws_connections.remove(ws)


def _sync_broadcast(event_type: str, data: dict):
    """Sync wrapper for broadcasting (called from run.py event listeners)."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(_broadcast(event_type, data))
        else:
            loop.run_until_complete(_broadcast(event_type, data))
    except RuntimeError:
        pass  # No event loop available


# Register as event listener for run.py events
add_event_listener(_sync_broadcast)


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _ws_connections.append(ws)
    try:
        while True:
            # Keep connection alive, receive any client messages
            data = await ws.receive_text()
            # Client can send commands like {"action": "ping"}
            msg = json.loads(data)
            if msg.get("action") == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        pass
    finally:
        if ws in _ws_connections:
            _ws_connections.remove(ws)


# ---------------------------------------------------------------------------
# REST endpoints
# ---------------------------------------------------------------------------


@app.get("/status")
async def get_status():
    """Current status: iteration, best score, running state."""
    history = load_history()
    tasks_data = load_tasks()
    tasks = tasks_data.get("tasks", [])

    best_score = max((float(h.get("composite", 0)) for h in history), default=0.0)
    running = _loop_task is not None and not _loop_task.done()

    return {
        "running": running,
        "paused": False,
        "iteration": len(history),
        "best_score": best_score,
        "task_counts": {
            "total": len(tasks),
            "backlog": sum(1 for t in tasks if t.get("status") == "backlog"),
            "in_progress": sum(1 for t in tasks if t.get("status") in ("in_progress", "evaluating", "improving")),
            "done": sum(1 for t in tasks if t.get("status") == "done"),
            "blocked": sum(1 for t in tasks if t.get("status") == "blocked"),
        },
    }


@app.get("/history")
async def get_history():
    """Full results.tsv parsed as JSON."""
    return load_history()


@app.get("/program")
async def get_program():
    """Read program.md."""
    if PROGRAM_FILE.exists():
        return {"content": PROGRAM_FILE.read_text(encoding="utf-8")}
    return {"content": ""}


@app.put("/program")
async def update_program(body: dict):
    """Update program.md content."""
    content = body.get("content", "")
    PROGRAM_FILE.write_text(content, encoding="utf-8")
    return {"ok": True}


@app.post("/start")
async def start_loop(body: dict = None):
    """Start the autonomous loop."""
    global _loop_task
    from run import run_loop

    if _loop_task and not _loop_task.done():
        return JSONResponse({"error": "Already running"}, status_code=409)

    max_iter = (body or {}).get("max_iterations", 100)
    program_path = Path((body or {}).get("program_path", "program.md"))

    _loop_task = asyncio.create_task(run_loop(program_path, max_iter))
    return {"ok": True, "message": "AutoDev loop started"}


@app.post("/stop")
async def stop_loop():
    """Stop after current iteration."""
    from run import stop
    stop()
    return {"ok": True, "message": "Stop signal sent"}


@app.post("/pause")
async def pause_loop():
    from run import pause
    pause()
    return {"ok": True}


@app.post("/resume")
async def resume_loop():
    from run import resume
    resume()
    return {"ok": True}


# ---------------------------------------------------------------------------
# Task endpoints
# ---------------------------------------------------------------------------


@app.get("/tasks")
async def get_tasks():
    """All tasks with current state (kanban data)."""
    return load_tasks()


@app.put("/tasks/{task_id}")
async def update_task(task_id: str, body: dict):
    """Update a task (reorder, edit, change state)."""
    tasks_data = load_tasks()
    for task in tasks_data.get("tasks", []):
        if task["id"] == task_id:
            task.update(body)
            break
    else:
        return JSONResponse({"error": "Task not found"}, status_code=404)

    save_tasks(tasks_data)
    await _broadcast("task_state_change", {"task_id": task_id, **body})
    return {"ok": True}


@app.post("/tasks")
async def add_task(body: dict):
    """Add a custom task."""
    tasks_data = load_tasks()
    tasks = tasks_data.get("tasks", [])

    # Generate ID
    max_id = 0
    for t in tasks:
        try:
            num = int(t["id"].split("-")[1])
            max_id = max(max_id, num)
        except (IndexError, ValueError):
            pass

    new_task = {
        "id": f"task-{max_id + 1}",
        "title": body.get("title", "New task"),
        "description": body.get("description", ""),
        "priority": body.get("priority", 5),
        "depends_on": body.get("depends_on", []),
        "status": "backlog",
        "score": None,
        "iteration_attempts": 0,
    }
    tasks.append(new_task)
    tasks_data["tasks"] = tasks
    save_tasks(tasks_data)
    return new_task


@app.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """Remove a task."""
    tasks_data = load_tasks()
    tasks_data["tasks"] = [t for t in tasks_data.get("tasks", []) if t["id"] != task_id]
    save_tasks(tasks_data)
    return {"ok": True}


@app.post("/tasks/decompose")
async def decompose_tasks():
    """Re-run goal decomposition."""
    from develop import decompose_goal

    program = parse_program()
    tasks = decompose_goal(program)
    tasks_data = {"tasks": tasks, "task_history": []}
    save_tasks(tasks_data)
    return tasks_data


# ---------------------------------------------------------------------------
# Workspace endpoints
# ---------------------------------------------------------------------------


@app.get("/workspace/files")
async def workspace_files():
    """File tree of workspace."""
    if not WORKSPACE.exists():
        return {"files": []}

    def _tree(path: Path, prefix: str = "") -> list[dict]:
        items = []
        for item in sorted(path.iterdir()):
            if item.name.startswith(".") or item.name == "node_modules":
                continue
            rel = str(item.relative_to(WORKSPACE)).replace("\\", "/")
            if item.is_dir():
                items.append({
                    "name": item.name,
                    "path": rel,
                    "type": "directory",
                    "children": _tree(item),
                })
            else:
                items.append({
                    "name": item.name,
                    "path": rel,
                    "type": "file",
                    "size": item.stat().st_size,
                })
        return items

    return {"files": _tree(WORKSPACE)}


@app.get("/workspace/file")
async def workspace_file(path: str):
    """Read a workspace file."""
    target = WORKSPACE / path
    if not target.exists() or not target.is_file():
        return JSONResponse({"error": "File not found"}, status_code=404)
    try:
        content = target.read_text(encoding="utf-8")
        return {"path": path, "content": content}
    except Exception:
        return JSONResponse({"error": "Cannot read file (binary?)"}, status_code=400)


@app.get("/screenshots/{iteration}")
async def get_screenshot(iteration: int):
    """Evaluation screenshots for an iteration."""
    # Screenshots are stored in eval results; return from history
    history = load_history()
    for h in history:
        if int(h.get("iteration", 0)) == iteration:
            return {"iteration": iteration, "found": True}
    return {"iteration": iteration, "found": False}


@app.get("/mcp/servers")
async def mcp_servers():
    """Connected MCP servers and their tools."""
    program = parse_program()
    servers = program.get("mcp_servers", [])
    return {"servers": servers}


# ---------------------------------------------------------------------------
# Static files (built React app)
# ---------------------------------------------------------------------------

gui_dist = Path("gui/dist")
if gui_dist.exists():
    app.mount("/", StaticFiles(directory=str(gui_dist), html=True), name="gui")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
