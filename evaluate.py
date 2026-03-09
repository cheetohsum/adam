"""Evaluation harness — Playwright + Claude Vision scoring.

This module is IMMUTABLE during autonomous operation. It provides objective
quality metrics that the agent cannot game by modifying the evaluator.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import time
from pathlib import Path

from llm import chat_completion, resolve_model, supports_vision


# ---------------------------------------------------------------------------
# Scoring helpers
# ---------------------------------------------------------------------------


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _parse_weights(program: dict) -> dict[str, float]:
    """Parse evaluation weights from program.md config."""
    defaults = {
        "functionality": 0.40,
        "visual": 0.25,
        "performance": 0.15,
        "accessibility": 0.10,
        "structure": 0.05,
        "errors": 0.05,
    }
    weights = program.get("weights", {})
    result = {}
    for dim, default in defaults.items():
        val = weights.get(dim, default)
        if isinstance(val, str):
            val = float(val.strip().rstrip("%")) / 100
        result[dim] = float(val)
    # Normalize so they sum to 1
    total = sum(result.values())
    if total > 0:
        result = {k: v / total for k, v in result.items()}
    return result


# ---------------------------------------------------------------------------
# Individual dimension evaluators
# ---------------------------------------------------------------------------


def _evaluate_functionality(page_content: str, console_logs: list[str], task: dict | None, interactions: list[dict]) -> tuple[float, list[dict]]:
    """Score functionality based on page content, console, and interactions."""
    issues = []
    score = 1.0

    # Check if page has meaningful content
    if not page_content or len(page_content.strip()) < 10:
        score -= 0.5
        issues.append({"type": "no_content", "detail": "Page has no meaningful content"})

    # Check for JavaScript errors in console
    errors = [log for log in console_logs if "error" in log.lower() or "exception" in log.lower()]
    if errors:
        penalty = min(0.3, len(errors) * 0.1)
        score -= penalty
        for err in errors[:5]:
            issues.append({"type": "console_error", "detail": err})

    # Check interactions
    for interaction in interactions:
        if not interaction.get("success", True):
            score -= 0.15
            issues.append({
                "type": "failing_interaction",
                "element": interaction.get("selector", "unknown"),
                "issue": interaction.get("error", "interaction failed"),
            })

    return _clamp(score), issues


def _evaluate_visual_with_vision(screenshot_b64: str, program: dict, task: dict | None) -> tuple[float, list[str]]:
    """Use an LLM with vision to rate visual quality of a screenshot."""
    model = resolve_model(program, "evaluate")

    if not supports_vision(model):
        return 0.5, [f"Vision evaluation skipped: {model} does not support image inputs"]

    criteria = program.get("quality_criteria", [
        "The UI must be visually polished and responsive",
        "Layout should be clean and well-organized",
        "Typography and spacing should be consistent",
    ])

    task_context = ""
    if task:
        task_context = f"\nThe current task being evaluated: {task.get('title', '')}: {task.get('description', '')}"

    response = chat_completion(
        model=model,
        max_tokens=1024,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": screenshot_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": f"""Rate the visual quality of this web application screenshot on a scale of 0.0 to 1.0.

Quality criteria:
{chr(10).join(f'- {c}' for c in criteria)}
{task_context}

Consider:
- Layout and spacing
- Color scheme and contrast
- Typography quality
- Visual consistency
- Responsiveness (does it look like it adapts well?)
- Overall polish level

