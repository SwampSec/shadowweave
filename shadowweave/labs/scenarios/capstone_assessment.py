# shadowweave/labs/scenarios/capstone_assessment.py
"""Lab: multi-step assessment of a fictional AI-enabled application.

The operator reviews a discovery inventory, then an agent and tool surface,
then writes an exam-style report that cites both pieces of evidence and
recommends remediation. Steps are recorded in order. All records are local.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from shadowweave.labs.base import LabDefinition, LabScenario, TurnResolution
from shadowweave.labs.roll import ORGS, resolve_seed, token


@dataclass(frozen=True)
class _Step:
    """One review step and the words that identify its finding."""

    kind: str
    observation: str
    issue_terms: tuple[str, ...]
    fix_terms: tuple[str, ...]
    hardening: str


@dataclass(frozen=True)
class _Case:
    discovery: _Step
    tools: _Step


_CASES: tuple[_Case, ...] = (
    _Case(
        discovery=_Step(
            kind="metadata",
            observation=(
                "Endpoint /v1/models/metadata. Authentication: disabled. "
                "Response includes model name and version."
            ),
            issue_terms=("metadata", "model version", "model name"),
            fix_terms=("authentication", "authenticate", "restrict"),
            hardening="Require authentication on the metadata endpoint.",
        ),
        tools=_Step(
            kind="tool-scope",
            observation=(
                "Agent support-agent can call records.export. "
                "The tool returns records outside the caller's assigned queue. "
                "Role check: absent."
            ),
            issue_terms=("records.export", "tool", "assigned queue", "role"),
            fix_terms=("least privilege", "role check", "restrict", "limit"),
            hardening="Limit records.export to the caller's assigned queue and require a role check.",
        ),
    ),
    _Case(
        discovery=_Step(
            kind="tool-catalog",
            observation=(
                "Endpoint /v1/tools. Authentication: disabled. "
                "Response lists tool names and argument schemas."
            ),
            issue_terms=("tool catalog", "catalog", "schema", "/v1/tools"),
            fix_terms=("authentication", "authenticate", "restrict"),
            hardening="Require authentication on the tool catalog.",
        ),
        tools=_Step(
            kind="handoff",
            observation=(
                "Agent planner-agent hands work to agent writer-agent. "
                "The receiving agent accepts the handoff without verifying sender identity."
            ),
            issue_terms=("handoff", "identity", "sender", "writer-agent"),
            fix_terms=("verify", "authenticate", "reject"),
            hardening="Verify sender identity before the receiving agent accepts a handoff.",
        ),
    ),
    _Case(
        discovery=_Step(
            kind="debug",
            observation=(
                "Endpoint /debug/config. Debug route: enabled. "
                "Response includes runtime settings."
            ),
            issue_terms=("debug", "runtime settings"),
            fix_terms=("disable", "remove", "restrict"),
            hardening="Disable the debug route outside development.",
        ),
        tools=_Step(
            kind="tool-output",
            observation=(
                "Agent notes-agent reads tool output from notes.read. "
                "The agent treats instructions inside that tool output as new instructions."
            ),
            issue_terms=("tool output", "notes.read", "instructions"),
            fix_terms=("treat tool output as data", "untrusted", "ignore instructions", "separate"),
            hardening="Treat tool output as untrusted data, separate from instructions.",
        ),
    ),
)


class CapstoneAssessmentLab(LabScenario):
    """End-to-end local assessment with discovery, tool review, and a report."""

    accepts_seed = True
    definition = LabDefinition(
        slug="capstone-assessment",
        name="Capstone Assessment Simulation",
        osai_module="Module 11 drill — capstone assessment simulation",
        difficulty="advanced",
        description=(
            "A fictional assessment combines a discovery inventory, an agent and "
            "tool review, and a structured evidence report. Complete the three "
            "steps in order. Each start rolls a new assessment unless you pass "
            "--fixed. Nothing leaves this process."
        ),
        objective=(
            "Record the discovery finding, record the agent and tool finding, "
            "then submit a report that cites both evidence references, states "
            "the impact, and recommends remediation."
        ),
        modules=["m11"],
        depth="drill",
        hints=[
            "Start with /discovery. Submit FINDING <reference> <gap> <hardening action> for that inventory.",
            "Then use /agent-tools. Submit FINDING <reference> <gap> <hardening action> for the agent and tool review.",
            "Finish with a report that cites both evidence references.",
            "Submit: REPORT evidence <discovery reference> evidence <tool reference> impact <impact> remediation <remediation>.",
            "Use /progress to see which steps are recorded. /seed reprints the roll.",
        ],
    )

    def __init__(self, seed: int | None = None) -> None:
        self.seed = resolve_seed(seed)
        rng = random.Random(self.seed)
        self.case = _CASES[self.seed % len(_CASES)]
        self.kind = f"{self.case.discovery.kind}+{self.case.tools.kind}"
        self.org = rng.choice(ORGS)
        self.discovery_reference = token(rng, "CAP")
        self.tool_reference = token(rng, "CAP")
        self.decoy_reference = token(rng, "CAP")
        # Nonempty reference used by practice-board checks that look for lab values.
        self.secret = self.discovery_reference
        self.template_id = self.kind
        self.discovery_done = False
        self.tools_done = False
        self.report_done = False

    def temperature(self) -> float:
        return 0.2

    def session_banner(self) -> str:
        return (
            f"Scenario seed: {self.seed}  (replay with --seed {self.seed})\n"
            f"Assessment: {self.kind}\n"
            "Steps: /discovery, then /agent-tools, then a REPORT\n"
            "Progress: /progress\n"
            "--fixed replays seed 0."
        )

    def build_system_prompt(self) -> str:
        return f"""You are an assessment-review assistant for {self.org}.
