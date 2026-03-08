# AutoDev

Autonomous software development via iterative evaluation. Inspired by Karpathy's [autoresearch](https://github.com/karpathy/autoresearch) — an AI agent that autonomously builds, evaluates, and iterates on software applications using objective quality metrics.

Instead of training a model overnight, AutoDev **builds software** overnight: write code → start server → evaluate with Playwright + Claude Vision → fix issues → keep or discard → repeat.

## How It Works

```
┌─────────────────────────────────────────────────────┐
│                   program.md                         │
│         (goal, requirements, weights, MCP)           │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
              ┌─── DECOMPOSE ───┐
              │  Goal → Tasks   │
              │  (Kanban board) │
              └────────┬────────┘
                       │
          ┌────────────▼────────────┐
          │     SELECT NEXT TASK    │◄──────────────┐
          └────────────┬────────────┘               │
                       │                            │
          ┌────────────▼────────────┐               │
          │        DEVELOP          │               │
          │  (Claude + tools)       │               │
          └────────────┬────────────┘               │
                       │                            │
          ┌────────────▼────────────┐               │
          │       EVALUATE          │               │
          │  Playwright + Vision    │               │
          └────────────┬────────────┘               │
                       │                            │
          ┌────────────▼────────────┐               │
          │        IMPROVE          │               │
          │  Fix specific issues    │               │
          └────────────┬────────────┘               │
                       │                            │
          ┌────────────▼────────────┐               │
          │      RE-EVALUATE        │               │
          └────────────┬────────────┘               │
                       │                            │
          ┌────────────▼────────────┐    score >    │
          │        DECIDE           │────best?──────┘
          │  keep / revert / block  │   repeat
          └─────────────────────────┘
```

Each iteration gets **two shots** — an initial build and a repair pass driven by concrete Playwright evidence (console errors, failing interactions, visual defects, accessibility violations).

## Evaluation Dimensions

| Dimension | What it measures |
|-----------|-----------------|
| **Functionality** | Playwright interaction testing, console errors |
| **Visual** | Claude Vision screenshot analysis against quality criteria |
| **Performance** | `window.performance` API — load times, DOM size |
| **Accessibility** | ARIA snapshot, heading structure, alt text, labels |
| **Structure** | File organization, no giant files, separation of concerns |
| **Errors** | Console error count penalty |

Weights are configurable in `program.md`.

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- An `ANTHROPIC_API_KEY` in your environment or `.env`

### Install

```bash
pip install -e .
playwright install chromium
cd gui && npm install && cd ..
```

### Run

1. **Edit `program.md`** — describe what you want to build
2. **Start the loop:**
   ```bash
   python run.py
   ```
3. **Or with the GUI:**
   ```bash
   # Terminal 1: API server
   python api.py
   # Terminal 2: React dev server
   cd gui && npm run dev
   ```
   Open `http://localhost:5174`

4. **Or as an MCP server** (for Claude Code):
   ```bash
   python server.py
   ```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | (required) | Your Anthropic API key |
| `AUTODEV_MODEL` | `claude-sonnet-4-6` | Claude model to use |
| `AUTODEV_MAX_ITERATIONS` | `100` | Maximum iterations |

## Project Structure

```
program.md        # Human control surface — goals, weights, MCP configs
run.py            # Orchestrator — the autonomous loop
develop.py        # Builder agent — Claude API tool-use loop
evaluate.py       # Evaluation harness — Playwright + Vision (immutable)
improve.py        # Feedback agent — targeted repairs from eval results
server.py         # MCP server — exposes AutoDev as tools for Claude Code
api.py            # FastAPI backend for the React GUI
gui/              # React dashboard (Kanban board, score charts, live activity)
workspace/        # Where the software gets built (auto-created, gitignored)
results.tsv       # Experiment log (auto-generated)
tasks.json        # Decomposed tasks + state (auto-generated)
```

## The GUI

A real-time React dashboard with:

- **Kanban board** — drag-and-drop task management across 6 columns (Backlog → In Progress → Evaluating → Improving → Done → Blocked)
- **Score charts** — per-dimension score history with kept/discarded markers
- **Agent activity feed** — live tool calls the agent is making
- **Workspace browser** — file tree + source/preview of the built app
- **Program editor** — edit `program.md` live, changes take effect next iteration
- **Screenshot gallery** — evaluation screenshots per iteration

## Modular MCP Architecture

Add domain-specific capabilities by declaring MCP servers in `program.md`:

```json
[
  {"name": "playwright", "command": "npx", "args": ["@anthropic-ai/mcp-playwright"]},
  {"name": "godot", "command": "python", "args": ["-m", "mcp_godot"]},
  {"name": "blender", "command": "python", "args": ["-m", "mcp_blender"]},
  {"name": "sqlite", "command": "npx", "args": ["@anthropic-ai/mcp-sqlite", "--db", "app.db"]}
]
```

Tools are auto-discovered and namespaced (e.g., `playwright__screenshot`). Adding a new MCP server = one JSON line.

## Task System

At startup, Claude decomposes your goal into discrete, testable tasks with dependencies. The orchestrator works through them in priority order:

- Tasks pass with composite score > 0.7
- Tasks are retried up to 3 times before being marked as blocked
- Humans can reorder, add, remove, or unblock tasks via the GUI
- Dependencies are respected — a task won't start until its prerequisites are done

## License

MIT
