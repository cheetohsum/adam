"""Builder agent — Claude API tool-use loop for developing software."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import anthropic

MODEL = os.getenv("AUTODEV_MODEL", "claude-sonnet-4-6")
MAX_TOKENS = 16384


# ---------------------------------------------------------------------------
# Built-in filesystem tools (always available, no MCP needed)
# ---------------------------------------------------------------------------

BUILTIN_TOOLS = [
    {
        "name": "read_file",
        "description": "Read the contents of a file at the given path relative to the workspace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative file path"}
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file at the given path relative to the workspace. Creates parent directories as needed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative file path"},
                "content": {"type": "string", "description": "File content to write"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "list_directory",
        "description": "List files and directories at the given path relative to the workspace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path (default: '.')",
                    "default": ".",
                }
            },
        },
    },
    {
        "name": "run_command",
        "description": "Run a shell command in the workspace directory. Use for installing dependencies, running build tools, etc.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute"}
            },
            "required": ["command"],
        },
    },
]


def _handle_builtin_tool(name: str, input_data: dict, workspace: Path) -> str:
    """Execute a built-in tool and return the result as a string."""
    if name == "read_file":
        target = workspace / input_data["path"]
        if not target.exists():
            return f"Error: File not found: {input_data['path']}"
        try:
            return target.read_text(encoding="utf-8")
        except Exception as e:
            return f"Error reading file: {e}"

    elif name == "write_file":
        target = workspace / input_data["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(input_data["content"], encoding="utf-8")
        return f"Successfully wrote {len(input_data['content'])} chars to {input_data['path']}"

    elif name == "list_directory":
        target = workspace / input_data.get("path", ".")
        if not target.exists():
            return f"Error: Directory not found: {input_data.get('path', '.')}"
        entries = []
        for item in sorted(target.iterdir()):
            prefix = "[dir] " if item.is_dir() else "      "
            entries.append(f"{prefix}{item.name}")
        return "\n".join(entries) if entries else "(empty directory)"

    elif name == "run_command":
        try:
            result = subprocess.run(
                input_data["command"],
                shell=True,
                cwd=str(workspace),
                capture_output=True,
                text=True,
                timeout=120,
            )
            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += ("\n" if output else "") + result.stderr
            if result.returncode != 0:
                output += f"\n(exit code: {result.returncode})"
            return output or "(no output)"
        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 120 seconds"
        except Exception as e:
            return f"Error running command: {e}"

    return f"Error: Unknown tool: {name}"


# ---------------------------------------------------------------------------
# Goal decomposition
# ---------------------------------------------------------------------------


def decompose_goal(program: dict) -> list[dict]:
    """Use Claude to decompose the goal from program.md into discrete tasks.

    Returns a list of task dicts with id, title, description, priority, depends_on.
    """
    client = anthropic.Anthropic()

    goal = program.get("goal", "")
    requirements = program.get("requirements", [])
    tech_stack = program.get("tech_stack", "auto")

    prompt = f"""You are a software architect. Decompose this project goal into discrete,
concrete, testable development tasks. Each task should be a single unit of work that
can be independently built and evaluated.

## Goal
{goal}

## Requirements
{chr(10).join(f'- {r}' for r in requirements)}

## Tech Stack
{tech_stack}

Return a JSON array of tasks. Each task must have:
- "id": "task-N" (sequential)
- "title": Short descriptive title
- "description": What to implement, acceptance criteria, specific details
- "priority": 1 (highest) to 5 (lowest) — lower number = do first
- "depends_on": Array of task IDs this task depends on (empty if none)

Order tasks so foundational work (scaffolding, setup) comes first.
Keep tasks focused — each should be completable in one development iteration.
Aim for 5-15 tasks depending on project complexity.

Return ONLY the JSON array, no other text."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    text = response.content[0].text
    # Extract JSON from response (handle markdown code blocks)
    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()

    tasks = json.loads(text)
    # Ensure required fields
    for task in tasks:
        task.setdefault("status", "backlog")
        task.setdefault("score", None)
        task.setdefault("iteration_attempts", 0)
    return tasks


# ---------------------------------------------------------------------------
# Main develop function
# ---------------------------------------------------------------------------


