"""Orchestrator — the autonomous development loop.

Parses program.md, manages git, connects MCP servers, runs the
DEVELOP → EVALUATE → IMPROVE → RE-EVALUATE → DECIDE cycle.
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MAX_ITERATIONS = int(os.getenv("AUTODEV_MAX_ITERATIONS", "100"))
WORKSPACE = Path("workspace")
RESULTS_FILE = Path("results.tsv")
TASKS_FILE = Path("tasks.json")
PROGRAM_FILE = Path("program.md")

# Global state for graceful shutdown and WebSocket events
_running = True
_paused = False
_event_listeners: list = []  # callables that receive (event_type, data)


def add_event_listener(listener):
    _event_listeners.append(listener)


def remove_event_listener(listener):
    if listener in _event_listeners:
        _event_listeners.remove(listener)


def _emit(event_type: str, data: dict):
    """Push event to all listeners (WebSocket connections via api.py)."""
    for listener in _event_listeners:
        try:
            listener(event_type, data)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# program.md parser
# ---------------------------------------------------------------------------


def parse_program(path: Path = PROGRAM_FILE) -> dict:
    """Parse program.md into a structured dict."""
    text = path.read_text(encoding="utf-8")
    program: dict = {
        "goal": "",
        "requirements": [],
        "tech_stack": "auto",
        "quality_criteria": [],
        "weights": {},
        "constraints": [],
        "mcp_servers": [],
        "models": {},
    }

    current_section = None
    in_comment = False
    for line in text.split("\n"):
        stripped = line.strip()

        # Track multi-line HTML comments
        if "<!--" in stripped:
            if "-->" not in stripped or stripped.index("<!--") < stripped.index("-->"):
                in_comment = True
            if "-->" in stripped and stripped.index("-->") > stripped.index("<!--"):
                in_comment = False
            continue
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            continue

        # Section headers
        if stripped.startswith("## Goal"):
            current_section = "goal"
            continue
        elif stripped.startswith("## Requirements"):
            current_section = "requirements"
            continue
        elif stripped.startswith("## Tech Stack"):
            current_section = "tech_stack"
            continue
        elif stripped.startswith("## Quality Criteria"):
            current_section = "quality_criteria"
            continue
        elif stripped.startswith("## Evaluation Priorities"):
            current_section = "weights"
            continue
        elif stripped.startswith("## Constraints"):
            current_section = "constraints"
            continue
        elif stripped.startswith("## Model"):
            current_section = "model"
            continue
        elif stripped.startswith("## MCP Servers"):
            current_section = "mcp_servers"
            continue
        elif stripped.startswith("## "):
            current_section = None
            continue

        # Skip empty lines
        if not stripped:
            continue

        if current_section == "goal" and stripped:
            if program["goal"]:
                program["goal"] += " " + stripped
            else:
                program["goal"] = stripped
        elif current_section == "requirements" and stripped.startswith("- "):
            program["requirements"].append(stripped[2:])
        elif current_section == "tech_stack" and stripped:
            program["tech_stack"] = stripped
        elif current_section == "quality_criteria" and stripped.startswith("- "):
            program["quality_criteria"].append(stripped[2:])
        elif current_section == "weights" and stripped.startswith("- "):
            # Parse "- Functionality: 40%"
            match = re.match(r"-\s*(\w+):\s*(\d+)%", stripped)
            if match:
                dim = match.group(1).lower()
                program["weights"][dim] = int(match.group(2)) / 100
        elif current_section == "constraints" and stripped.startswith("- "):
            program["constraints"].append(stripped[2:])
        elif current_section == "model":
            # "- develop: ollama/qwen3:32b" or bare "ollama/qwen3:32b"
            role_match = re.match(r"-\s*(\w+):\s*(.+)", stripped)
            if role_match:
                program["models"][role_match.group(1).lower()] = role_match.group(2).strip()
            elif stripped and not stripped.startswith("#"):
                program["models"]["default"] = stripped

    # Parse MCP servers from code fence
    mcp_match = re.search(r"```mcp-servers\s*\n(.*?)```", text, re.DOTALL)
    if mcp_match:
        try:
            program["mcp_servers"] = json.loads(mcp_match.group(1))
        except json.JSONDecodeError:
            pass

    return program


# ---------------------------------------------------------------------------
# Git operations
# ---------------------------------------------------------------------------


def _git(cmd: str, cwd: Path = WORKSPACE) -> str:
    """Run a git command in the workspace."""
    result = subprocess.run(
        f"git {cmd}",
        shell=True,
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )
    return result.stdout + result.stderr


def git_init():
    """Initialize git in workspace if not already."""
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    if not (WORKSPACE / ".git").exists():
        _git("init")
        _git("add -A")
        _git('commit -m "Initial empty workspace" --allow-empty')


def git_snapshot(message: str = "Pre-iteration snapshot"):
    """Commit current state."""
    _git("add -A")
    result = _git(f'commit -m "{message}" --allow-empty')
    return result


def git_revert():
    """Revert to the last commit."""
    _git("checkout -- .")
    _git("clean -fd")


def git_tag(tag: str):
    """Tag the current commit."""
    _git(f"tag {tag}")


# ---------------------------------------------------------------------------
# Dev server management
# ---------------------------------------------------------------------------


def _detect_server(workspace: Path) -> tuple[str | None, int]:
    """Detect what kind of dev server to start. Returns (command, port)."""
    if (workspace / "package.json").exists():
        pkg = json.loads((workspace / "package.json").read_text(encoding="utf-8"))
        scripts = pkg.get("scripts", {})
        if "dev" in scripts:
            return "npm run dev", 5173
        if "start" in scripts:
            return "npm start", 3000

    if (workspace / "vite.config.ts").exists() or (workspace / "vite.config.js").exists():
        return "npx vite --port 5173", 5173

    # Simple HTML file — use Python's http.server
    html_files = list(workspace.glob("*.html"))
    if html_files:
        return "python -m http.server 8080", 8080

    return None, 0


def start_server(workspace: Path) -> tuple[subprocess.Popen | None, str | None]:
    """Start the dev server. Returns (process, url)."""
    cmd, port = _detect_server(workspace)
    if not cmd:
        return None, None

    proc = subprocess.Popen(
        cmd,
        shell=True,
        cwd=str(workspace),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    # Give server time to start
    time.sleep(3)

    # Check if it's still running
    if proc.poll() is not None:
        # Server died, try to read output for debugging
        stdout, stderr = proc.communicate(timeout=5)
        print(f"  Server failed to start: {stderr.decode()[:500]}")
        return None, None

    return proc, f"http://localhost:{port}"


def stop_server(proc: subprocess.Popen | None):
    """Stop the dev server."""
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# MCP server connection
# ---------------------------------------------------------------------------


async def connect_mcp_servers(configs: list[dict]) -> tuple[list[dict], dict]:
    """Connect to MCP servers and aggregate their tools.

    Returns:
        (tools_list, sessions_dict) where tools_list is Claude-API-formatted
        tool definitions with namespaced names, and sessions_dict maps
        server_name -> ClientSession.
    """
    if not configs:
        return [], {}

    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        print("  Warning: mcp package not available, skipping MCP servers")
        return [], {}

    all_tools = []
    sessions = {}

    for config in configs:
        name = config.get("name", "unknown")
        command = config.get("command", "")
        args = config.get("args", [])
        env = config.get("env", None)

        try:
            server_params = StdioServerParameters(
                command=command,
                args=args,
                env=env,
            )
            # Note: In production, these would be kept alive for the session.
            # For now, we connect and discover tools, then keep sessions open.
            transport = stdio_client(server_params)
            read_stream, write_stream = await transport.__aenter__()
            session = ClientSession(read_stream, write_stream)
            await session.__aenter__()
            await session.initialize()

            # List tools from this server
            tools_result = await session.list_tools()
            for tool in tools_result.tools:
                namespaced_name = f"{name}__{tool.name}"
                all_tools.append({
                    "name": namespaced_name,
                    "description": f"[{name}] {tool.description or ''}",
                    "input_schema": tool.inputSchema if hasattr(tool, 'inputSchema') else {"type": "object", "properties": {}},
                })

            sessions[name] = session
            print(f"  Connected to MCP server: {name} ({len(tools_result.tools)} tools)")
        except Exception as e:
            print(f"  Failed to connect to MCP server '{name}': {e}")

    return all_tools, sessions


async def call_mcp_tool(sessions: dict, server_name: str, tool_name: str, arguments: dict) -> str:
    """Route a tool call to the correct MCP session."""
    session = sessions.get(server_name)
    if not session:
        return f"Error: No MCP session for server '{server_name}'"

    try:
        result = await session.call_tool(tool_name, arguments)
        # Extract text content from result
        if hasattr(result, "content"):
            parts = []
            for item in result.content:
                if hasattr(item, "text"):
                    parts.append(item.text)
            return "\n".join(parts) if parts else str(result)
        return str(result)
    except Exception as e:
        return f"Error calling MCP tool {server_name}__{tool_name}: {e}"


# ---------------------------------------------------------------------------
# Task management
# ---------------------------------------------------------------------------


def load_tasks() -> dict:
    """Load tasks from tasks.json."""
    if TASKS_FILE.exists():
        return json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    return {"tasks": [], "task_history": []}


def save_tasks(data: dict):
    """Save tasks to tasks.json."""
    TASKS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def select_next_task(tasks_data: dict) -> dict | None:
    """Pick the highest-priority unblocked task from BACKLOG.

    Respects dependency order: a task is only selectable if all its
    dependencies are in 'done' state.
    """
    tasks = tasks_data.get("tasks", [])
    done_ids = {t["id"] for t in tasks if t.get("status") == "done"}

    candidates = []
    for task in tasks:
        if task.get("status") != "backlog":
            continue
        deps = task.get("depends_on", [])
        if all(d in done_ids for d in deps):
            candidates.append(task)

    if not candidates:
        return None

    # Sort by priority (lower = higher priority)
    candidates.sort(key=lambda t: t.get("priority", 999))
    return candidates[0]


def update_task_status(tasks_data: dict, task_id: str, new_status: str, **extra):
    """Update a task's status and log the change."""
    for task in tasks_data.get("tasks", []):
        if task["id"] == task_id:
            task["status"] = new_status
            for k, v in extra.items():
                task[k] = v
            break

    tasks_data.setdefault("task_history", []).append({
        "task_id": task_id,
        "action": f"moved_to_{new_status}",
        "timestamp": datetime.now().isoformat(),
        **extra,
    })

    save_tasks(tasks_data)
    _emit("task_state_change", {"task_id": task_id, "status": new_status, **extra})