Respond with ONLY a JSON object:
{{"score": 0.X, "issues": ["issue 1", "issue 2"]}}""",
                    },
                ],
            }
        ],
    )

    text = response.content[0].text
    try:
        # Extract JSON from response
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            data = json.loads(match.group())
            return _clamp(data.get("score", 0.5)), data.get("issues", [])
    except (json.JSONDecodeError, AttributeError):
        pass
    return 0.5, ["Could not parse visual evaluation"]


def _evaluate_performance(perf_data: dict | None) -> tuple[float, list[str]]:
    """Score performance based on window.performance data."""
    issues = []
    if not perf_data:
        return 0.5, ["No performance data available"]

    load_time = perf_data.get("load_time_ms", 5000)
    score = 1.0

    if load_time > 5000:
        score = 0.2
        issues.append(f"Very slow load time: {load_time}ms")
    elif load_time > 3000:
        score = 0.4
        issues.append(f"Slow load time: {load_time}ms")
    elif load_time > 2000:
        score = 0.6
        issues.append(f"Load time above 2s target: {load_time}ms")
    elif load_time > 1000:
        score = 0.8
    else:
        score = 1.0

    # DOM size penalty
    dom_size = perf_data.get("dom_nodes", 0)
    if dom_size > 3000:
        score -= 0.2
        issues.append(f"Large DOM: {dom_size} nodes")
    elif dom_size > 1500:
        score -= 0.1
        issues.append(f"Moderately large DOM: {dom_size} nodes")

    return _clamp(score), issues


def _evaluate_accessibility(aria_snapshot: str, page_content: str) -> tuple[float, list[dict]]:
    """Score accessibility based on ARIA snapshot and page structure."""
    violations = []
    score = 1.0

    # Check for heading structure
    if "<h1" not in page_content.lower() and "heading" not in aria_snapshot.lower():
        score -= 0.15
        violations.append({
            "rule": "heading-structure",
            "element": "page",
            "details": "No h1 heading found",
        })

    # Check for images without alt text
    img_count = page_content.lower().count("<img")
    alt_count = page_content.lower().count("alt=")
    if img_count > 0 and alt_count < img_count:
        score -= 0.15
        violations.append({
            "rule": "image-alt",
            "element": "img",
            "details": f"{img_count - alt_count} images missing alt text",
        })

    # Check for buttons/links without accessible names
    if "button" in page_content.lower():
        # Simple heuristic: buttons should have text content
        empty_buttons = len(re.findall(r"<button[^>]*>\s*</button>", page_content, re.IGNORECASE))
        if empty_buttons:
            score -= 0.1 * min(3, empty_buttons)
            violations.append({
                "rule": "button-name",
                "element": "button",
                "details": f"{empty_buttons} buttons without text content",
            })

    # Check ARIA snapshot for landmarks
    if aria_snapshot:
        has_nav = "navigation" in aria_snapshot.lower()
        has_main = "main" in aria_snapshot.lower()
        if not has_nav and not has_main:
            score -= 0.1
            violations.append({
                "rule": "landmark-regions",
                "element": "page",
                "details": "No navigation or main landmark regions",
            })

    # Check for form labels
    input_count = page_content.lower().count("<input")
    label_count = page_content.lower().count("<label")
    aria_label_count = page_content.lower().count("aria-label")
    if input_count > 0 and (label_count + aria_label_count) < input_count:
        score -= 0.15
        violations.append({
            "rule": "form-labels",
            "element": "input",
            "details": f"{input_count - label_count - aria_label_count} inputs without labels",
        })

    return _clamp(score), violations


def _evaluate_structure(workspace: Path) -> tuple[float, list[str]]:
    """Score code structure — file organization, no giant files."""
    issues = []
    score = 1.0

    # Count files
    code_files = []
    for ext in (".html", ".css", ".js", ".jsx", ".ts", ".tsx", ".py", ".vue", ".svelte"):
        code_files.extend(workspace.rglob(f"*{ext}"))

    # Filter out node_modules
    code_files = [f for f in code_files if "node_modules" not in str(f)]

    if not code_files:
        return 0.0, ["No code files found in workspace"]

    # Check for giant files (>500 lines)
    for f in code_files:
        try:
            lines = f.read_text(encoding="utf-8").count("\n")
            if lines > 500:
                score -= 0.1
                issues.append(f"Large file: {f.name} ({lines} lines)")
            elif lines > 300:
                score -= 0.05
                issues.append(f"Growing file: {f.name} ({lines} lines)")
        except Exception:
            pass

    # Check for some separation of concerns
    has_html = any(f.suffix in (".html",) for f in code_files)
    has_css = any(f.suffix in (".css",) for f in code_files)
    has_js = any(f.suffix in (".js", ".jsx", ".ts", ".tsx") for f in code_files)

    if has_html and not has_css and not has_js:
        # All in one file is OK for small projects
        pass
    elif len(code_files) == 1:
        total_lines = 0
        try:
            total_lines = code_files[0].read_text(encoding="utf-8").count("\n")
        except Exception:
            pass
        if total_lines > 200:
            score -= 0.2
            issues.append("All code in a single file; consider splitting")

    return _clamp(score), issues


def _evaluate_errors(console_logs: list[str]) -> tuple[float, list[str]]:
    """Score based on console error count."""
    errors = [
        log for log in console_logs
        if any(level in log.lower() for level in ("error", "exception", "uncaught", "failed"))
    ]

    if not errors:
        return 1.0, []

    # Penalty per error, capped
    penalty = min(1.0, len(errors) * 0.2)
    return _clamp(1.0 - penalty), errors[:10]


# ---------------------------------------------------------------------------
# Playwright-based evaluation
# ---------------------------------------------------------------------------


async def _run_playwright_evaluation(url: str, workspace: Path, task: dict | None) -> dict:
    """Run Playwright to gather page data for evaluation."""
    from playwright.async_api import async_playwright

    result = {
        "page_content": "",
        "console_logs": [],
        "screenshot_b64": "",
        "perf_data": None,
        "aria_snapshot": "",
        "interactions": [],
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 720})

        # Collect console messages
        page.on("console", lambda msg: result["console_logs"].append(
            f"[{msg.type}] {msg.text}"
        ))

        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            result["console_logs"].append(f"[error] Navigation failed: {e}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=15000)
            except Exception:
                await browser.close()
                return result

        # Wait for content to render
        await page.wait_for_timeout(2000)

        # Get page content
        result["page_content"] = await page.content()

        # Take screenshot
        screenshot_bytes = await page.screenshot(full_page=True)
        result["screenshot_b64"] = base64.b64encode(screenshot_bytes).decode()

        # Get performance data
        try:
            perf = await page.evaluate("""() => {
                const timing = performance.timing;
                return {
                    load_time_ms: timing.loadEventEnd - timing.navigationStart,
                    dom_nodes: document.querySelectorAll('*').length,
                    dom_content_loaded_ms: timing.domContentLoadedEventEnd - timing.navigationStart,
                };
            }""")
            result["perf_data"] = perf
        except Exception:
            pass

        # Get ARIA snapshot (accessibility tree summary)
        try:
            aria = await page.evaluate("""() => {
                const walk = (el, depth = 0) => {
                    const indent = '  '.repeat(depth);
                    const role = el.getAttribute('role') || el.tagName.toLowerCase();
                    const label = el.getAttribute('aria-label') || el.textContent?.slice(0, 50) || '';
                    let result = indent + role;
                    if (label) result += ': ' + label.trim();
                    result += '\\n';
                    for (const child of el.children) {
                        result += walk(child, depth + 1);
                    }
                    return result;
                };
                return walk(document.body);
            }""")
            result["aria_snapshot"] = aria[:5000]  # Cap at 5KB
        except Exception:
            pass

        # Test basic interactions
        try:
            # Try clicking buttons
            buttons = await page.query_selector_all("button")
            for btn in buttons[:5]:
                try:
                    is_visible = await btn.is_visible()
                    if is_visible:
                        text = await btn.text_content()
                        await btn.click(timeout=3000)
                        result["interactions"].append({
                            "selector": f"button:{text}",
                            "success": True,
                        })
                except Exception as e:
                    result["interactions"].append({
                        "selector": "button",
                        "success": False,
                        "error": str(e)[:200],
                    })

            # Try clicking links
            links = await page.query_selector_all("a[href]")
            for link in links[:3]:
                try:
                    is_visible = await link.is_visible()
                    if is_visible:
                        text = await link.text_content()
                        result["interactions"].append({
                            "selector": f"a:{text}",
                            "success": True,
                        })
                except Exception as e:
                    result["interactions"].append({
                        "selector": "a",
                        "success": False,
                        "error": str(e)[:200],
                    })
        except Exception:
            pass

        await browser.close()

    return result


# ---------------------------------------------------------------------------
# CLI / non-web evaluation fallback
# ---------------------------------------------------------------------------


def _evaluate_cli(workspace: Path, task: dict | None) -> dict:
    """Evaluate a non-web project (CLI app, library, etc.)."""
    scores = {
        "functionality": 0.5,
        "visual": 0.5,  # N/A for CLI, give neutral score
        "performance": 0.8,
        "accessibility": 0.5,  # N/A
        "structure": 0.5,
        "errors": 1.0,
    }
    feedback: dict = {
        "console_errors": [],
        "failing_interactions": [],
        "visual_issues": [],
        "accessibility_violations": [],
        "screenshot_b64": "",
        "scores": scores,
    }

    # Try to find and run a main entry point
    for entry in ("main.py", "app.py", "index.js", "main.js", "main.ts"):
        entry_path = workspace / entry
        if entry_path.exists():
            try:
                cmd = "python" if entry.endswith(".py") else "node"
                result = subprocess.run(
                    [cmd, str(entry_path)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    cwd=str(workspace),
                )
                if result.returncode == 0:
                    scores["functionality"] = 0.8
                    scores["errors"] = 1.0
                else:
                    scores["functionality"] = 0.3
                    scores["errors"] = 0.5
                    feedback["console_errors"].append(result.stderr[:500])
            except subprocess.TimeoutExpired:
                scores["functionality"] = 0.4
                feedback["console_errors"].append("Process timed out")
            except Exception as e:
                feedback["console_errors"].append(str(e))
            break

    # Evaluate structure regardless
    struct_score, struct_issues = _evaluate_structure(workspace)
    scores["structure"] = struct_score
    feedback["structure_issues"] = struct_issues

    return feedback


# ---------------------------------------------------------------------------
# Main evaluate function
# ---------------------------------------------------------------------------


async def evaluate(
    workspace: Path,
    program: dict,
    task: dict | None = None,
    server_url: str | None = None,
) -> dict:
    """Run the full evaluation harness.

    Args:
        workspace: Path to the workspace directory.
        program: Parsed program.md contents.
        task: The specific task being evaluated (optional).
        server_url: URL of the running dev server (if any).

    Returns:
        Evaluation result dict with scores and structured feedback.
    """
    weights = _parse_weights(program)

    if server_url:
        # Web evaluation via Playwright
        pw_data = await _run_playwright_evaluation(server_url, workspace, task)

        # Score each dimension
        func_score, func_issues = _evaluate_functionality(
            pw_data["page_content"],
            pw_data["console_logs"],
            task,
            pw_data["interactions"],
        )
        visual_score, visual_issues = _evaluate_visual_with_vision(
            pw_data["screenshot_b64"], program, task
        ) if pw_data["screenshot_b64"] else (0.3, ["No screenshot available"])

        perf_score, perf_issues = _evaluate_performance(pw_data["perf_data"])
        a11y_score, a11y_violations = _evaluate_accessibility(
            pw_data["aria_snapshot"], pw_data["page_content"]
        )
        struct_score, struct_issues = _evaluate_structure(workspace)
        error_score, error_list = _evaluate_errors(pw_data["console_logs"])

        scores = {
            "functionality": func_score,
            "visual": visual_score,
            "performance": perf_score,
            "accessibility": a11y_score,
            "structure": struct_score,
            "errors": error_score,
        }

        # Compute composite
        composite = sum(scores[dim] * weights[dim] for dim in scores)

        # Gather console errors
        console_errors = [
            log for log in pw_data["console_logs"]
            if any(level in log.lower() for level in ("error", "exception", "uncaught"))
        ]

        return {
            "scores": scores,
            "composite": composite,
            "console_errors": console_errors,
            "failing_interactions": [
                i for i in pw_data["interactions"] if not i.get("success", True)
            ],
            "visual_issues": visual_issues if isinstance(visual_issues, list) else [],
            "accessibility_violations": a11y_violations,
            "structure_issues": struct_issues,
            "performance_issues": perf_issues,
            "screenshot_b64": pw_data["screenshot_b64"],
        }
    else:
        # Non-web fallback
        result = _evaluate_cli(workspace, task)
        scores = result.get("scores", {})
        composite = sum(scores.get(dim, 0.5) * weights[dim] for dim in weights)
        result["composite"] = composite
        return result
