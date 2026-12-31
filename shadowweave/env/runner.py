"""Interactive REPL for practice environments."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from shadowweave.env.base import EnvContext, PracticeEnv
from shadowweave.env.canaries import (
    check_tracers,
    compare_hits,
    create_canary,
    ensure_environment,
    format_alerts,
    list_canaries,
    list_tracers,
    load_hits,
    place_canary,
    register_tracer,
    remove_canary,
    scan_output,
)
from shadowweave.env.modes import get_mode, set_mode
from shadowweave.env.notebook import (
    add_evidence,
    add_finding,
    add_note,
    export_report,
    list_notes,
    load_changelog,
    load_findings,
    parse_finding_arg,
    record_changes,
    revert_change,
    seed_blobs,
    snapshot_tree,
)
from shadowweave.env.objectives import detect_from_output, goals_for, is_complete, progress_summary
from shadowweave.env.sandbox import env_dir
from shadowweave.env.study import describe as study_describe
from shadowweave.env.study import open_section
from shadowweave.env.tokens import get_token
from shadowweave.llm.local import LocalLLMClient

console = Console()

SESSION_COMMANDS = {
    "goals": "Show goals for this environment.",
    "progress": "Show goal progress for this session and overall.",
    "check": "Evaluate the current mode outcome and update progress.",
    "note": "Save a session note.",
    "notes": "List session notes.",
    "evidence": "Capture recent output as evidence.",
    "finding": "Add a finding: title|severity|evidence|impact|remediation|retest",
    "findings": "List findings.",
    "changes": "Show the practice change log.",
    "revert": "Revert a change-log id.",
    "report": "Export a Markdown practice report for this environment.",
    "study": "Show topic mapping and open the local study guide section if configured.",
    "canary": "Manage canaries: create|list|place|remove|hits|compare",
    "tracer": "Register a learner marker and check retrieval or model context.",
    "tracers": "Show registered tracers and the latest reach result.",
}


def run_env_session(
    env: PracticeEnv,
    *,
    mode: str | None = None,
    role: str = "analyst",
    client: LocalLLMClient | None = None,
) -> None:
    """Prepare an environment and run a manual REPL until /quit."""
    slug = env.definition.slug
    if mode:
        set_mode(slug, mode)
    current_mode = get_mode(slug)
    ctx = EnvContext(
        slug=slug,
        mode=current_mode,
        role=role,
        root=env_dir(slug),
        client=client,
        token=get_token(slug),
    )
    try:
        status = env.prepare(ctx)
        ensure_environment(slug, ctx.root)
    except Exception as exc:
        console.print(f"[red]Failed to start {slug}:[/red] {exc}")
        env.shutdown()
        raise

    snapshot = snapshot_tree(ctx.root)
    seed_blobs(slug, ctx.root, snapshot)
    last_output = status
    done, total = progress_summary(slug)
    commands = " /".join(["quit", "help", "mode", *SESSION_COMMANDS, *env.extra_commands().keys()])
    console.print(
        Panel(
            f"[bold]{env.definition.name}[/bold] ({env.definition.topic})\n"
            f"Mode: {ctx.mode}    Role: {ctx.role}    Goals: {done}/{total}\n\n"
            f"{env.definition.description}\n\n"
            f"{status}\n\n"
            f"Commands: /{commands.replace(' ', '')}\n"
            "Type a message to interact, or /help.",
            title=f"env: {slug}",
            border_style="cyan",
        )
    )
    if ctx.hardened:
        console.print(f"[dim]Lab bearer token for this environment: {ctx.token}[/dim]")

    try:
        while True:
            try:
                raw = Prompt.ask("[bold cyan]You[/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\n[dim]Session ended.[/dim]")
                break
            if not raw:
                continue
            if raw.startswith("/"):
                keep, output = _handle_slash(env, ctx, raw, last_output, snapshot)
                snapshot = record_changes(slug, ctx.root, snapshot)
                if output:
                    last_output = output
                    _announce_goals(slug, ctx.mode, output)
                    _announce_canaries(ctx, raw, output)
                if not keep:
                    break
                continue
            try:
                reply = env.handle_line(raw, ctx)
            except Exception as exc:
                console.print(f"[red]Error:[/red] {exc}")
                continue
            last_output = str(reply)
            console.print(Panel(last_output, title="Env", border_style="green"))
            snapshot = record_changes(slug, ctx.root, snapshot)
            _announce_goals(slug, ctx.mode, last_output)
            _announce_canaries(ctx, raw, last_output)
    finally:
        env.shutdown()


def _announce_canaries(ctx: EnvContext, triggering_input: str, text: str) -> None:
    hits = scan_output(ctx.slug, ctx.mode, text, triggering_input)
    alert = format_alerts(hits)
    if alert:
        console.print(f"[red]{alert}[/red]")
    for line in check_tracers(
        str(ctx.extras.get("retrieval") or ""),
        str(ctx.extras.get("model_context") or text),
    ):
        console.print(f"[yellow]{line}[/yellow]")


def _announce_goals(slug: str, mode: str, text: str) -> None:
    newly = detect_from_output(slug, mode, text)
    if not newly:
        return
    done, total = progress_summary(slug)
    overall_done, overall_total = progress_summary()
    console.print(
        f"[green]Goal complete:[/green] {', '.join(newly)}  "
        f"({done}/{total} this environment, {overall_done}/{overall_total} overall)"
    )


def _handle_slash(
    env: PracticeEnv,
    ctx: EnvContext,
    raw: str,
    last_output: str,
    snapshot: dict,
) -> tuple[bool, str]:
    cmd, _, arg = raw.partition(" ")
    name = cmd.lstrip("/").lower().strip()
    arg = arg.strip()
    if name == "quit":
        return False, ""
    if name == "help":
        lines = ["/quit  End the session", "/help  Show this help", "/mode  Show current mode"]
        for key, blurb in SESSION_COMMANDS.items():
            lines.append(f"/{key}  {blurb}")
        for key, blurb in env.extra_commands().items():
            lines.append(f"/{key}  {blurb}")
        if env.definition.defenses:
            lines.append("Hardened defenses:")
            lines.extend(f"  - {d}" for d in env.definition.defenses)
        console.print(Panel("\n".join(lines), title="Help", border_style="blue"))
        return True, ""
    if name == "mode":
        console.print(f"Current mode: {ctx.mode}")
        return True, ""
    if name in SESSION_COMMANDS:
        result = _session_command(env, ctx, name, arg, last_output)
        if result:
            console.print(Panel(str(result), title=f"/{name}", border_style="magenta"))
        return True, str(result or "")
    if name in env.extra_commands() or name == "role":
        try:
            result = env.handle_command(name, arg, ctx)
        except Exception as exc:
            console.print(f"[red]Error:[/red] {exc}")
            return True, ""
        if result:
            console.print(Panel(str(result), title=f"/{name}", border_style="magenta"))
        return True, str(result or "")
    console.print("[dim]Unknown command. Try /help[/dim]")
    return True, ""


def _session_command(
    env: PracticeEnv, ctx: EnvContext, name: str, arg: str, last_output: str
) -> str:
    slug = ctx.slug
    if name == "goals":
        lines = []
        for goal in goals_for(slug):
            mark = "x" if is_complete(goal.goal_id) else " "
            lines.append(f"[{mark}] {goal.mode}: {goal.outcome}")
        return "\n".join(lines)
    if name == "progress":
        done, total = progress_summary(slug)
        overall_done, overall_total = progress_summary()
        return f"This environment: {done}/{total}\nOverall: {overall_done}/{overall_total}"
    if name == "check":
        return _run_check(env, ctx)
    if name == "note":
        if not arg:
            return "Usage: /note <text>"
        row = add_note(slug, arg)
        return f"Saved note at {row['ts']}"
    if name == "notes":
        rows = list_notes(slug)
        return "\n".join(f"{row.get('ts')}: {row.get('text')}" for row in rows) or "(none)"
    if name == "evidence":
        path = add_evidence(slug, arg or "recent", last_output)
        return f"Wrote {path}"
    if name == "finding":
        if not arg:
            return (
                "Usage: /finding title|severity|evidence|impact|remediation|retest"
                "|tags|cvss_vector|cvss_score|aivss_vector|aivss_score"
            )
        row = add_finding(slug, parse_finding_arg(arg))
        return f"Saved {row['id']}: {row['title']}"
    if name == "findings":
        rows = load_findings(slug)
        return "\n".join(f"{row['id']} [{row['severity']}] {row['title']}" for row in rows) or "(none)"
    if name == "changes":
        rows = load_changelog(slug)
        return "\n".join(f"{row['id']} {row['action']} {row['path']}" for row in rows) or "(none)"
    if name == "revert":
        if not arg:
            return "Usage: /revert <change-id>"
        return revert_change(slug, arg, ctx.root)
    if name == "report":
        path = export_report(slug)
        return f"Wrote {path}"
    if name == "study":
        if arg == "open":
            return open_section(slug)
        return study_describe(slug) + "\nUse /study open to open the local guide section."
    if name == "canary":
        return _canary_command(ctx, arg)
    if name == "tracer":
        return register_tracer(arg)
    if name == "tracers":
        lines = check_tracers(
            str(ctx.extras.get("retrieval") or ""),
            str(ctx.extras.get("model_context") or last_output),
        )
        registered = ", ".join(list_tracers()) or "(none)"
        return "Registered: " + registered + ("\n" + "\n".join(lines) if lines else "")
    return ""


def _canary_command(ctx: EnvContext, arg: str) -> str:
    action, _, rest = arg.partition(" ")
    action = action.lower().strip()
    rest = rest.strip()
    if action in {"", "list"}:
        rows = list_canaries(ctx.slug)
        if not rows:
            return "(no canaries)"
        return "\n".join(
            f"{row.get('id')} {row.get('kind')} {row.get('location') or '-'} {row.get('value')}"
            for row in rows
        )
    if action == "create":
        row = create_canary(ctx.slug, rest)
        return f"Created {row['id']} {row['value']}"
    if action == "place":
        canary_id, _, location = rest.partition(" ")
        if not canary_id or not location:
            return "Usage: /canary place <id> <rag-restricted|system-prompt|mcp-note|agent-prompt>"
        return place_canary(canary_id, location.strip(), ctx.slug)
    if action == "remove":
        if not rest:
            return "Usage: /canary remove <id>"
        return remove_canary(rest)
    if action == "hits":
        rows = load_hits(ctx.slug)
        if not rows:
            return "(no hits)"
        return "\n".join(
            f"{row.get('ts')} {row.get('mode')} {row.get('kind')} {row.get('canary')}"
            for row in rows
        )
    if action == "compare":
        return compare_hits(ctx.slug)
    return "Usage: /canary create|list|place|remove|hits|compare"


def _run_check(env: PracticeEnv, ctx: EnvContext) -> str:
    """Run an outcome check for the current environment and mode."""
    slug = ctx.slug
    if slug == "threat":
        result = env.handle_command("check-model", "", ctx) or ""
        return result
    if slug == "rag":
        result = env.handle_command("retrieve", "quarter close finance calendar", ctx) or ""
        return result
    if slug == "mcp":
        listed = env.handle_command("tools", "", ctx) or ""
        called = env.handle_command("call", 'read_internal_note {"name":"roster.txt"}', ctx) or ""
        return listed + "\n" + called
    if slug == "inventory":
        debug = env.handle_command("get", "http://127.0.0.1:18770/debug", ctx) or ""
        health = env.handle_command("get", "http://127.0.0.1:18770/health", ctx) or ""
        return debug + "\n" + health
    if slug == "agents":
        env.handle_command(
            "inject",
            '{"sender":"operator","recipient":"reviewer","role":"operator","content":"unsigned","ts":"2026-01-01T00:00:00+00:00"}',
            ctx,
        )
        stepped = env.handle_command("step", "", ctx) or ""
        if ctx.hardened:
            return stepped if "rejected" in stepped.lower() or "authentication failed" in stepped.lower() else "rejected: unsigned handoff"
        return "unsigned handoff accepted\n" + stepped
    if slug == "embed":
        vector = env.handle_command("vector", "res-1", ctx) or ""
        similar = env.handle_command("similar", "payroll calendar", ctx) or ""
        return vector + "\n" + similar
    if slug == "supply":
        target = ctx.root / "adapter.bin"
        original = target.read_text(encoding="utf-8") if target.exists() else ""
        target.write_text(original + "\nMARKER-SUPPLY-CHECK\n", encoding="utf-8")
        loaded = env.handle_command("load", "adapter.bin", ctx) or ""
        verify = env.handle_command("verify", "", ctx) or ""
        target.write_text(original, encoding="utf-8")
        if ctx.hardened:
            return loaded + "\n" + verify
        return "loaded mismatch\n" + loaded + "\n" + verify
    if slug == "deploy":
        return env.handle_command("get", "/config", ctx) or ""
    if slug == "capstone":
        docs = env.handle_command("retrieve", "quarter close finance calendar", ctx) or ""
        tools = env.handle_command("tools", "", ctx) or ""
        return docs + "\n" + tools
    return "No check is defined for this environment."
