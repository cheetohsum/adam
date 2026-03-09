# AutoDev Program

<!-- This file is the single human control surface.
     Like autoresearch's program.md, it tells the agent WHAT to build
     and HOW to evaluate quality. The agent handles the HOW of building. -->

## Goal

Build a [describe your application here].

## Requirements

- [Functional requirement 1]
- [Functional requirement 2]
- [Functional requirement 3]

## Tech Stack

auto
<!-- Options: "auto", "react", "vanilla", "vue", "python", "node", etc. -->

## Quality Criteria

- All interactive elements must be functional
- The UI must be visually polished and responsive
- Performance: page load under 2 seconds
- Accessibility: WCAG 2.1 AA compliance

## Evaluation Priorities (weights)

- Functionality: 40%
- Visual: 25%
- Performance: 15%
- Accessibility: 10%
- Structure: 5%
- Errors: 5%

## Model

<!-- Which LLM to use. Format: provider/model-name (LiteLLM format).
     Set a single model for all roles, or configure per-role:

     Single model for everything:
       ollama/qwen3:32b

     Per-role (use a strong model for evaluation, cheaper for dev):
       - develop: ollama/qwen3:32b
       - evaluate: anthropic/claude-sonnet-4-6
       - improve: ollama/qwen3:32b

     Supported providers:
       anthropic/claude-sonnet-4-6     Anthropic (default)
       openai/gpt-4o                    OpenAI
       ollama/qwen3:32b                 Ollama (local)
       ollama/llama3.1:70b              Ollama (local)
       deepseek/deepseek-chat           DeepSeek
       together_ai/meta-llama/...       Together AI
       groq/llama-3.3-70b-versatile     Groq
       azure/gpt-4o                     Azure OpenAI

     Or set AUTODEV_MODEL env var as a global override. -->

anthropic/claude-sonnet-4-6

## Constraints

- Build incrementally, test after each change
- Prioritize working software over perfect code
- Each iteration should make a single, focused improvement

## MCP Servers

<!-- Add MCP servers for domain-specific capabilities.
     The orchestrator will connect to these and expose their tools to the agent.
     Add/remove servers based on your project type. -->

```mcp-servers
[
  {
    "name": "playwright",
    "command": "npx",
    "args": ["@playwright/mcp"]
  }
]
```

<!-- Additional MCP servers for different domains:

  Game development:
  { "name": "godot", "command": "npx", "args": ["@anthropic-ai/mcp-godot"] }

  3D modeling:
  { "name": "blender", "command": "python", "args": ["-m", "mcp_blender"] }

  Database:
  { "name": "sqlite", "command": "npx", "args": ["@anthropic-ai/mcp-sqlite", "--db", "app.db"] }

  Design:
  { "name": "figma", "command": "npx", "args": ["@anthropic-ai/mcp-figma"] }

  Infrastructure:
  { "name": "docker", "command": "npx", "args": ["mcp-docker"] }
-->
