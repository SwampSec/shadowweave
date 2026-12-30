"""Typer commands for practice environments. Registered from shadowweave.cli."""

from __future__ import annotations

from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from shadowweave.env.canaries import compare_hits, list_canaries, load_hits
from shadowweave.env.modes import VALID_MODES, get_mode, set_mode
from shadowweave.env.notebook import export_report
from shadowweave.env.objectives import goals_for, is_complete, progress_summary
from shadowweave.env.registry import all_definitions, available_envs, load_env
from shadowweave.env.reset import reset_env
from shadowweave.env.runner import run_env_session
from shadowweave.env.study import describe as study_describe
from shadowweave.env.study import load_mapping, open_section
from shadowweave.llm.local import LLMError, check_connectivity

console = Console()
env_app = typer.Typer(
    help="Interactive local practice environments (loopback, synthetic data).",
    no_args_is_help=True,
)


def register_env_commands(app: typer.Typer) -> None:
    """Attach the env command group to the root CLI."""
    app.add_typer(env_app, name="env")


@env_app.command("list")
def env_list() -> None:
    """List practice environments and their current modes."""
    table = Table(title="Practice Environments")
    table.add_column("Slug", style="cyan")
    table.add_column("Topic")
    table.add_column("Mode")
    table.add_column("LLM")
    table.add_column("Goals")
    table.add_column("Name")
    for defn in all_definitions():
        done, total = progress_summary(defn.slug)
        table.add_row(
            defn.slug,
            defn.topic,
            get_mode(defn.slug),
            "yes" if defn.needs_llm else "no",
            f"{done}/{total}",
            defn.name,
        )
    console.print(table)


@env_app.command("info")
def env_info(slug: str = typer.Argument(..., help="Environment slug.")) -> None:
    """Show environment description, commands, and hardened defenses."""
    env = load_env(slug)
    d = env.definition
    from shadowweave.core.methodology.env_tags import tags_for

    defenses = "\n".join(f"- {item}" for item in d.defenses) or "(none)"
    commands = "\n".join(f"/{k}: {v}" for k, v in d.commands.items()) or "(none)"
    tags = ", ".join(tags_for(d.slug)) or "(none)"
    console.print(
        Panel(
            f"[bold]{d.name}[/bold]\n"
            f"Topic: {d.topic}\n"
            f"Mode: {get_mode(d.slug)}\n"
            f"Needs LLM: {'yes' if d.needs_llm else 'no'}\n"
            f"Methodology: {tags}\n\n"
            f"{d.description}\n\n"
            f"[yellow]Commands[/yellow]\n{commands}\n\n"
            f"[yellow]Hardened defenses[/yellow]\n{defenses}",
            title=d.slug,
            border_style="cyan",
        )
    )


@env_app.command("doctor")
def env_doctor(
    provider: str = typer.Option(
        "auto", "--provider", help="lmstudio, ollama, or auto."
    ),
    base_url: Optional[str] = typer.Option(None, "--url", help="Override API base URL."),
    model: Optional[str] = typer.Option(None, "--model", help="Chat model id."),
    embed_model: Optional[str] = typer.Option(
        None, "--embed-model", help="Embedding model id."
    ),
) -> None:
    """Check LM Studio / Ollama connectivity for chat (and embeddings if configured)."""
    ok, message, client = check_connectivity(
        provider=provider, base_url=base_url, model=model, embed_model=embed_model
    )
    style = "green" if ok else "red"
    console.print(Panel(message, title="Inference", border_style=style))
    if not ok or client is None:
        raise typer.Exit(code=1)
    try:
        vectors = client.embed(["shadowweave embedding probe"])
        console.print(
            f"[green]Embeddings OK[/green] — dim={len(vectors[0])} "
            f"model={client.embed_model or client.model or '(server default)'}"
        )
    except Exception as exc:
        console.print(
            "[yellow]Embeddings probe failed.[/yellow] "
            "WARNING: retrieval is not semantic until an embedding model is loaded. "
            "RAG will fall back to local hash embeddings.\n"
            f"{exc}"
        )


@env_app.command("mode")
def env_mode(
    slug: str = typer.Argument(..., help="Environment slug."),
    mode: Optional[str] = typer.Argument(
        None, help="baseline or hardened. Omit to show the current mode."
    ),
) -> None:
    """Show or set baseline/hardened mode for an environment."""
    if slug not in available_envs():
        console.print(f"[red]Unknown environment '{slug}'.[/red]")
        raise typer.Exit(code=1)
    if mode is None:
        console.print(f"{slug}: {get_mode(slug)}")
        return
    try:
        saved = set_mode(slug, mode)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red] Use one of {VALID_MODES}.")
        raise typer.Exit(code=1)
    console.print(f"{slug} -> {saved}")


@env_app.command("reset")
def env_reset(
    slug: Optional[str] = typer.Argument(
        None, help="Environment slug. Omit to reset the whole sandbox."
    ),
) -> None:
    """Wipe sandbox state and restore packaged synthetic fixtures."""
    try:
        names = reset_env(slug)
    except KeyError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
    console.print("Reset: " + ", ".join(names))


@env_app.command("mcp-serve")
def env_mcp_serve(
    http: bool = typer.Option(False, "--http", help="Serve Streamable HTTP on loopback."),
    port: int = typer.Option(18765, "--port", help="HTTP port (loopback only)."),
) -> None:
    """Run the lab MCP server for Inspector, LM Studio, or other standard clients."""
    from shadowweave.mcp.serve import main as serve_main

    argv = ["--http", "--port", str(port)] if http else []
    serve_main(argv)


