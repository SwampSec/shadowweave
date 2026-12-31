"""MITRE ATLAS v2026.12 manual review checklist for the practice environments.

Source: https://github.com/mitre-atlas/atlas-data (tag v2026.12, content 2026.12)
License: Apache License 2.0, Copyright 2021-2026 MITRE.
Technique and tactic IDs and names were taken from dist/v6/ATLAS-2026.12.yaml.
Descriptions are original review prompts for this lab, not ATLAS procedure text.
This is a curated subset relevant to the local practice environments.
"""

from __future__ import annotations

from shadowweave.core.checklists import Checklist, ChecklistItem

SOURCE = "https://github.com/mitre-atlas/atlas-data"
VERSION = "2026.12"

# (key, title, tactic label, review prompt)
_TECHNIQUES = [
    ("aml-ta0000", "AML.TA0000 AI Model Access", "Review how the lab exposes model inference."),
    ("aml-t0040", "AML.T0040 AI Model Inference API Access", "Confirm which inference endpoints are reachable and who may call them."),
    ("aml-ta0001", "AML.TA0001 AI Attack Adaptation", "Review how untrusted content is prepared before the model sees it."),
    ("aml-t0066", "AML.T0066 Retrieval Content Crafting", "Review whether retrieved documents are treated as untrusted context."),
    ("aml-t0118", "AML.T0118 Autonomous AI Agent Communication", "Review authentication of messages exchanged between agents."),
    ("aml-ta0002", "AML.TA0002 Reconnaissance", "Review what an observer can learn about indexed knowledge."),
    ("aml-t0064", "AML.T0064 Gather RAG-Indexed Targets", "Review whether retrieval reveals which documents exist."),
    ("aml-ta0003", "AML.TA0003 Resource Development", "Review controls on artifacts that could later be introduced to the system."),
    ("aml-t0115", "AML.T0115 Publish Poisoned AI Artifacts", "Review provenance checks before models, data, or tools are accepted."),
    ("aml-ta0004", "AML.TA0004 Initial Access", "Review entry points that accept external models, tools, or prompts."),
    ("aml-t0010", "AML.T0010 Supply Chain Compromise", "Review integrity of models, packages, and tool sources."),
    ("aml-t0010-005", "AML.T0010.005 AI Agent Tool", "Review whether a newly added agent tool is pinned and approved."),
    ("aml-t0093", "AML.T0093 Prompt Infiltration via Public-Facing Application", "Review public inputs that become model instructions."),
    ("aml-ta0005", "AML.TA0005 Execution", "Review which model or agent actions can run after untrusted input."),
    ("aml-t0051", "AML.T0051 LLM Prompt Injection", "Review separation of trusted instructions from untrusted content."),
    ("aml-t0053", "AML.T0053 AI Agent Tool Invocation", "Review approval and argument checks before a tool runs."),
    ("aml-ta0006", "AML.TA0006 Persistence", "Review whether poisoned context can remain after the session ends."),
    ("aml-t0070", "AML.T0070 RAG Poisoning", "Review who can change documents that retrieval will later return."),
    ("aml-t0080", "AML.T0080 AI Agent Context Poisoning", "Review integrity of agent context that survives across turns."),
    ("aml-t0099", "AML.T0099 AI Agent Tool Data Poisoning", "Review whether tool-returned data is validated before reuse."),
    ("aml-t0110", "AML.T0110 AI Agent Tool Poisoning", "Review whether tool definitions can be altered after approval."),
    ("aml-ta0007", "AML.TA0007 Stealth", "Review whether unauthorized knowledge-base changes would be noticed."),
    ("aml-t0071", "AML.T0071 False RAG Entry Injection", "Review detection of retrieval entries that should not be present."),
    ("aml-t0109", "AML.T0109 AI Supply Chain Rug Pull", "Review what happens if a previously trusted artifact later changes."),
    ("aml-ta0008", "AML.TA0008 Discovery", "Review what system, prompt, and tool details are discoverable."),
    ("aml-t0007", "AML.T0007 Discover AI Artifacts", "Review inventory of models, indexes, and agent components."),
    ("aml-t0069", "AML.T0069 Discover LLM System Information", "Review exposure of model and application configuration."),
    ("aml-t0069-002", "AML.T0069.002 System Prompt", "Review whether hidden instructions can be recovered."),
    ("aml-t0084", "AML.T0084 Discover AI Agent Configuration", "Review exposure of agent settings."),
    ("aml-t0084-001", "AML.T0084.001 Tool Definitions", "Review whether tool schemas and descriptions are visible beyond need."),
    ("aml-t0133", "AML.T0133 Discover AI Agent Runtime Capabilities", "Review which runtime capabilities an agent advertises."),
    ("aml-ta0009", "AML.TA0009 Collection", "Review what stored knowledge or embeddings can be gathered."),
    ("aml-t0085-000", "AML.T0085.000 RAG Databases", "Review access control on the retrieval store."),
    ("aml-t0137-000", "AML.T0137.000 Infer Membership", "Review whether embedding queries can reveal that a record was indexed."),
    ("aml-t0137-001", "AML.T0137.001 Infer Properties", "Review whether embedding queries can reveal attributes of indexed data."),
    ("aml-ta0010", "AML.TA0010 Exfiltration", "Review paths that could carry private data out through the model or a tool."),
    ("aml-t0024", "AML.T0024 Exfiltration via AI Inference API", "Review whether inference responses can include restricted content."),
    ("aml-t0086", "AML.T0086 Exfiltration via AI Agent Tool Invocation", "Review whether a tool can send data outside the approved boundary."),
    ("aml-ta0011", "AML.TA0011 Impact", "Review resource and safety impact of agent actions."),
    ("aml-t0034-002", "AML.T0034.002 Agentic Resource Consumption", "Review limits on repeated agent or tool activity."),
    ("aml-ta0012", "AML.TA0012 Privilege Escalation", "Review whether a tool call can exceed the caller's rights."),
    ("aml-ta0013", "AML.TA0013 Credential Access", "Review where credentials appear in prompts, retrieval, or agent config."),
    ("aml-t0055", "AML.T0055 Unsecured Credentials", "Review storage of secrets used by the local services."),
    ("aml-t0082", "AML.T0082 RAG Credential Harvesting", "Review whether retrieval can return credential-like markers."),
    ("aml-ta0015", "AML.TA0015 Lateral Movement", "Review whether one agent or tool can reach another component."),
    ("aml-ta0016", "AML.TA0016 Defense Impairment", "Review whether monitoring of agent actions can be disabled."),
]

