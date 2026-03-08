"""Feedback-driven repair agent — uses evaluation results to fix specific issues."""

from __future__ import annotations

import json
import os
from pathlib import Path

import anthropic

MODEL = os.getenv("AUTODEV_MODEL", "claude-sonnet-4-6")
MAX_TOKENS = 16384


def improve(
    workspace: Path,
    program: dict,
    task: dict,
    eval_result: dict,
    mcp_tools: list[dict] | None = None,
    mcp_call_handler=None,
) -> str:
    """Run the repair agent to fix issues found during evaluation.

    This agent does NOT add new features — it only fixes issues identified
    by the evaluation harness, working through them in priority order:
    errors → functionality → accessibility → visual.

    Args:
        workspace: Path to the workspace directory.
        program: Parsed program.md contents.
        task: The task being worked on.
        eval_result: Structured evaluation result from evaluate.py.
        mcp_tools: Additional tools from MCP servers.
        mcp_call_handler: Async callable for MCP tool routing.

    Returns:
        Summary of what was fixed.
    """
    from develop import BUILTIN_TOOLS, _handle_builtin_tool

    client = anthropic.Anthropic()

    # Build the issue report
    console_errors = eval_result.get("console_errors", [])
    failing_interactions = eval_result.get("failing_interactions", [])
    visual_issues = eval_result.get("visual_issues", [])
    a11y_violations = eval_result.get("accessibility_violations", [])
    structure_issues = eval_result.get("structure_issues", [])
    performance_issues = eval_result.get("performance_issues", [])
    scores = eval_result.get("scores", {})

    # Priority-ordered issue sections
    issue_sections = []

    if console_errors:
        issue_sections.append(
            "## CRITICAL: Console Errors (fix these FIRST)\n"
            + "\n".join(f"- {e}" for e in console_errors[:10])
        )

    if failing_interactions:
        issue_sections.append(
            "## Failing Interactions\n"
            + "\n".join(
                f"- Element `{i.get('element', i.get('selector', '?'))}`: {i.get('issue', i.get('error', 'failed'))}"
                for i in failing_interactions[:10]
            )
        )

    if a11y_violations:
        issue_sections.append(
            "## Accessibility Violations\n"
            + "\n".join(
                f"- [{v.get('rule', '?')}] `{v.get('element', '?')}`: {v.get('details', '')}"
                for v in (a11y_violations if isinstance(a11y_violations, list) else [a11y_violations])
            )
        )

    if visual_issues:
        issue_sections.append(
            "## Visual Issues\n"
            + "\n".join(f"- {i}" for i in (visual_issues if isinstance(visual_issues, list) else [visual_issues]))
        )

    if structure_issues:
        issue_sections.append(
            "## Structure Issues\n"
            + "\n".join(f"- {i}" for i in structure_issues)
        )

    if performance_issues:
        issue_sections.append(
            "## Performance Issues\n"
            + "\n".join(f"- {i}" for i in performance_issues)
        )

    if not issue_sections:
        return "No issues to fix — evaluation passed clean."

    scores_text = "\n".join(f"- {dim}: {val:.2f}" for dim, val in scores.items())

    system = f"""You are a software repair agent. Your ONLY job is to fix specific issues
found during automated evaluation. You do NOT add new features.

## Current Task
**{task['title']}**: {task['description']}

## Evaluation Scores
{scores_text}

## Issues Found (in priority order — fix from top to bottom)
{"".join(issue_sections)}

## Instructions
- Fix the issues listed above, starting with the most critical (errors first)
- Do NOT add new features or make unrelated changes
- Read the relevant files first to understand the current code
- Make minimal, targeted fixes
- If a console error references a specific file and line, go fix that exact location
- For visual issues, adjust CSS/styles
- For accessibility issues, add ARIA attributes, labels, alt text as needed
- For structure issues, refactor if needed but keep changes minimal"""

    # Build message with screenshot if available
    user_content = []
    screenshot_b64 = eval_result.get("screenshot_b64", "")
    if screenshot_b64:
        user_content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": screenshot_b64,
            },
        })
        user_content.append({
            "type": "text",
            "text": "Above is the screenshot from evaluation. Fix the issues listed in the system prompt. Start by reading the relevant files.",
        })
    else:
        user_content.append({
            "type": "text",
            "text": "Fix the issues listed in the system prompt. Start by reading the relevant files.",
        })

    # Combine tools
    all_tools = list(BUILTIN_TOOLS)
    if mcp_tools:
        all_tools.extend(mcp_tools)

    messages = [{"role": "user", "content": user_content}]

    summary_parts = []
    for _turn in range(30):  # max 30 tool-use turns for repair
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=system,
            tools=all_tools,
            messages=messages,
        )

        assistant_content = response.content
        messages.append({"role": "assistant", "content": assistant_content})

        if response.stop_reason == "end_turn":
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

                builtin_names = {t["name"] for t in BUILTIN_TOOLS}
                if tool_name in builtin_names:
                    result = _handle_builtin_tool(tool_name, tool_input, workspace)
                elif "__" in tool_name and mcp_call_handler:
                    server_name, mcp_tool_name = tool_name.split("__", 1)
                    import asyncio
                    result = asyncio.get_event_loop().run_until_complete(
                        mcp_call_handler(server_name, mcp_tool_name, tool_input)
                    )
                else:
                    result = f"Error: Unknown tool: {tool_name}"

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(result),
                })

        if tool_results:
            messages.append({"role": "user", "content": tool_results})
        else:
            break

    return "\n".join(summary_parts) or "Repair iteration completed."