# ---------------------------------------------------------------------------
# Results logging
# ---------------------------------------------------------------------------


def load_history() -> list[dict]:
    """Load iteration history from results.tsv."""
    if not RESULTS_FILE.exists():
        return []
    rows = []
    with open(RESULTS_FILE, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            # Convert numeric fields
            for key in ("iteration", "composite", "functionality", "visual",
                        "performance", "accessibility", "structure", "errors",
                        "post_improve_composite"):
                if key in row and row[key]:
                    try:
                        row[key] = float(row[key])
                    except ValueError:
                        pass
            rows.append(row)
    return rows


def log_result(iteration: int, task_id: str, scores: dict, post_scores: dict | None,
               kept: bool, summary: str):
    """Append an iteration result to results.tsv."""
    file_exists = RESULTS_FILE.exists()
    with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as f:
        fieldnames = [
            "iteration", "timestamp", "task_id", "composite",
            "functionality", "visual", "performance", "accessibility",
            "structure", "errors", "post_improve_composite",
            "post_functionality", "post_visual", "post_performance",
            "post_accessibility", "post_structure", "post_errors",
            "kept", "summary",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        if not file_exists:
            writer.writeheader()

        post = post_scores or {}
        writer.writerow({
            "iteration": iteration,
            "timestamp": datetime.now().isoformat(),
            "task_id": task_id,
            "composite": f"{scores.get('composite', 0):.3f}",
            "functionality": f"{scores.get('functionality', 0):.3f}",
            "visual": f"{scores.get('visual', 0):.3f}",
            "performance": f"{scores.get('performance', 0):.3f}",
            "accessibility": f"{scores.get('accessibility', 0):.3f}",
            "structure": f"{scores.get('structure', 0):.3f}",
            "errors": f"{scores.get('errors', 0):.3f}",
            "post_improve_composite": f"{post.get('composite', '')}" if post else "",
            "post_functionality": f"{post.get('functionality', '')}" if post else "",
            "post_visual": f"{post.get('visual', '')}" if post else "",
            "post_performance": f"{post.get('performance', '')}" if post else "",
            "post_accessibility": f"{post.get('accessibility', '')}" if post else "",
            "post_structure": f"{post.get('structure', '')}" if post else "",
            "post_errors": f"{post.get('errors', '')}" if post else "",
            "kept": kept,
            "summary": summary[:200],
        })


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------


async def run_loop(
    program_path: Path = PROGRAM_FILE,
    max_iterations: int = MAX_ITERATIONS,
):
    """Run the autonomous development loop."""
    global _running, _paused

    from develop import decompose_goal, develop
    from evaluate import evaluate
    from improve import improve

    print("=" * 60)
    print("  AutoDev — Autonomous Software Development")
    print("=" * 60)

    # 1. Parse program.md
    program = parse_program(program_path)
    print(f"\nGoal: {program['goal']}")
    print(f"Tech stack: {program['tech_stack']}")

    # 2. Initialize workspace and git
    git_init()
    print(f"Workspace: {WORKSPACE.resolve()}")

    # 3. Connect MCP servers
    mcp_tools, mcp_sessions = await connect_mcp_servers(program.get("mcp_servers", []))
    if mcp_tools:
        print(f"MCP tools available: {len(mcp_tools)}")

    async def mcp_handler(server_name, tool_name, arguments):
        return await call_mcp_tool(mcp_sessions, server_name, tool_name, arguments)

    # 4. Decompose goal into tasks (or load existing)
    tasks_data = load_tasks()
    if not tasks_data.get("tasks"):
        print("\nDecomposing goal into tasks...")
        tasks = decompose_goal(program)
        tasks_data = {"tasks": tasks, "task_history": []}
        save_tasks(tasks_data)
        print(f"Created {len(tasks)} tasks:")
        for t in tasks:
            print(f"  [{t['id']}] {t['title']} (priority: {t['priority']})")
    else:
        print(f"\nResuming with {len(tasks_data['tasks'])} existing tasks")

    # 5. Load history for crash recovery
    history = load_history()
    start_iteration = len(history) + 1
    best_score = max((float(h.get("composite", 0)) for h in history), default=0.0)
    print(f"Starting from iteration {start_iteration}, best score: {best_score:.3f}")

    # 6. Main loop
    for iteration in range(start_iteration, start_iteration + max_iterations):
        if not _running:
            print("\nStopping: received stop signal")
            break

        while _paused:
            await asyncio.sleep(1)

        # Re-read program.md each iteration (allows live human adjustment)
        program = parse_program(program_path)

        # Select next task
        task = select_next_task(tasks_data)
        if task is None:
            # Check if all tasks are done
            all_done = all(t.get("status") == "done" for t in tasks_data["tasks"])
            if all_done:
                print("\nAll tasks completed! 🎉")
                break
            else:
                print("\nNo unblocked tasks available. Check for blocked/dependency issues.")
                break

        print(f"\n{'─' * 60}")
        print(f"Iteration {iteration} | Task: {task['title']}")
        print(f"{'─' * 60}")

        _emit("iteration_start", {
            "iteration": iteration,
            "task_id": task["id"],
            "task_title": task["title"],
        })

        # --- STEP 2: Move task to IN PROGRESS ---
        update_task_status(tasks_data, task["id"], "in_progress", iteration=iteration)

        # --- STEP 3: SNAPSHOT ---
        git_snapshot(f"Pre-iteration {iteration}: {task['title']}")

        # --- STEP 4: DEVELOP ---
        print("  DEVELOP...")
        dev_summary = develop(
            WORKSPACE, program, task, history,
            mcp_tools=mcp_tools,
            mcp_call_handler=mcp_handler,
        )
        print(f"  → {dev_summary[:100]}")
        _emit("agent_activity", {"phase": "develop", "summary": dev_summary[:200]})

        # --- STEP 5: SERVE ---
        print("  SERVE...")
        server_proc, server_url = start_server(WORKSPACE)
        if server_url:
            print(f"  → Server running at {server_url}")
        else:
            print("  → No server detected (will use non-web evaluation)")

        # --- STEP 6: EVALUATE ---
        print("  EVALUATE...")
        update_task_status(tasks_data, task["id"], "evaluating", iteration=iteration)
        eval_result = await evaluate(WORKSPACE, program, task, server_url)
        pre_scores = eval_result.get("scores", {})
        pre_composite = eval_result.get("composite", 0)
        print(f"  → Pre-improve composite: {pre_composite:.3f}")
        for dim, val in pre_scores.items():
            print(f"    {dim}: {val:.2f}")

        _emit("evaluation_result", {
            "iteration": iteration,
            "task_id": task["id"],
            "phase": "pre_improve",
            "scores": pre_scores,
            "composite": pre_composite,
        })

        # --- STEP 7: IMPROVE ---
        print("  IMPROVE...")
        update_task_status(tasks_data, task["id"], "improving", iteration=iteration)
        improve_summary = improve(
            WORKSPACE, program, task, eval_result,
            mcp_tools=mcp_tools,
            mcp_call_handler=mcp_handler,
        )
        print(f"  → {improve_summary[:100]}")
        _emit("agent_activity", {"phase": "improve", "summary": improve_summary[:200]})

        # --- STEP 8: RE-EVALUATE ---
        print("  RE-EVALUATE...")
        post_eval = await evaluate(WORKSPACE, program, task, server_url)
        post_scores = post_eval.get("scores", {})
        post_composite = post_eval.get("composite", 0)
        print(f"  → Post-improve composite: {post_composite:.3f}")
        for dim, val in post_scores.items():
            print(f"    {dim}: {val:.2f}")

        _emit("improvement_result", {
            "iteration": iteration,
            "task_id": task["id"],
            "phase": "post_improve",
            "scores": post_scores,
            "composite": post_composite,
            "delta": post_composite - pre_composite,
        })

        # Stop server
        stop_server(server_proc)

        # --- STEP 9: DECIDE ---
        final_score = max(pre_composite, post_composite)
        final_scores = post_scores if post_composite >= pre_composite else pre_scores

        kept = final_score > best_score or final_score >= 0.3  # Keep if any improvement or above minimum
        if kept:
            git_snapshot(f"Iteration {iteration}: {task['title']} (score: {final_score:.3f})")
            if final_score > best_score:
                best_score = final_score
                git_tag(f"best-v{iteration}")
            print(f"  → KEPT (score: {final_score:.3f}, best: {best_score:.3f})")

            # Move task based on score
            task["iteration_attempts"] = task.get("iteration_attempts", 0) + 1
            if final_score > 0.7:
                update_task_status(tasks_data, task["id"], "done",
                                   score=final_score, iteration=iteration)
            else:
                update_task_status(tasks_data, task["id"], "backlog",
                                   score=final_score, iteration=iteration)
        else:
            git_revert()
            task["iteration_attempts"] = task.get("iteration_attempts", 0) + 1
            if task["iteration_attempts"] >= 3:
                update_task_status(tasks_data, task["id"], "blocked",
                                   score=final_score, iteration=iteration)
                print(f"  → BLOCKED after {task['iteration_attempts']} attempts")
            else:
                update_task_status(tasks_data, task["id"], "backlog",
                                   score=final_score, iteration=iteration)
                print(f"  → DISCARDED (score: {final_score:.3f}, best: {best_score:.3f})")

        # --- STEP 10: LOG ---
        log_result(
            iteration=iteration,
            task_id=task["id"],
            scores={"composite": pre_composite, **pre_scores},
            post_scores={"composite": post_composite, **post_scores} if post_scores else None,
            kept=kept,
            summary=dev_summary[:200],
        )

        history.append({
            "iteration": iteration,
            "task_id": task["id"],
            "composite": final_score,
            "kept": kept,
            **final_scores,
        })

        # --- STEP 11: EMIT ---
        _emit("iteration_complete", {
            "iteration": iteration,
            "task_id": task["id"],
            "pre_composite": pre_composite,
            "post_composite": post_composite,
            "final_score": final_score,
            "kept": kept,
            "best_score": best_score,
        })

        print(f"  Iteration {iteration} complete. Best: {best_score:.3f}")

    print(f"\n{'=' * 60}")
    print(f"  AutoDev complete. Best score: {best_score:.3f}")
    print(f"  Results: {RESULTS_FILE}")
    print(f"{'=' * 60}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def stop():
    """Signal the loop to stop."""
    global _running
    _running = False


def pause():
    global _paused
    _paused = True


def resume():
    global _paused
    _paused = False


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="AutoDev — Autonomous Software Development")
    parser.add_argument("--program", type=str, default="program.md", help="Path to program.md")
    parser.add_argument("--max-iterations", type=int, default=MAX_ITERATIONS)
    args = parser.parse_args()

    # Handle Ctrl+C gracefully
    def handler(sig, frame):
        print("\nGraceful shutdown requested...")
        stop()

    signal.signal(signal.SIGINT, handler)

    asyncio.run(run_loop(
        program_path=Path(args.program),
        max_iterations=args.max_iterations,
    ))


if __name__ == "__main__":
    main()
