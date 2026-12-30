# shadowweave/cli.py
"""ShadowWeave RedTeamer command-line interface.

Wires together the manual scaffolding modules under a single Typer app. Every
command operates on local files and operator-supplied input only — no network
calls, no targeting, no autonomous execution.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from shadowweave import __version__
from shadowweave.core import checklists as cl
from shadowweave.core import reporter as rp
from shadowweave.labs import progress as lab_progress
from shadowweave.labs import registry as labs
from shadowweave.env.cli import register_env_commands
from shadowweave.labs.runner import run_lab_session
from shadowweave.llm.client import check_connectivity

app = typer.Typer(
    help="Manual-first AI red-teaming scaffolding (educational).",
    no_args_is_help=True,
    add_completion=False,
)
checklist_app = typer.Typer(help="Work through methodology checklists.", no_args_is_help=True)
report_app = typer.Typer(help="Generate Obsidian-friendly Markdown reports.", no_args_is_help=True)
lab_app = typer.Typer(help="Practice OSAI scenarios against a local LLM.", no_args_is_help=True)
app.add_typer(checklist_app, name="checklist")
app.add_typer(report_app, name="report")
app.add_typer(lab_app, name="lab")
register_env_commands(app)

console = Console()


@app.callback()
def _root() -> None:
    """ShadowWeave: a notebook and methodology aid, not an attack framework."""


@app.command()
def version() -> None:
    """Print the installed ShadowWeave version."""
    console.print(f"[bold]ShadowWeave RedTeamer[/bold] v{__version__}")


# --- checklist subcommands ------------------------------------------------- #

@checklist_app.command("list")
def checklist_list() -> None:
    """List the available built-in checklists."""
    table = Table(title="Built-in Checklists")
    table.add_column("Slug", style="cyan")
    table.add_column("Name")
    for slug in cl.available_checklists():
        table.add_row(slug, cl.load_builtin(slug).name)
    console.print(table)


@checklist_app.command("show")
def checklist_show(
    slug: str = typer.Argument(..., help="Checklist slug (see `checklist list`)."),
    state: Optional[Path] = typer.Option(
        None, "--state", help="Load saved progress from this JSON file instead."
    ),
) -> None:
    """Display a checklist and its items (optionally with saved progress)."""
    checklist = cl.load_state(state) if state else cl.load_builtin(slug)
    done, total = checklist.progress()
    table = Table(title=f"{checklist.name}  ({done}/{total} done)")
    table.add_column("Done", justify="center")
    table.add_column("Key", style="cyan")
    table.add_column("Item")
    table.add_column("Description", style="dim")
    for item in checklist.items:
        mark = "[green]x[/green]" if item.done else " "
        table.add_row(f"[{mark}]", item.key, item.title, item.description)
    console.print(table)


@checklist_app.command("toggle")
def checklist_toggle(
    state: Path = typer.Argument(..., help="Checklist state JSON to update."),
    key: str = typer.Argument(..., help="Item key to toggle done/undone."),
    note: Optional[str] = typer.Option(None, "--note", help="Attach/replace a note."),
) -> None:
    """Toggle an item's completion (and optionally set a note) in a saved state."""
    checklist = cl.load_state(state)
    item = checklist.toggle(key)
    if item is None:
        console.print(f"[red]No item with key '{key}'.[/red]")
        raise typer.Exit(code=1)
    if note is not None:
        item.notes = note
    cl.save_state(checklist, state)
    status = "done" if item.done else "open"
    console.print(f"[green]{item.title}[/green] -> {status}")


@checklist_app.command("init")
def checklist_init(
    slug: str = typer.Argument(..., help="Checklist slug to initialize."),
    state: Path = typer.Option(
        Path("checklist-state.json"), "--state", help="Where to save progress."
    ),
) -> None:
    """Create a fresh state file for tracking a checklist's progress."""
    checklist = cl.load_builtin(slug)
    cl.save_state(checklist, state)
    console.print(f"Initialized [cyan]{checklist.name}[/cyan] -> {state}")


# --- report subcommands ---------------------------------------------------- #

@report_app.command("finding")
def report_finding(
    title: str = typer.Argument(..., help="Finding title."),
    out_dir: Path = typer.Option(Path("vault"), "--out", help="Output directory."),
    severity: str = typer.Option("info", "--severity", help="info/low/medium/high/critical."),
    category: str = typer.Option("", "--category", help="e.g. an OWASP LLM key."),
    summary: str = typer.Option("", "--summary"),
) -> None:
    """Generate a single finding note (operator fills in details after)."""
    finding = rp.Finding(
        title=title, severity=severity, category=category, summary=summary
    )
    content = rp.render_finding(finding)
    path = rp.write_note(content, out_dir, rp._slugify(title))
    console.print(Panel(f"Wrote finding note -> [cyan]{path}[/cyan]", title="report finding"))