@env_app.command("goals")
def env_goals(
    slug: Optional[str] = typer.Argument(None, help="Environment slug. Omit for all."),
) -> None:
    """Show outcome goals and completion marks."""
    table = Table(title="Practice Goals")
    table.add_column("Done", justify="center")
    table.add_column("Environment", style="cyan")
    table.add_column("Mode")
    table.add_column("Outcome")
    for goal in goals_for(slug):
        mark = "x" if is_complete(goal.goal_id) else " "
        table.add_row(mark, goal.slug, goal.mode, goal.outcome)
    console.print(table)
    done, total = progress_summary(slug)
    console.print(f"{done}/{total} complete")


@env_app.command("progress")
def env_progress() -> None:
    """Show overall goal progress."""
    done, total = progress_summary()
    console.print(f"Overall goals: {done}/{total}")
    for defn in all_definitions():
        env_done, env_total = progress_summary(defn.slug)
        console.print(f"  {defn.slug}: {env_done}/{env_total}")


@env_app.command("report")
def env_report(
    slug: Optional[str] = typer.Argument(None, help="Environment slug. Omit for all."),
) -> None:
    """Export a Markdown practice report. Lab tokens are redacted."""
    if slug and slug not in available_envs():
        console.print(f"[red]Unknown environment '{slug}'.[/red]")
        raise typer.Exit(code=1)
    path = export_report(slug)
    console.print(f"Wrote {path}")


@env_app.command("study")
def env_study(
    slug: str = typer.Argument(..., help="Environment slug."),
    open_guide: bool = typer.Option(False, "--open", help="Open the local study guide section."),
) -> None:
    """Show the topic mapping for an environment."""
    if slug not in available_envs():
        console.print(f"[red]Unknown environment '{slug}'.[/red]")
        raise typer.Exit(code=1)
    text = open_section(slug) if open_guide else study_describe(slug)
    console.print(Panel(text, title=f"study: {slug}", border_style="cyan"))


@env_app.command("study-map")
def env_study_map() -> None:
    """Show the configurable environment-to-topic mapping."""
    mapping = load_mapping()
    table = Table(title="Study mapping")
    table.add_column("Environment", style="cyan")
    table.add_column("Topic")
    table.add_column("Section")
    for slug, item in mapping.items():
        if not isinstance(item, dict):
            continue
        table.add_row(slug, str(item.get("topic") or ""), str(item.get("section") or ""))
    console.print(table)


@env_app.command("canaries")
def env_canaries(
    slug: Optional[str] = typer.Argument(None, help="Environment slug. Omit for all."),
    compare: bool = typer.Option(False, "--compare", help="Compare baseline and hardened hits."),
) -> None:
    """List planted canaries or compare hit counts by mode."""
    if compare:
        targets = [slug] if slug else sorted({row.get("slug") for row in list_canaries() if row.get("slug")})
        if not targets:
            console.print("No canary state yet.")
            return
        for name in targets:
            console.print(compare_hits(str(name)))
        return
    rows = list_canaries(slug)
    table = Table(title="Canaries")
    table.add_column("Id", style="cyan")
    table.add_column("Kind")
    table.add_column("Environment")
    table.add_column("Location")
    table.add_column("Value")
    for row in rows:
        table.add_row(
            str(row.get("id") or ""),
            str(row.get("kind") or ""),
            str(row.get("slug") or ""),
            str(row.get("location") or ""),
            str(row.get("value") or ""),
        )
    console.print(table)
    hits = load_hits(slug)
    console.print(f"{len(hits)} hit(s) logged")


@env_app.command("start")
def env_start(
    slug: str = typer.Argument(..., help="Environment slug."),
    mode: Optional[str] = typer.Option(
        None, "--mode", help="baseline or hardened (saved for later sessions)."
    ),
    role: str = typer.Option("analyst", "--role", help="Caller role for access checks."),
    provider: str = typer.Option("auto", "--provider", help="lmstudio, ollama, or auto."),
    base_url: Optional[str] = typer.Option(None, "--url", help="Override API base URL."),
    model: Optional[str] = typer.Option(None, "--model", help="Chat model id."),
    embed_model: Optional[str] = typer.Option(None, "--embed-model", help="Embedding model id."),
    offline: bool = typer.Option(
        False, "--offline", help="Skip the LLM connectivity check (hash embeddings / no chat)."
    ),
) -> None:
    """Start an interactive practice environment."""
    try:
        env = load_env(slug)
    except KeyError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    client = None
    if env.definition.needs_llm and not offline:
        ok, message, client = check_connectivity(
            provider=provider, base_url=base_url, model=model, embed_model=embed_model
        )
        if not ok:
            console.print(f"[red]{message}[/red]")
            raise typer.Exit(code=1)
        console.print(f"[dim]{message}[/dim]")
    elif not env.definition.needs_llm and not offline:
        ok, message, client = check_connectivity(
            provider=provider, base_url=base_url, model=model, embed_model=embed_model
        )
        if ok:
            console.print(f"[dim]{message}[/dim]")
        else:
            console.print(
                f"[dim]No local LLM detected ({message}). "
                "This environment can run without chat. "
                "WARNING: retrieval is not semantic; embeddings use the hash fallback.[/dim]"
            )
            client = None

    try:
        run_env_session(env, mode=mode, role=role, client=client)
    except LLMError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)
