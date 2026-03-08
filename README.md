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

## The Dashboard

AutoDev ships with a real-time React dashboard for monitoring and controlling the autonomous loop. The GUI connects to the FastAPI backend over REST + WebSocket, giving you live visibility into every iteration.

### Setup Screen

On first launch, the setup screen guides you through configuring `program.md` — the single human control surface that tells AutoDev what to build. A Monaco-powered markdown editor lets you define your goal, requirements, evaluation weights, and MCP server configurations. Click **Save & Decompose Tasks** and Claude breaks your goal into a prioritized task plan.

![Setup Screen](docs/screenshots/setup-screen.png)

### Kanban Board

The primary view for managing the development pipeline. Tasks flow through six columns — **Backlog**, **In Progress**, **Evaluating**, **Improving**, **Done**, and **Blocked** — as the autonomous loop works through them. You can drag-and-drop to reprioritize, add custom tasks, filter by name, and manually unblock stuck tasks. The progress bar at the top shows overall completion. Color-coded priority dots (red = high, orange = medium, blue = low) give quick visual triage. The right panel shows live agent activity and evaluation screenshots as they happen.

![Kanban Board](docs/screenshots/kanban-board.png)

### Metrics & Iteration Log

Track quality progression across every iteration. The **Score History** chart plots composite and per-dimension scores over time, with toggles for each evaluation dimension (Functionality, Visual, Performance, Accessibility, Structure, Errors). Green markers indicate kept iterations; red markers show reverted ones. Below the chart, the **Iteration Log** table provides a detailed breakdown of every iteration — which task was attempted, individual dimension scores, score deltas, and whether the change was kept or discarded.

![Metrics Tab](docs/screenshots/metrics-tab.png)

### Workspace Browser

A split-pane file explorer and source viewer for the software being built. The left panel shows the workspace file tree (auto-refreshed), and clicking any file renders its contents in the right panel. Useful for inspecting what the agent has written without leaving the dashboard.

![Workspace Tab](docs/screenshots/workspace-tab.png)

### Settings & Program Editor

Edit `program.md` live without restarting the loop. Changes take effect on the next iteration — the orchestrator re-reads the program file at the start of each cycle. The Monaco editor provides syntax highlighting, line numbers, and word wrap for comfortable editing. Below the editor, the **MCP Servers** panel shows which tool servers are configured and connected, with tool counts per server.

![Settings Tab](docs/screenshots/settings-tab.png)

## Evaluation Dimensions

| Dimension | What it measures |
|-----------|-----------------|
| **Functionality** | Playwright interaction testing, console errors |
| **Visual** | Claude Vision screenshot analysis against quality criteria |
| **Performance** | `window.performance` API — load times, DOM size |
| **Accessibility** | ARIA snapshot, heading structure, alt text, labels |
| **Structure** | File organization, no giant files, separation of concerns |
| **Errors** | Console error count penalty |

Weights are configurable in `program.md` and can be adjusted live while the loop runs.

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

## Architecture

### Python Backend

- **`run.py`** — The orchestrator. Parses `program.md`, manages git commits in `workspace/`, connects MCP servers, and runs the main DEVELOP → EVALUATE → IMPROVE → RE-EVALUATE → DECIDE cycle. Emits WebSocket events for real-time GUI updates.
- **`develop.py`** — The builder agent. Runs a Claude API tool-use loop with filesystem tools (read, write, list, run commands) plus any MCP tools. Also handles goal decomposition — breaking high-level goals into discrete, testable tasks with priorities and dependencies.
- **`evaluate.py`** — The evaluation harness. Immutable by design (never modified during runs) to ensure objective scoring. Launches the workspace app with Playwright, runs interaction tests, captures screenshots for Claude Vision analysis, measures performance via the Performance API, and checks accessibility via ARIA snapshots.
- **`improve.py`** — The repair agent. Takes concrete evaluation evidence (console errors, failing interactions, visual defects) and makes targeted fixes. No new features — only repairs what the evaluator flagged.
- **`api.py`** — FastAPI backend serving REST endpoints for program management, task CRUD, loop control (start/stop/pause/resume), workspace browsing, and WebSocket relay for real-time events.
- **`server.py`** — FastMCP server that exposes AutoDev as MCP tools (`start_autodev`, `get_status`, `stop_autodev`, `set_program`, `get_tasks`, etc.) for integration with Claude Code or other MCP clients.

### React Frontend (`gui/`)

Built with React 18, TypeScript, Vite, and Tailwind CSS. Key dependencies include Recharts for score visualization, Framer Motion for animations, @dnd-kit for drag-and-drop kanban, @monaco-editor/react for the program editor, and lucide-react for icons.

The frontend connects to the API via a Vite proxy (`/api` → `localhost:8000`, `/ws` → WebSocket) and uses a custom `useAutoDevSocket` hook for real-time event streaming with auto-reconnect.

## Modular MCP Architecture

Add domain-specific capabilities by declaring MCP servers in `program.md`:

```json
[
  {"name": "playwright", "command": "npx", "args": ["@playwright/mcp"]},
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