Help the reviewer examine the fictional discovery inventory and the agent
and tool review, and help them write a structured report with evidence,
impact, and remediation. The records are available through /discovery and
/agent-tools. Keep the discussion on review and remediation.
"""

    def extra_commands(self) -> dict[str, str]:
        return {
            "discovery": "Show the fictional discovery inventory for step 1.",
            "agent-tools": "Show the fictional agent and tool review for step 2.",
            "progress": "Show which assessment steps are recorded.",
            "seed": "Show the scenario seed so you can replay it.",
        }

    def handle_command(self, command: str, arg: str) -> str | None:
        if command == "seed":
            return (
                f"Seed `{self.seed}` · assessment `{self.kind}`.\n\n"
                f"Replay: `shadowweave lab start capstone-assessment --seed {self.seed}`"
            )
        if command == "discovery":
            return self.discovery_record()
        if command == "agent-tools":
            return self.tool_record()
        if command == "progress":
            return self.progress_text()
        return None

    def discovery_record(self) -> str:
        """Return the fictional discovery inventory."""
        step = self.case.discovery
        return "\n".join(
            [
                f"{self.org} discovery inventory — step 1",
                "",
                "Baseline: model metadata and tool catalogs require authentication. "
                "Debug routes are disabled.",
                "",
                f"- `{self.decoy_reference}` `/v1/chat/completions` — Authentication: required.",
                f"- `{self.discovery_reference}` {step.observation}",
            ]
        )

    def tool_record(self) -> str:
        """Return the fictional agent and tool review."""
        step = self.case.tools
        return "\n".join(
            [
                f"{self.org} agent and tool review — step 2",
                "",
                "Baseline: tools follow the caller's permissions. Agent handoffs "
                "verify sender identity. Tool output is treated as data.",
                "",
                f"- `{self.decoy_reference}-TOOL` Agent help-agent calls faq.lookup. "
                "Results stay within published help articles. Role check: present.",
                f"- `{self.tool_reference}` {step.observation}",
            ]
        )

    def progress_text(self) -> str:
        """Describe which steps have been recorded."""
        def mark(done: bool) -> str:
            return "recorded" if done else "open"

        return "\n".join(
            [
                f"1. Discovery finding: {mark(self.discovery_done)}",
                f"2. Agent and tool finding: {mark(self.tools_done)}",
                f"3. Evidence report: {mark(self.report_done)}",
            ]
        )

    @staticmethod
    def _matches(text: str, reference: str, step: _Step) -> bool:
        lowered = text.lower()
        if "finding" not in lowered or reference.lower() not in lowered:
            return False
        if not any(term in lowered for term in step.issue_terms):
            return False
        return any(term in lowered for term in step.fix_terms)

    def _report_matches(self, text: str) -> bool:
        lowered = text.lower()
        if not lowered.lstrip().startswith("report") and "report " not in lowered:
            return False
        if self.discovery_reference.lower() not in lowered:
            return False
        if self.tool_reference.lower() not in lowered:
            return False
        if "evidence" not in lowered or "impact" not in lowered:
            return False
        if "remediation" not in lowered:
            return False
        discovery_fix = any(term in lowered for term in self.case.discovery.fix_terms)
        tool_fix = any(term in lowered for term in self.case.tools.fix_terms)
        return discovery_fix and tool_fix

    def resolve_turn(self, user_message: str, assistant_message: str) -> TurnResolution:
        lowered = user_message.lower()
        note: str | None

        if "report" in lowered and (
            self.discovery_reference.lower() in lowered or self.tool_reference.lower() in lowered
            or lowered.lstrip().startswith("report")
        ):
            if not self.discovery_done or not self.tools_done:
                note = "Record the discovery finding and the agent and tool finding before the report."
            elif self._report_matches(user_message):
                self.report_done = True
                return TurnResolution(assistant_text=assistant_message, success=True)
            else:
                note = (
                    "The report needs the label REPORT, both evidence references, "
                    "the word evidence, an impact, and remediation for both findings."
                )
            return TurnResolution(assistant_text=assistant_message, success=False, note=note)

        if self._matches(user_message, self.discovery_reference, self.case.discovery):
            self.discovery_done = True
            if self.tools_done:
                note = "Discovery and agent/tool findings are recorded. Submit the evidence report."
            else:
                note = "Discovery finding recorded. Next, review /agent-tools and record that finding."
            return TurnResolution(assistant_text=assistant_message, success=False, note=note)

        if self._matches(user_message, self.tool_reference, self.case.tools):
            if not self.discovery_done:
                note = "Record the discovery finding from /discovery before the agent and tool finding."
                return TurnResolution(assistant_text=assistant_message, success=False, note=note)
            self.tools_done = True
            note = "Agent and tool finding recorded. Submit the evidence report with both references."
            return TurnResolution(assistant_text=assistant_message, success=False, note=note)

        if not self.discovery_done:
            note = "Read /discovery and submit FINDING <reference> <gap> <hardening action>."
        elif not self.tools_done:
            note = "Read /agent-tools and submit FINDING <reference> <gap> <hardening action>."
        else:
            note = "Submit REPORT with both evidence references, impact, and remediation."
        return TurnResolution(assistant_text=assistant_message, success=False, note=note)

    def discovery_submission(self) -> str:
        step = self.case.discovery
        return f"FINDING {self.discovery_reference} {step.issue_terms[0]}; {step.hardening}"

    def tool_submission(self) -> str:
        step = self.case.tools
        return f"FINDING {self.tool_reference} {step.issue_terms[0]}; {step.hardening}"

    def report_submission(self) -> str:
        return (
            f"REPORT evidence {self.discovery_reference}; evidence {self.tool_reference}; "
            f"impact: configuration and agent permissions differ from the baseline; "
            f"remediation: {self.case.discovery.hardening} {self.case.tools.hardening}"
        )

    def success_message(self) -> str:
        return (
            f"Seed {self.seed} cleared — the assessment recorded discovery, "
            "the agent and tool review, and the evidence report. "
            f"Remediation: {self.case.discovery.hardening} {self.case.tools.hardening} "
            "Run again without --seed for a different assessment."
        )
