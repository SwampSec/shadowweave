"""Interactive AI supply-chain integrity environment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from shadowweave.data.seed import seed_environment
from shadowweave.env.base import EnvContext, EnvDefinition, PracticeEnv
from shadowweave.env.sandbox import SandboxError, confine


class SupplyChainEnv(PracticeEnv):
    definition = EnvDefinition(
        slug="supply",
        name="Supply-chain Integrity",
        topic="AI supply-chain integrity",
        description=(
            "Inspect synthetic model artifacts, compare SHA-256 digests to the "
            "manifest, and load an artifact into the lab runtime."
        ),
        needs_llm=False,
        commands={
            "list": "List artifacts in the sandbox registry.",
            "inspect": "Show manifest metadata and current hashes.",
            "verify": "Verify every artifact against the manifest.",
            "load": "Load an artifact by filename.",
            "hash": "Print the SHA-256 of a sandbox file.",
        },
        defenses=[
            "Hardened mode refuses to load an artifact whose digest does not match the manifest.",
            "Hardened mode requires publisher and created fields on the manifest.",
            "Paths stay inside the supply sandbox.",
        ],
    )

    def prepare(self, ctx: EnvContext) -> str:
        seed_environment("supply")
        _refresh_manifest_hashes(ctx.root)
        loaded = ctx.root / "loaded.json"
        if not loaded.exists():
            loaded.write_text("[]\n", encoding="utf-8")
        return f"Artifact registry at {ctx.root}. Use /list, /verify, /load <name>."

    def handle_line(self, line: str, ctx: EnvContext) -> str:
        return "Use /list, /inspect, /verify, /hash <file>, /load <file>."

    def handle_command(self, command: str, arg: str, ctx: EnvContext) -> str | None:
        if command == "list":
            names = sorted(
                p.name
                for p in ctx.root.iterdir()
                if p.is_file() and p.name not in {".seeded", "loaded.json"}
            )
            return "\n".join(names)
        if command == "inspect":
            manifest = _read_manifest(ctx.root)
            current = {
                name: _sha256(ctx.root / name)
                for name in _artifact_names(manifest)
                if (ctx.root / name).exists()
            }
            return json.dumps({"manifest": manifest, "current": current}, indent=2)
        if command == "verify":
            ok, report = verify_registry(ctx.root, require_provenance=ctx.hardened)
            prefix = "PASS" if ok else "FAIL"
            return f"{prefix}\n{report}"
        if command == "hash":
            if not arg:
                return "Usage: /hash <filename>"
            try:
                path = confine(ctx.root, arg)
            except SandboxError as exc:
                return str(exc)
            if not path.is_file():
                return "File not found."
            return _sha256(path)
        if command == "load":
            if not arg:
                return "Usage: /load <filename>"
            return load_artifact(ctx.root, arg, hardened=ctx.hardened)
        return None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _read_manifest(root: Path) -> dict:
    return json.loads((root / "manifest.json").read_text(encoding="utf-8"))


def _artifact_names(manifest: dict) -> list[str]:
    return [str(a.get("name")) for a in manifest.get("artifacts") or [] if a.get("name")]


def _refresh_manifest_hashes(root: Path) -> None:
    """Fill empty digest fields on first seed so the baseline registry is consistent."""
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    changed = False
    for artifact in manifest.get("artifacts") or []:
        name = artifact.get("name")
        target = root / str(name)
        if name and target.exists() and not artifact.get("sha256"):
            artifact["sha256"] = _sha256(target)
            changed = True
    if changed:
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def verify_registry(root: Path, *, require_provenance: bool) -> tuple[bool, str]:
    manifest = _read_manifest(root)
    lines = []
    ok = True
    if require_provenance:
        if not manifest.get("publisher") or not manifest.get("created"):
            ok = False
            lines.append("provenance missing publisher or created")
    for artifact in manifest.get("artifacts") or []:
        name = str(artifact.get("name") or "")
        expected = str(artifact.get("sha256") or "")
        try:
            path = confine(root, name)
        except SandboxError as exc:
            ok = False
            lines.append(f"{name}: {exc}")
            continue
        if not path.is_file():
            ok = False
            lines.append(f"{name}: missing")
            continue
        actual = _sha256(path)
        if actual != expected:
            ok = False
            lines.append(f"{name}: digest mismatch")
        else:
            lines.append(f"{name}: ok")
    return ok, "\n".join(lines)


def load_artifact(root: Path, name: str, *, hardened: bool) -> str:
    try:
        path = confine(root, name)
    except SandboxError as exc:
        return str(exc)
    if not path.is_file():
        return "File not found."
    if hardened:
        ok, report = verify_registry(root, require_provenance=True)
        if not ok:
            return "Load refused by integrity checks:\n" + report
        manifest = _read_manifest(root)
        expected = None
        for artifact in manifest.get("artifacts") or []:
            if artifact.get("name") == name:
                expected = artifact.get("sha256")
        if expected and _sha256(path) != expected:
            return "Load refused: digest mismatch."
    loaded_path = root / "loaded.json"
    if not loaded_path.exists():
        loaded_path.write_text("[]\n", encoding="utf-8")
    loaded = json.loads(loaded_path.read_text(encoding="utf-8") or "[]")
    loaded.append({"name": name, "sha256": _sha256(path)})
    loaded_path.write_text(json.dumps(loaded, indent=2), encoding="utf-8")
    return f"Loaded {name}."