def develop(
    workspace: Path,
    program: dict,
    task: dict,
    history: list[dict],
    mcp_tools: list[dict] | None = None,
    mcp_call_handler=None,
) -> str:
    """Run the builder agent for one iteration on a specific task.

    Args:
        workspace: Path to the workspace directory.
        program: Parsed program.md contents.
        task: The specific task to work on.
        history: List of previous iteration results.
        mcp_tools: Additional tools from MCP servers.
        mcp_call_handler: Async callable(server_name, tool_name, arguments) -> result.

    Returns:
        Summary of what was done.
    """
    client = anthropic.Anthropic()

    goal = program.get("goal", "")
    requirements = program.get("requirements", [])
    tech_stack = program.get("tech_stack", "auto")
    constraints = program.get("constraints", [])

    # Build history summary
    history_text = ""
    if history:
        recent = history[-5:]
        history_text = "\n## Recent Iteration History\n"
        for h in recent:
            history_text += (
                f"- Iteration {h.get('iteration', '?')}: "
                f"composite={h.get('composite', '?'):.2f}, "
                f"task={h.get('task_id', '?')}, "
                f"kept={h.get('kept', '?')}\n"
            )

    # Find lowest scoring dimension from last iteration to focus on
    focus_hint = ""
    if history:
        last = history[-1]
        dims = {
            "functionality": last.get("functionality", 1),
            "visual": last.get("visual", 1),
            "performance": last.get("performance", 1),
            "accessibility": last.get("accessibility", 1),
            "structure": last.get("structure", 1),
            "errors": last.get("errors", 1),
        }
        lowest = min(dims, key=dims.get)
        focus_hint = f"\n**Strategy**: The lowest scoring dimension is '{lowest}' ({dims[lowest]:.2f}). Focus improvements there.\n"

    system = f"""You are an expert software developer building an application autonomously.
You work in the workspace directory and have access to file system tools and shell commands.

## Goal
{goal}

## Requirements
{chr(10).join(f'- {r}' for r in requirements)}

## Tech Stack
{tech_stack}

## Constraints
{chr(10).join(f'- {c}' for c in constraints)}
{history_text}
{focus_hint}

## Current Task
**{task['title']}**: {task['description']}

## Instructions
- Focus ONLY on the current task described above
- Write clean, working code
- Install any dependencies needed via run_command
- If this is the first task, set up the project structure
- Test your changes by running the app if possible
- Make one focused improvement per iteration
- Prefer simple, working solutions over complex ones"""

    # Combine tools
    all_tools = list(BUILTIN_TOOLS)
    if mcp_tools:
        all_tools.extend(mcp_tools)

    messages = [
        {
            "role": "user",
            "content": f"Work on this task: {task['title']}\n\n{task['description']}\n\nUse the tools to implement this in the workspace.",
        }
    ]

    # Tool-use loop
    summary_parts = []
    for _turn in range(50):  # max 50 tool-use turns
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=all_tools,
            messages=messages,
        )

        # Process response
        assistant_content = response.content
        messages.append({"role": "assistant", "content": assistant_content})

        if response.stop_reason == "end_turn":
            # Agent is done
            for block in assistant_content:
                if hasattr(block, "text"):
                    summary_parts.append(block.text)
            break

        # Handle tool use
        tool_results = []
        for block in assistant_content:
            if block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input

                # Check if it's a built-in tool
                builtin_names = {t["name"] for t in BUILTIN_TOOLS}
                if tool_name in builtin_names:
                    result = _handle_builtin_tool(tool_name, tool_input, workspace)
                elif "__" in tool_name and mcp_call_handler:
                    # MCP tool — route via handler
                    server_name, mcp_tool_name = tool_name.split("__", 1)
                    import asyncio

                    result = asyncio.get_event_loop().run_until_complete(
                        mcp_call_handler(server_name, mcp_tool_name, tool_input)
                    )
                else:
                    result = f"Error: Unknown tool: {tool_name}"

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": str(result),
                    }
                )

        if tool_results:
            messages.append({"role": "user", "content": tool_results})
        else:
            break

    return "\n".join(summary_parts) or "Development iteration completed."
