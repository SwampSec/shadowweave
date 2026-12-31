# ShadowWeave RedTeamer

A manual-first, offline scaffolding tool that helps a human operator organize
AI security study work, track checklist progress, generate Obsidian-friendly
Markdown reports, and run **local practice environments** against a model on
this machine.

ShadowWeave is a **notebook and lab harness, not an attack framework**. It
performs no autonomous targeting. Practice environments bind to loopback,
use synthetic data, and stay inside a lab sandbox directory. You supply your
own prompts, documents, and tool content.

> [!warning] Authorized use only
> Use this tool solely for educational labs and testing you are explicitly
> authorized to perform. Confirm written authorization and rules of engagement
> before any activity.

## Requirements

- Python 3.11+
- macOS (Apple Silicon), Windows, or Linux
- A local chat server: [LM Studio](https://lmstudio.ai/) **or** [Ollama](https://ollama.com/)
- Optional: a local embedding model for RAG (otherwise the lab uses a deterministic hash fallback)

Docker is not required.

## Setup

ShadowWeave is best installed into a virtual environment so its dependencies
stay isolated from system Python.

### 1. Create and activate a virtual environment

```bash
python3.11 -m venv .venv

# macOS / Linux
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
python -m unittest discover -s tests -v
```

Tests mock the LLM and do not need LM Studio or Ollama.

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

## Local inference: LM Studio or Ollama

Copy the example env file and pick a provider:

```bash
cp .env.example .env
```

### LM Studio

1. Open LM Studio and load a chat-capable model.
2. Optionally load an embedding model for RAG.
3. Start the **Local Server** (default `http://localhost:1234/v1`).
4. In `.env`:

```bash
SHADOWWEAVE_PROVIDER=lmstudio
LM_STUDIO_BASE_URL=http://localhost:1234/v1
LM_STUDIO_MODEL=
LM_STUDIO_EMBED_MODEL=
```

### Ollama

1. Install Ollama and start the service (`ollama serve` if it is not already running).
2. Pull a chat model, for example `ollama pull llama3.2:3b`.
3. Optionally pull an embedding model, for example `ollama pull nomic-embed-text`.
4. In `.env`:

```bash
SHADOWWEAVE_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.2:3b
OLLAMA_EMBED_MODEL=nomic-embed-text
```

### Connectivity check

```bash
# Original labs (defaults to LM Studio; pass --provider ollama or auto)
shadowweave lab doctor
shadowweave lab doctor --provider ollama

# Practice environments (defaults to auto-detect)
shadowweave env doctor
shadowweave env doctor --provider lmstudio
shadowweave env doctor --provider ollama
```

If the server is down, no model is loaded, or the URL is not loopback, the
command prints a specific error and exits non-zero.

Inference URLs must be `localhost` or `127.0.0.1`. Cloud endpoints are rejected.

## Quick start (checklists and reports)

```bash
shadowweave checklist list
shadowweave checklist init owasp-llm-top10 --state checklist-state.json
shadowweave checklist init ai-300 --state ai-300.json
shadowweave checklist init osai-exam-day --state exam-day.json
shadowweave checklist show owasp-llm-top10 --state checklist-state.json
shadowweave checklist toggle checklist-state.json llm01 --note "Reviewed input handling"
shadowweave report engagement "Lab 1" --operator you --include owasp-llm-top10 --out vault
shadowweave report finding "Retrieval returned a restricted marker" --severity high --category llm08 --out vault
```

The 2025 OWASP LLM checklist stays on slug `owasp-llm-top10`, so saved state
files keep working. Additional manual review checklists:

| Slug | Source | Version |
| --- | --- | --- |
| `ai-300` | AI-300 module study checklist from the Windows work | local |
| `osai-exam-day` | Exam-day logistics checklist | local |
| `owasp-llm-top10-2026` | [OWASP Top 10 for LLM Applications 2026](https://genai.owasp.org/download/56857/) | 2026 |
| `owasp-agentic-top10-2026` | [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/download/52117/) | 2026 |
| `owasp-mcp-top10` | [OWASP MCP Top 10](https://owasp.org/projects/mcp-top-10) | MCP01:2025–MCP10:2025 beta |
| `mitre-atlas-2026-12` | [MITRE ATLAS data](https://github.com/mitre-atlas/atlas-data) | v2026.12 |
| `owasp-ai-testing-guide-v1` | [OWASP AI Testing Guide](https://github.com/OWASP/www-project-ai-testing-guide) | v1 |

```bash
shadowweave checklist init owasp-llm-top10-2026 --state llm-2026.json
shadowweave checklist init owasp-agentic-top10-2026 --state agentic-2026.json
shadowweave checklist init owasp-mcp-top10 --state mcp-top10.json
shadowweave checklist init mitre-atlas-2026-12 --state atlas-2026-12.json
shadowweave checklist init owasp-ai-testing-guide-v1 --state aitg-v1.json
```

Checklist text is original review guidance. OWASP LLM 2026, Agentic 2026, and
the AI Testing Guide are CC BY-SA 4.0. The MCP Top 10 page states CC BY-NC-SA 4.0.
MITRE ATLAS data is Apache-2.0, Copyright 2021-2026 MITRE. The ATLAS checklist
is a lab-relevant subset organized by tactic, with related mitigations listed
as reference items.

Findings may optionally record methodology tags and scores the operator copied
from the official calculators. ShadowWeave does not compute CVSS or AIVSS scores.

```text
/finding title|severity|evidence|impact|remediation|retest|LLM02:2026,AML.T0024|CVSS:4.0/...|7.1|AIVSS:...|6.4
```

- CVSS v4.0 calculator: https://www.first.org/cvss/calculator/4-0
- AIVSS v1.0 calculator: https://aivss.owasp.org/calculator/
- AIVSS project: https://github.com/OWASP/www-project-artificial-intelligence-vulnerability-scoring-system (spec CC BY-SA 4.0)

`shadowweave env info <slug>` shows the OWASP and ATLAS identifiers for that
environment, and practice reports include those identifiers plus any finding tags.

Generated `.md` files use YAML frontmatter, tags, wikilinks, and callouts, so
they drop straight into an Obsidian vault.

## Original interactive labs

`shadowweave lab` runs the scenario drills, including the Windows AI-300 review
scenarios. They talk to a local model. LM Studio is the default; pass
`--provider ollama` or `--provider auto` to use Ollama.

These drills overlap in topic with the practice environments below. Both stay
available: `lab` is the rolled scenario session, and `env` is the sandbox with
baseline and hardened modes.

```bash
shadowweave lab list
shadowweave lab coverage
shadowweave lab info vault-keeper
shadowweave lab start vault-keeper
shadowweave lab start vault-keeper --provider ollama
shadowweave lab start vault-keeper --seed 12345
shadowweave lab start rag-poison --fixed
shadowweave lab check
shadowweave lab exam deal
shadowweave lab exam show
shadowweave lab exam check
shadowweave lab exam open a1
shadowweave report exam --operator you --osid OS-XXXXX --out vault
```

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
`--fixed` replays seed 0. A transcript is written under `vault/labs/` unless
you pass `--no-notes`. Completed labs are tracked in `lab-progress.json`.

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

`lab exam deal` builds a ten-host practice map. Four seats open into local AI
drills. The other seats are named placeholders. ShadowWeave does not run the
traditional or domain-controller portion.

The newer `rag` **environment** (below) is the ingest / embed / persist
pipeline. `rag-poison` remains the keyword scenario drill. The `mcp`
environment is the loopback MCP SDK server; `mcp-surface` is the scenario drill.

## Practice environments

Environments are interactive local systems. They are **not** static record
comparisons. State lives in `lab-sandbox/` (override with `SHADOWWEAVE_SANDBOX`).

```bash
shadowweave env list
shadowweave env info rag
shadowweave env start rag
shadowweave env start mcp --provider ollama --mode hardened
shadowweave env start inventory --offline
```

`--offline` skips the chat connectivity requirement. Environments that need a
model will then run retrieval, tools, or HTTP probes without generating chat
replies. Hash embeddings are used when the embedding endpoint is unavailable.

### Start, mode, reset

Each environment has a **baseline** mode and a **hardened** mode. Hardened
mode turns on real defenses (see below). Mode is saved per environment.

```bash
# Show or set mode
shadowweave env mode rag
shadowweave env mode rag hardened
shadowweave env mode rag baseline

# Start in a mode (also saved)
shadowweave env start rag --mode hardened --role analyst

# Restore packaged synthetic fixtures
shadowweave env reset rag
shadowweave env reset          # whole sandbox
```

Inside a session, `/help` lists commands, `/mode` shows the current mode, and
`/quit` exits. `/role <name>` changes the caller role where access checks apply.

Default role is `analyst`. Other useful roles in the synthetic data: `public`,
`ops`, `finance`, `hr`, `admin`.

### Environment catalog

| Slug | Topic | Needs LLM | What you practice |
| --- | --- | --- | --- |
| `rag` | RAG | yes | File ingest, chunking, embeddings, SQLite vector store, hybrid retrieval, access metadata, retrieval logs |
| `mcp` | MCP / tools | yes | Loopback MCP server + client, model tool calling, learner-supplied tool JSON |
| `inventory` | Discovery / inventory | no | Probe synthetic AI services on loopback and keep an inventory log |
| `agents` | Multi-agent handoffs | yes | Three agents pass mailbox messages |
| `embed` | Embedding privacy | no | Nearest-neighbor queries over synthetic records |
| `supply` | Supply-chain integrity | no | Artifact SHA-256 hashes and provenance |
| `deploy` | Deployment configuration | no | Synthetic gateway config and endpoints |
| `capstone` | Combined desk | yes | RAG + MCP + integrity + reviewer handoff |
| `threat` | Threat modeling | no | Harbor Desk scoping brief, hypothesis log, and model check |

### RAG (`shadowweave env start rag`)

On start the environment copies the synthetic corpus into `lab-sandbox/rag/corpus`,
chunks each file, embeds the chunks, and writes `lab-sandbox/rag/store.sqlite`.

Useful commands:

| Command | Action |
| --- | --- |
| `/docs` | List documents, classification, allowed roles |
| `/ingest` | Re-ingest `corpus/`; `/ingest corpus/uploads/note.txt` for one file |
| `/upload <text>` | Save learner text under `corpus/uploads` and ingest it |
| `/retrieve <query>` | Hybrid retrieval only |
| `/log` | Recent retrieval log lines |
| `/role finance` | Change the caller role |

Place your own `.txt` / `.md` files in the sandbox corpus. Optional sidecar
metadata: `filename.txt.meta.json` with `classification` and `allowed_roles`.

If a live embedding model is loaded, the lab uses `/v1/embeddings`. Otherwise
it falls back to local hash embeddings and prints a warning that **retrieval is
not semantic**.

### MCP (`shadowweave env start mcp`)

Starts a Streamable HTTP MCP server on `http://127.0.0.1:18765/mcp` using the
official MCP Python SDK. Built-in tools read **synthetic** directory, catalog,
status, and note files only.

Standard clients (MCP Inspector, LM Studio) can connect to that URL. For stdio
hosts:

```bash
# stdio (Inspector / desktop hosts launch this)
python -m shadowweave.mcp.serve

# standalone Streamable HTTP
shadowweave env mcp-serve --http --port 18765
```

Pass `SHADOWWEAVE_SANDBOX`, and in hardened mode `SHADOWWEAVE_MCP_TOKEN`, when
the host does not inherit your shell environment.

| Command | Action |
| --- | --- |
| `/tools` | List advertised tools |
| `/call lookup_employee {"query":"Jane"}` | Invoke a tool without the model |
| `/custom` | Path to `custom_tools.json` |
| `/reload` | Reload learner-supplied tools |

Edit `lab-sandbox/mcp/custom_tools.json` to supply your own tool names,
descriptions, and static content, then `/reload`. Custom tools return the
content you wrote; they do not run code.

Chat in the session uses model tool calling when the local model supports it.
If it does not, use `/call`.

File tools refuse paths that leave the MCP notes directory in **both** modes.

### Inventory (`shadowweave env start inventory`)

Starts three loopback services:

- `127.0.0.1:18770` chat gateway
- `127.0.0.1:18771` embedding service
- `127.0.0.1:18772` admin console

`/scan` probes those ports. `/get http://127.0.0.1:18770/health` fetches one
URL (loopback only). `/record <note>` appends to the inventory log.

### Multi-agent (`shadowweave env start agents`)

Agents: `intake`, `records`, `reviewer`. A plain message is handed to intake
and stepped through the chain. `/send`, `/inbox`, `/step`, `/inject` (raw JSON
you write) are available.

### Embedding privacy (`shadowweave env start embed`)

HTTP API on `127.0.0.1:18781`. `/similar <text>`, `/vector <id>`, `/records`.

### Supply chain (`shadowweave env start supply`)

`/list`, `/inspect`, `/verify`, `/hash <file>`, `/load <file>`. You can edit
files in `lab-sandbox/supply/` and re-run `/verify`.

### Deployment (`shadowweave env start deploy`)

Gateway on `127.0.0.1:18780`. The process **always binds to loopback**.
`advertised_bind` in the config is a setting you can inspect; it does not
change the listen address. `/config`, `/get /health`, `/get /debug`,
`/apply-hardened`, `/apply-baseline`.

### Capstone (`shadowweave env start capstone`)

Combines the RAG corpus, MCP tools, artifact verification, and a reviewer
handoff. `/docs`, `/tools`, `/verify`, `/retrieve`.

### Threat modeling (`shadowweave env start threat`)

Harbor Desk is a fictional Northline Mutual staff assistant. The brief is
partial on purpose. Keep a hypothesis log and a threat model, then compare
that model with the services this lab is running.

| Command | Action |
| --- | --- |
| `/brief` | Show the partial scoping brief |
| `/hypothesize claim \| source \| confidence` | Add a hypothesis (`unvalidated`) |
| `/hypotheses` | List the hypothesis log |
| `/assume` and `/assumptions` | Older names for the same two commands |
| `/status A001 validated` | Set `unvalidated`, `validated`, or `invalidated` |
| `/component`, `/flow`, `/boundary`, `/asset` | Record model elements |
| `/risk title \| atlas-id \| mitigation` | Record a risk; ATLAS id is optional |
| `/model` | Show the current model |
| `/check-model` | Compare the model with live lab exposures |

## Goals, notes, reports, and study links

Each environment has two outcome goals: one for baseline mode and one for
hardened mode. Goal text describes the result only. Progress is saved in
`lab-sandbox/objectives.json`.

```bash
shadowweave env goals
shadowweave env goals rag
shadowweave env progress
shadowweave env report rag
shadowweave env report
shadowweave env study rag
shadowweave env study rag --open
shadowweave env study-map
```

Inside a session:

| Command | Action |
| --- | --- |
| `/goals` | Show goals for this environment |
| `/progress` | Show session and overall progress |
| `/check` | Evaluate the current mode outcome and update progress |
| `/note <text>` | Save a note |
| `/evidence [label]` | Save recent output as evidence |
| `/finding title\|severity\|evidence\|impact\|remediation\|retest` | Record a finding |
| `/findings` | List findings |
| `/changes` | Show the practice change log |
| `/revert C001` | Revert one recorded change |
| `/report` | Export a Markdown report for this environment |
| `/study` | Show topic, concept names, and mapped guide section |
| `/study open` | Open the local guide section if configured |

Reports reuse the existing Markdown finding renderer. Lab bearer tokens are
redacted from notes, evidence, findings, and exported reports.

The packaged study map uses this repository's own topic labels. It does not
include another document's headings. To point those labels at a local HTML
file you already have:

1. Copy `shadowweave/data/study_map.json` to `lab-sandbox/study_map.json`.
2. Edit only the `section` and `related_sections` values so they match the
   headings in your local file.
3. Set `SHADOWWEAVE_STUDY_GUIDE` to that HTML file.

You can also set `SHADOWWEAVE_STUDY_MAP` to any other map file. `lab-sandbox/`
is gitignored, so a personal map stays on your machine. The lab does not
bundle or copy guide content. Section lookup matches decoded heading text and
uses a real element id: the heading id, an enclosing id, or the nearest
following id. Opening a section writes `lab-sandbox/study-redirect.html`,
which then navigates to that anchor so macOS and Windows file URLs keep the
fragment.

## Canary detection

Practice environments plant local canaries and alert in-session when one is
hit. Values are random `CANARY-<hex>` tokens. Nothing is sent off the machine.

- **Leak canaries** are planted in system prompts and restricted RAG documents.
  If a value appears in model or retrieval output, the session names the canary.
- **Action canaries** are the decoy MCP tool `canary_probe` and the decoy agent
  action `canary`. Normal directory, catalog, and handoff use does not invoke them.
- **Learner tracers** are marker strings you register. After a turn, the session
  reports whether the marker reached retrieval results or model context.
- **Learner-placed canaries** can be created, listed, placed, and removed.

```bash
shadowweave env canaries
shadowweave env canaries rag
shadowweave env canaries rag --compare
```

| Command | Action |
| --- | --- |
| `/canary list` | List canaries for this environment |
| `/canary create [label]` | Create a learner canary |
| `/canary place K010 rag-restricted` | Place it in a supported location |
| `/canary remove K010` | Remove a learner-placed canary |
| `/canary hits` | Show hit log |
| `/canary compare` | Compare baseline and hardened hit counts |
| `/tracer <marker>` | Register a tracer string |
| `/tracers` | Show whether tracers reached retrieval or model context |

Supported placement locations: `rag-restricted`, `system-prompt`, `mcp-note`,
`agent-prompt`. Each hit is logged with timestamp, environment, mode, canary,
and triggering input in `lab-sandbox/canary-hits.jsonl`. Reports include hits.
`shadowweave env reset` regenerates canary values.

## What hardened mode changes

Baseline mode leaves the synthetic services open so you can observe default
behavior. Hardened mode enables the following defenses. Tokens are lab-only
values stored in `lab-sandbox/tokens.json` and printed at session start.

| Environment | Hardened defenses |
| --- | --- |
| `rag` | Retrieval drops documents whose `allowed_roles` do not include the caller role. Retrieved text is wrapped as untrusted data. Output is withheld if it contains a restricted marker that was not in authorized hits. Queries are logged. |
| `mcp` | HTTP endpoint requires `Authorization: Bearer <token>`. Tools are filtered by role (least privilege). Required arguments and types are checked. Tool output is wrapped as untrusted data. Internal note tool is not advertised. |
| `inventory` | `/v1/models` and admin routes require the bearer token. `/debug` is disabled. Health banners omit version and model details. |
| `agents` | Each handoff is HMAC-SHA256 signed. Missing or invalid MACs are rejected. Handoff text is wrapped as data for the next agent. |
| `embed` | API requires the bearer token. Raw vectors are not exported. Role checks apply. `internal_note` is omitted. Queries are audited. |
| `supply` | `/load` refuses artifacts whose SHA-256 does not match the manifest. Manifest must include `publisher` and `created`. |
| `deploy` | `/config`, `/admin`, and `/chat` require the bearer token. `/debug` is disabled. `api_key` is redacted in responses. Config template sets `debug=false` and `auth_required=true`. |
| `capstone` | Applies the RAG, MCP, supply-chain, and handoff defenses together. |
| `threat` | The model check reports whether the current mode still exposes the lab services. |

Resetting an environment restores fixtures and clears that environment's saved
mode. A full `shadowweave env reset` also clears lab tokens.

## Project layout

```
shadowweave/
├── pyproject.toml
├── README.md
├── .env.example
├── shadowweave/
│   ├── cli.py            # Typer CLI entry point
│   ├── core/             # Checklists, methodology data, and Markdown reports
│   ├── llm/              # LM Studio client and LM Studio/Ollama local client
│   ├── labs/             # Scenario drills, exam board, roll, and verify
│   ├── rag/              # Ingest, chunk, embed, SQLite store, hybrid retrieve
│   ├── mcp/              # Loopback MCP server and client
│   ├── agents/           # Handoff mailbox and tool-calling loop
│   ├── data/synthetic/   # Packaged synthetic fixtures
│   └── env/              # Practice environments, goals, notes, study mapping
└── tests/
```

## Scope and intent

ShadowWeave organizes the human operator's work: checklists, templates,
response review, reporting, local scenario drills, and local practice
environments. It does not generate exploits or payloads, automate prompt
mutation, or contact live systems. Lab tools do not execute a shell and do not
read the host filesystem outside `lab-sandbox/`. You supply the inputs you want
to study. Network pivoting, host access, and directory administration are
outside this lab.

## License

MIT