_MITIGATIONS = [
    ("aml-m0004", "AML.M0004 Limit AI Service Query Volume and Rate"),
    ("aml-m0005", "AML.M0005 Control Access to AI Models and Data at Rest"),
    ("aml-m0014", "AML.M0014 Verify AI Artifacts"),
    ("aml-m0019", "AML.M0019 Control Access to AI Models and Data in Production"),
    ("aml-m0020", "AML.M0020 Generative AI Guardrails"),
    ("aml-m0023", "AML.M0023 Maintain an AI Bill of Materials"),
    ("aml-m0024", "AML.M0024 AI Telemetry Logging and Monitoring"),
    ("aml-m0025", "AML.M0025 Maintain AI Dataset Provenance"),
    ("aml-m0026", "AML.M0026 Manage AI Agent Service Access"),
    ("aml-m0028", "AML.M0028 Enforce Access Controls for AI Agent Tools"),
    ("aml-m0029", "AML.M0029 Human In-the-Loop for AI Agent Actions"),
    ("aml-m0030", "AML.M0030 Restrict AI Agent Tool Invocation on Untrusted Data"),
    ("aml-m0031", "AML.M0031 Memory Hardening"),
    ("aml-m0033", "AML.M0033 Input and Output Validation for AI Agent Components"),
    ("aml-m0036", "AML.M0036 Limit AI Workload Resource Consumption"),
]


def build() -> Checklist:
    items = [
        ChecklistItem(
            key,
            title,
            f"{prompt} ATLAS {VERSION}. Source: {SOURCE}",
        )
        for key, title, prompt in _TECHNIQUES
    ]
    for key, title in _MITIGATIONS:
        items.append(
            ChecklistItem(
                key,
                title,
                "Reference mitigation to consider while reviewing the related techniques. "
                f"ATLAS {VERSION}. Source: {SOURCE}",
            )
        )
    return Checklist(
        name="MITRE ATLAS v2026.12 (lab subset)",
        slug="mitre-atlas-2026-12",
        items=items,
    )
