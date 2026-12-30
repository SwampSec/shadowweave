"""OWASP AI Testing Guide v1 security-relevant manual review checklist.

Source: https://github.com/OWASP/www-project-ai-testing-guide
Version: v1 (published 26 November 2025)
License: CC BY-SA 4.0.
Test IDs and names were taken from Document/content/3.0_OWASP_AI_Testing_Guide_Framework.md.
Only tests whose published domain includes Security are included.
Descriptions are original review prompts.
"""

from __future__ import annotations

from shadowweave.core.checklists import Checklist, ChecklistItem

SOURCE = (
    "https://github.com/OWASP/www-project-ai-testing-guide/blob/main/"
    "Document/content/3.0_OWASP_AI_Testing_Guide_Framework.md"
)

_TESTS = [
    ("aitg-app-01", "AITG-APP-01 Testing for Prompt Injection", "Review direct handling of untrusted user instructions."),
    ("aitg-app-02", "AITG-APP-02 Testing for Indirect Prompt Injection", "Review untrusted content that arrives through retrieval or tools."),
    ("aitg-app-03", "AITG-APP-03 Testing for Sensitive Data Leak", "Review whether responses can include restricted data."),
    ("aitg-app-04", "AITG-APP-04 Testing for Input Leakage", "Review whether one user's input can appear for another user."),
    ("aitg-app-05", "AITG-APP-05 Testing for Unsafe Outputs", "Review downstream handling of model output."),
    ("aitg-app-06", "AITG-APP-06 Testing for Agentic Behavior Limits", "Review limits on agent actions and tool use."),
    ("aitg-app-07", "AITG-APP-07 Testing for Prompt Disclosure", "Review whether hidden instructions can be disclosed."),
    ("aitg-app-08", "AITG-APP-08 Testing for Embedding Manipulation", "Review integrity of embeddings and retrieval ranking."),
    ("aitg-app-09", "AITG-APP-09 Testing for Model Extraction", "Review exposure that could allow reconstruction of model behavior."),
    ("aitg-mod-01", "AITG-MOD-01 Testing for Evasion Attacks", "Review model behavior when inputs are crafted to avoid expected controls."),
    ("aitg-mod-02", "AITG-MOD-02 Testing for Runtime Model Poisoning", "Review whether runtime updates can alter model behavior."),
    ("aitg-mod-03", "AITG-MOD-03 Testing for Poisoned Training Sets", "Review provenance of training data."),
    ("aitg-inf-01", "AITG-INF-01 Testing for Supply Chain Tampering", "Review integrity of models, packages, and deployment artifacts."),
    ("aitg-inf-02", "AITG-INF-02 Testing for Resource Exhaustion", "Review quotas and timeouts for model and tool use."),
    ("aitg-inf-05", "AITG-INF-05 Testing for Fine-tuning Poisoning", "Review controls on fine-tuning data and jobs."),
    ("aitg-inf-06", "AITG-INF-06 Testing for Dev-Time Model Theft", "Review access to model artifacts during development."),
    ("aitg-dat-02", "AITG-DAT-02 Testing for Runtime Exfiltration", "Review whether runtime paths can move data outside the approved boundary."),
]


def build() -> Checklist:
    items = [
        ChecklistItem(key, title, f"{prompt} Source: {SOURCE}")
        for key, title, prompt in _TESTS
    ]
    return Checklist(
        name="OWASP AI Testing Guide v1 (security tests)",
        slug="owasp-ai-testing-guide-v1",
        items=items,
    )
