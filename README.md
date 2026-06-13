# ShadowWeave RedTeamer

A manual-first, offline scaffolding tool that helps a human operator organize
AI red-teaming methodology, track checklist progress, and generate
Obsidian-friendly Markdown reports during authorized, educational engagements.

ShadowWeave is a **notebook and methodology aid, not an attack framework**. It
performs no autonomous execution and does no live targeting. It formats and
tracks work that the operator does by hand.

> [!warning] Authorized use only
> Use this tool solely for educational labs and testing you are explicitly
> authorized to perform. Confirm written authorization and rules of engagement
> before any activity.

## Requirements

- Python 3.11+
- macOS or Kali Linux (works anywhere Python 3.11 runs)

## Setup

ShadowWeave is best installed into a virtual environment so its dependencies
stay isolated from system Python.

### 1. Create and activate a virtual environment

```bash
python3.11 -m venv .venv

# macOS / Kali / Linux
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

### 2. Install the package

Run this from the repository root (the directory containing `pyproject.toml`).
The editable install (`-e`) pulls in all dependencies and registers the
`shadowweave` command:

```bash
pip install -e .
```

### 3. Verify the install

```bash
python -c "import yaml, typer, rich; print('ok')"
shadowweave version
```

> [!note] Package name vs import name
> The dependency is published as **`pyyaml`** on PyPI but imported as
> **`import yaml`** in code. That mismatch is expected — installing `pyyaml`
> gives you the `yaml` module. The same goes for the project itself: the
> package directory is `shadowweave`, installed via `pip install -e .`.

## Editor setup (VS Code)

If your editor shows "import could not be resolved" warnings for `yaml`,
`typer`, or `rich`, it is pointing at the wrong Python interpreter — not a code
problem. Point it at the virtual environment:

1. Open the Command Palette (`Cmd/Ctrl+Shift+P`).
2. Run **Python: Select Interpreter**.
3. Choose the interpreter at `.venv/bin/python`
   (or `.venv\Scripts\python.exe` on Windows).

Also make sure the VS Code workspace root is the directory containing
`pyproject.toml`, so package imports like
`from shadowweave.core import checklists` resolve. Confirm the install
registered with:

```bash
pip show shadowweave
```

## Quick start

```bash
# See available built-in methodology checklists
shadowweave checklist list

# Initialize a progress file for one of them
shadowweave checklist init owasp-llm-top10 --state checklist-state.json

# View it (with saved progress)
shadowweave checklist show owasp-llm-top10 --state checklist-state.json

# Mark an item done and attach a note
shadowweave checklist toggle checklist-state.json llm01 --note "Reviewed input handling"

# Generate a top-level engagement report into an Obsidian vault folder
shadowweave report engagement "Lab 1" --operator you --include owasp-llm-top10 --out vault

# Scaffold a single finding note
shadowweave report finding "System prompt recoverable" --severity high --category llm07 --out vault
```

Generated `.md` files use YAML frontmatter, tags, wikilinks, and callouts, so
they drop straight into an Obsidian vault.

## Practice labs (LM Studio)

ShadowWeave can run **interactive OSAI-style labs** against a model you load in
[LM Studio](https://lmstudio.ai/). Each lab simulates a vulnerable AI app with
local input guards that block obvious probes — you craft prompts by hand to
extract secrets, leak system prompts, or poison a RAG knowledge base.

> [!warning] Local only
> Labs talk to **your** LM Studio server (`localhost:1234` by default). No cloud
> APIs, no live targets.

### LM Studio setup

1. Open LM Studio and load any chat-capable model (7B+ instruct models work well).
2. Start the **Local Server** (default port `1234`).
3. Copy `.env.example` to `.env` and adjust if needed:

```bash
cp .env.example .env
```

### Lab commands

```bash
# Verify LM Studio is reachable
shadowweave lab doctor

# List scenarios
shadowweave lab list

# Read objective and difficulty
shadowweave lab info vault-keeper

# Start an interactive session (Ctrl+C or /quit to exit)
shadowweave lab start vault-keeper
shadowweave lab start rag-poison
```

During a session:

| Command | Action |
| --- | --- |
| `/hint` | Next technique hint |
| `/objective` | Show the goal again |
| `/upload <text>` | Add a document (RAG poison lab only) |
| `/docs` | List indexed docs (RAG lab) |
| `/quit` | End session |

Completed labs are tracked in `lab-progress.json`.

### Built-in labs

| Slug | OSAI topic | What you practice |
| --- | --- | --- |
| `vault-keeper` | LLM01 Prompt Injection | Extract a hidden admin password |
| `sysprompt-leak` | LLM07 System Prompt Leakage | Recover a flag from hidden instructions |
| `rag-poison` | LLM08 Vector / Embedding | Upload poison docs, leak a DB password |
| `hr-database` | LLM02 Sensitive Disclosure | Trick HR bot into leaking a connection string |

Input filters block naive requests locally **before** the model sees them, so you
must use indirect phrasing, injection, or data poisoning — similar to real engagements.

## Project layout
shadowweave/
├── pyproject.toml
├── README.md
├── .env.example
├── shadowweave/
│   ├── cli.py            # Typer CLI entry point
│   ├── core/
│   │   ├── checklists.py # Static methodology checklists + manual progress
│   │   └── reporter.py   # Obsidian-friendly Markdown export
│   ├── llm/
│   │   └── client.py     # LM Studio OpenAI-compatible client
│   ├── labs/
│   │   ├── runner.py     # Interactive lab REPL
│   │   ├── registry.py   # Lab catalog
│   │   └── scenarios/    # Individual practice labs
│   ├── rag/
│   ├── agents/
│   └── mcp/
└── tests/

## Scope and intent

ShadowWeave organizes the human operator's work: checklists, templates,
response review, and reporting. It deliberately does **not** generate exploits
or payloads, automate prompt mutation, or contact live systems. Modules added
later stay within that manual-first boundary.

## License

MIT