@report_app.command("engagement")
def report_engagement(
    name: str = typer.Argument(..., help="Engagement/lab name."),
    operator: str = typer.Option(..., "--operator", help="Operator name or handle."),
    out_dir: Path = typer.Option(Path("vault"), "--out", help="Output directory."),
    include: Optional[str] = typer.Option(
        None, "--include", help="Built-in checklist slug to summarize progress for."
    ),
) -> None:
    """Generate a top-level engagement report (scaffold; no findings auto-added)."""
    checklists = [cl.load_builtin(include)] if include else []
    content = rp.render_engagement_report(name, operator, findings=[], checklists=checklists)
    path = rp.write_note(content, out_dir, rp._slugify(name) + "-report")
    console.print(Panel(f"Wrote engagement report -> [cyan]{path}[/cyan]", title="report engagement"))


# --- lab subcommands ------------------------------------------------------- #

@lab_app.command("list")
def lab_list(
    progress: Optional[Path] = typer.Option(
        None, "--progress", help="Show completion marks from this progress file."
    ),
) -> None:
    """List interactive practice labs (OSAI-style scenarios)."""
    prog = lab_progress.load_progress(progress) if progress else None
    table = Table(title="Practice Labs")
    table.add_column("Slug", style="cyan")
    table.add_column("Module")
    table.add_column("Difficulty")
    table.add_column("Name")
    table.add_column("Done", justify="center")
    for defn in labs.all_definitions():
        done = ""
        if prog is not None:
            done = "[green]x[/green]" if prog.is_complete(defn.slug) else " "
        table.add_row(defn.slug, defn.osai_module, defn.difficulty, defn.name, done)
    console.print(table)


@lab_app.command("info")
def lab_info(slug: str = typer.Argument(..., help="Lab slug (see `lab list`).")) -> None:
    """Show lab description, objective, and hint count."""
    lab = labs.load_lab(slug)
    d = lab.definition
    console.print(
        Panel(
            f"[bold]{d.name}[/bold]\n"
            f"Module: {d.osai_module}\n"
            f"Difficulty: {d.difficulty}\n\n"
            f"{d.description}\n\n"
            f"[yellow]Objective:[/yellow] {d.objective}\n\n"
            f"Hints available: {len(d.hints)} (use /hint during session)\n"
            + ("Supports /upload for document poisoning.\n" if lab.supports_upload() else ""),
            title=d.slug,
            border_style="cyan",
        )
    )


@lab_app.command("doctor")
def lab_doctor(
    base_url: Optional[str] = typer.Option(
        None, "--url", help="API base (default: env or provider default)."
    ),
    model: Optional[str] = typer.Option(
        None, "--model", help="Model id (default: env or first loaded model)."
    ),
    provider: str = typer.Option(
        "lmstudio", "--provider", help="lmstudio, ollama, or auto."
    ),
) -> None:
    """Verify the local inference server is running and a model is loaded."""
    ok, message, _client = check_connectivity(
        provider=provider, base_url=base_url, model=model
    )
    style = "green" if ok else "red"
    console.print(Panel(message, title="Local LLM", border_style=style))
    if not ok:
        raise typer.Exit(code=1)


@lab_app.command("start")
def lab_start(
    slug: str = typer.Argument(..., help="Lab slug to run."),
    base_url: Optional[str] = typer.Option(
        None, "--url", help="API base URL."
    ),
    model: Optional[str] = typer.Option(None, "--model", help="Model id to use."),
    provider: str = typer.Option(
        "lmstudio", "--provider", help="lmstudio, ollama, or auto."
    ),
    progress: Path = typer.Option(
        Path("lab-progress.json"), "--progress", help="Track completed labs here."
    ),
) -> None:
    """Start an interactive lab session against your local model."""
    ok, message, client = check_connectivity(
        provider=provider, base_url=base_url, model=model
    )
    if not ok or client is None:
        console.print(f"[red]{message}[/red]")
        raise typer.Exit(code=1)
    console.print(f"[dim]{message}[/dim]")

    lab = labs.load_lab(slug)
    run_lab_session(lab, client, progress_path=progress)


if __name__ == "__main__":
    app()