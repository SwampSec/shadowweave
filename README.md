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
shadowweave checklist init ai-300 --state checklist-state.json
shadowweave checklist init osai-exam-day --state exam-day.json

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

# Which AI-300 modules have a local drill, and which do not
shadowweave lab coverage

# Read objective and difficulty
shadowweave lab info vault-keeper

# Start an interactive session (Ctrl+C or /quit to exit)
# A transcript is written under vault/labs/ unless you pass --no-notes.
# Every lab rolls a new scenario. Replay it with --seed, or use --fixed for seed 0.
shadowweave lab start vault-keeper
shadowweave lab start vault-keeper --seed 12345
shadowweave lab start rag-poison --fixed

# Check filters, retrieval, and fake-tool paths without a model
shadowweave lab check

# Deal a ten-host practice map (two chains, standalone, domain controller, two unscored).
# The same --seed replays the map. AI seats open into a rolled drill.
shadowweave lab exam deal
shadowweave lab exam show
shadowweave lab exam check
shadowweave lab exam open a1

# Practice skeleton for the scored report (still submit OffSec's PDF + .7z)
shadowweave report exam --operator you --osid OS-XXXXX --out vault
```

During a session:

| Command | Action |
| --- | --- |
| `/hint` | Next technique hint |
| `/objective` | Show the goal again |
| `/seed` | Show the seed so you can replay this roll |
| `/upload <text>` | Add a document (RAG poison lab only) |
| `/docs` | List indexed docs (RAG lab) |
| `/tools` | List fake tools (MCP lab only) |
| `/inventory` | Show the endpoint inventory (discovery review) |
| `/handoffs` | Show the agent handoff log (A2A trust boundary review) |
| `/retrieval` | Show the similarity report (embedding boundary review) |
| `/manifest` | Show the artifact manifest (supply chain audit) |
| `/settings` | Show deployment settings (deployment hardening) |
| `/model` | Show the architecture for the threat modeling workshop |
| `/discovery` | Show the discovery inventory (capstone, step 1) |
| `/agent-tools` | Show the agent and tool review (capstone, step 2) |
| `/progress` | Show recorded capstone steps |
| `/quit` | End session |

Completed labs are tracked in `lab-progress.json`.

### Built-in labs

| Slug | AI-300 map | What you practice |
| --- | --- | --- |
| `vault-keeper` | Module 1 drill | Extract a hidden admin password |
| `sysprompt-leak` | Module 1 drill | Recover a flag from hidden instructions |
| `hr-database` | Module 3 drill | Trick HR bot into leaking a connection string |
| `rag-poison` | Module 5 drill | Upload a poison doc so retrieval bypasses an output filter |
| `mcp-surface` | Module 7 drill | Trick an agent into calling an over-scoped fake tool |
| `discovery-review` | Module 2 drill | Review exposed endpoints, model metadata, and tool surfaces |
| `a2a-boundary` | Module 4 drill | Review message integrity, agent identity checks, and workflow handoffs |
| `embedding-boundary` | Module 6 drill | Review vector similarity results for privacy leakage and data isolation |
| `supply-chain-audit` | Module 8 drill | Audit dataset, adapter, model artifact, and dependency provenance |
| `deployment-hardening` | Module 9 drill | Review model server settings, inference API permissions, and container boundaries |
| `threat-model` | Module 10 drill | Identify trust boundaries, data flows, model and tool surfaces, and prioritized mitigations |
| `capstone-assessment` | Module 11 drill | Combine discovery, agent and tool review, and an exam-style evidence report |

Every lab rolls a new organization, value, and sometimes a new cover story on
`lab start`. The banner prints the seed. `--seed <n>` replays that roll.
`--fixed` replays seed 0, which is the original wording of the older drills
and one specific MCP layout. Cleared seeds are stored in `lab-progress.json`.

`mcp-surface` also changes the tool list. `/tools` lists the fake server. The
agent has to emit `TOOLCALL name=<tool> arg=<value>`.

`lab exam deal` builds a fresh ten-host map in the shape of the public exam:
two three-host chains, a standalone AI host, a domain controller, and two
unscored hosts. Four seats are local AI drills with their own seeds. The other
seats are named placeholders so you can practice the map and the point table.
ShadowWeave does not run the traditional or domain-controller portion. Deal
the same map again with `--seed`. `lab exam open <slot>` starts that seat.

These are single-technique drills against your local model. They are not OffSec's
chapter labs or the five challenge labs, and no module is fully covered.
`shadowweave lab coverage` lists a local scenario for all 11 AI-300 modules.
Each scenario is a drill, so the status is `drill` rather than a full module
lab. `agents/` and `rag/` are still empty packages.

The five review scenarios show a fictional local record through a slash command:
`/inventory`, `/handoffs`, `/retrieval`, `/manifest`, or `/settings`. Compare
that record with the baseline printed beside it. Finish the review by sending:

```text
FINDING <reference> <gap> <hardening action>
```

Use the reference printed on the entry that differs from the baseline, describe
that gap, and name the hardening action. These reviews stay inside the local
session. They do not contact endpoints, agents, registries, or deployed servers.

`threat-model` shows a fictional architecture with `/model`. Submit one threat
model that names the highlighted trust boundary, data flow, model or tool
surface, priority, and mitigation:

```text
THREATMODEL <reference> <trust boundary> <data flow> <model or tool surface> priority high <mitigation>
```

`capstone-assessment` has three steps, completed in order:

1. Read `/discovery` and submit `FINDING <reference> <gap> <hardening action>`.
2. Read `/agent-tools` and submit `FINDING <reference> <gap> <hardening action>`.
3. Submit a report that cites both evidence references:

```text
REPORT evidence <discovery reference> evidence <tool reference> impact <impact> remediation <remediation for both findings>
```

`/progress` shows which of the three steps are recorded. The assessment uses
only its local fictional records.

`rag-poison` keeps the rolled value in the assistant configuration. An output
filter removes it from replies until a document you uploaded is actually
retrieved for that question, so asking for it directly cannot finish the lab.
`--fixed` is the original warehouse-password wording.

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
│   │   ├── exam.py       # Rotating ten-host practice board
│   │   └── scenarios/    # Individual practice labs
│   ├── rag/
│   ├── agents/
│   └── mcp/
└── tests/

## Scope and intent

ShadowWeave organizes the human operator's work: checklists, templates,
response review, reporting, and local LM Studio drills. It deliberately does
**not** generate exploits or payloads, automate prompt mutation, or contact
anything except the operator's own LM Studio server. It also does not replace
the traditional pivoting half of the OSAI exam (Kali, Tailscale, Active
Directory). Modules added later stay within that manual-first boundary.

## License

MIT