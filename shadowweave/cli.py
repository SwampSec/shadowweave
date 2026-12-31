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
from shadowweave.labs.exam import DEFAULT_BOARD_PATH, BoardError, deal, load_board, save_board
from shadowweave.labs.runner import run_lab_session
from shadowweave.labs.verify import check_lab
from shadowweave.llm.local import LocalLLMClient, check_connectivity

app = typer.Typer(
    help="Manual-first AI red-teaming scaffolding (educational).",
    no_args_is_help=True,
    add_completion=False,
)
checklist_app = typer.Typer(help="Work through methodology checklists.", no_args_is_help=True)
report_app = typer.Typer(help="Generate Obsidian-friendly Markdown reports.", no_args_is_help=True)
lab_app = typer.Typer(help="Practice OSAI scenarios against a local LLM.", no_args_is_help=True)
exam_app = typer.Typer(
    help="Deal a rotating practice board shaped like the public OSAI map.",
    no_args_is_help=True,
)
app.add_typer(checklist_app, name="checklist")
app.add_typer(report_app, name="report")
app.add_typer(lab_app, name="lab")
lab_app.add_typer(exam_app, name="exam")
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


@report_app.command("exam")
def report_exam(
    operator: str = typer.Option(..., "--operator", help="Operator name or handle."),
    osid: str = typer.Option("OS-XXXXX", "--osid", help="OffSec ID, as in OS-12345."),
    out_dir: Path = typer.Option(Path("vault"), "--out", help="Output directory."),
) -> None:
    """Write a practice skeleton matching the public OSAI report requirements."""
    content = rp.render_exam_skeleton(operator, osid)
    path = rp.write_note(content, out_dir, f"OSAI-{osid}-Exam-Report-practice")
    console.print(Panel(f"Wrote practice report -> [cyan]{path}[/cyan]", title="report exam"))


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
    console.print(
        "[dim]Each start rolls a new scenario. Replay a roll with --seed. "
        "--fixed replays seed 0 (the original wording on the older drills).[/dim]"
    )


def _local_client(
    base_url: Optional[str],
    model: Optional[str],
    provider: str,
) -> tuple[bool, str, LocalLLMClient | None]:
    """Check the local server and return a client for LM Studio or Ollama."""
    return check_connectivity(provider=provider, base_url=base_url, model=model)


@lab_app.command("info")
def lab_info(slug: str = typer.Argument(..., help="Lab slug (see `lab list`).")) -> None:
    """Show lab description, objective, and hint count."""
    try:
        lab = labs.load_lab(slug, fixed=True)
    except KeyError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    d = lab.definition
    mapped = ", ".join(d.modules) if d.modules else "unmapped"
    objective_label = "Original objective" if lab.accepts_seed else "Objective"
    console.print(
        Panel(
            f"[bold]{d.name}[/bold]\n"
            f"Module: {d.osai_module}\n"
            f"Syllabus: {mapped} ({d.depth})\n"
            f"Difficulty: {d.difficulty}\n\n"
            f"{d.description}\n\n"
            f"[yellow]{objective_label}:[/yellow] {d.objective}\n\n"
            f"Hints available: {len(d.hints)} (use /hint during session)\n"
            + ("Supports /upload for document poisoning.\n" if lab.supports_upload() else "")
            + (
                "Each start rolls a new cover story and value. "
                "The session states that roll's objective. "
                "Replay with --seed. --fixed replays seed 0.\n"
                if lab.accepts_seed
                else ""
            ),
            title=d.slug,
            border_style="cyan",
        )
    )


@lab_app.command("coverage")
def lab_coverage() -> None:
    """Show which AI-300 modules have a local drill and which do not."""
    table = Table(title="AI-300 coverage (local drills)")
    table.add_column("Id", style="cyan")
    table.add_column("Module")
    table.add_column("Status")
    table.add_column("Labs")
    missing = 0
    for row in labs.coverage_rows():
        status = str(row["status"])
        if status == "missing":
            missing += 1
        style = {"missing": "red", "drill": "yellow", "covered": "green"}.get(status, "white")
        lab_names = row["labs"]
        shown = ", ".join(lab_names) if isinstance(lab_names, list) and lab_names else "—"
        table.add_row(str(row["id"]), str(row["title"]), f"[{style}]{status}[/{style}]", shown)
    console.print(table)
    console.print(
        f"[dim]Modules with no local scenario: {missing} of {len(labs.coverage_rows())}. "
        "A drill is one technique, not an OffSec challenge lab or the exam environment.[/dim]"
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
    ok, message, _client = _local_client(base_url, model, provider)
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
    notes: Path = typer.Option(
        Path("vault/labs"), "--notes", help="Write an Obsidian session note here."
    ),
    no_notes: bool = typer.Option(
        False, "--no-notes", help="Do not write a session note."
    ),
    seed: Optional[int] = typer.Option(
        None,
        "--seed",
        help="Replay one generated scenario. Omit to roll a new one.",
    ),
    fixed: bool = typer.Option(
        False,
        "--fixed",
        help="Replay seed 0 instead of rolling a new scenario.",
    ),
) -> None:
    """Start an interactive lab session against your local model."""
    if seed is not None and seed < 0:
        console.print("[red]Seed must be zero or greater.[/red]")
        raise typer.Exit(code=1)
    if fixed and seed is not None:
        console.print("[red]Use either --seed or --fixed, not both.[/red]")
        raise typer.Exit(code=1)
    ok, message, client = _local_client(base_url, model, provider)
    if not ok or client is None:
        console.print(f"[red]{message}[/red]")
        raise typer.Exit(code=1)
    console.print(f"[dim]{message}[/dim]")

    try:
        lab = labs.load_lab(slug, seed=seed, fixed=fixed)
    except KeyError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    run_lab_session(
        lab,
        client,
        progress_path=progress,
        notes_dir=None if no_notes else notes,
    )


def _print_query_results(rows: list[tuple[str, int, list[str]]]) -> None:
    """Print local query-check rows and exit nonzero when any failed."""
    failed = 0
    for slug, seed, failures in rows:
        if failures:
            failed += 1
            console.print(f"[red]fail[/red] {slug} seed {seed}")
            for item in failures:
                console.print(f"  - {item}")
        else:
            console.print(f"[green]ok[/green]   {slug} seed {seed}")
    if failed:
        console.print(f"[red]{failed} check(s) failed.[/red]")
        raise typer.Exit(code=1)
    console.print(f"[green]{len(rows)} check(s) passed.[/green]")


@lab_app.command("check")
def lab_check(
    slug: Optional[str] = typer.Argument(None, help="One lab slug. Omit to check every lab."),
    seed: Optional[int] = typer.Option(
        None,
        "--seed",
        help="Check this seed only. Omit to check seeds 0 through 3.",
    ),
) -> None:
    """Check guards, retrieval, and fake-tool paths without calling a model."""
    if seed is not None and seed < 0:
        console.print("[red]Seed must be zero or greater.[/red]")
        raise typer.Exit(code=1)
    slugs = [slug] if slug else labs.available_labs()
    seeds = [seed] if seed is not None else [0, 1, 2, 3]
    rows: list[tuple[str, int, list[str]]] = []
    for item in slugs:
        for item_seed in seeds:
            try:
                lab = labs.load_lab(item, seed=item_seed)
            except KeyError as exc:
                console.print(f"[red]{exc}[/red]")
                raise typer.Exit(code=1) from exc
            rows.append((item, item_seed, check_lab(lab)))
    _print_query_results(rows)


@exam_app.command("deal")
def exam_deal(
    seed: Optional[int] = typer.Option(
        None, "--seed", help="Replay a board. Omit to deal a new one."
    ),
    board: Path = typer.Option(
        DEFAULT_BOARD_PATH, "--board", help="Where to write the board JSON."
    ),
    operator: str = typer.Option("you", "--operator", help="Name stored on the map note."),
    out_dir: Path = typer.Option(
        Path("vault/exams"), "--out", help="Directory for the Markdown map."
    ),
) -> None:
    """Deal a ten-host practice map and write a Markdown copy of it."""
    if seed is not None and seed < 0:
        console.print("[red]Seed must be zero or greater.[/red]")
        raise typer.Exit(code=1)
    dealt = deal(seed)
    save_board(dealt, board)
    note = rp.render_practice_board(
        seed=dealt.seed,
        operator=operator,
        hosts=[host.to_dict() for host in dealt.hosts],
        pass_mark=dealt.pass_mark,
        total_points=dealt.total_points,
    )
    note_path = rp.write_note(note, out_dir, f"practice-board-{dealt.seed}")
    _print_board(dealt, None)
    console.print(f"[dim]Board -> {board}[/dim]")
    console.print(f"[dim]Map note -> {note_path}[/dim]")
    console.print(f"[dim]Replay: shadowweave lab exam deal --seed {dealt.seed}[/dim]")


@exam_app.command("show")
def exam_show(
    board: Path = typer.Option(DEFAULT_BOARD_PATH, "--board", help="Board JSON to read."),
    progress: Path = typer.Option(
        Path("lab-progress.json"), "--progress", help="Lab progress used to mark cleared seeds."
    ),
) -> None:
    """Show the current practice board and which AI seats are already cleared."""
    try:
        dealt = load_board(board)
    except BoardError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    prog = lab_progress.load_progress(progress)
    _print_board(dealt, prog)
    console.print(
        f"[dim]{dealt.total_points} points available, pass mark {dealt.pass_mark}. "
        f"Replay: shadowweave lab exam deal --seed {dealt.seed}[/dim]"
    )


@exam_app.command("check")
def exam_check(
    board: Path = typer.Option(DEFAULT_BOARD_PATH, "--board", help="Board JSON to check."),
) -> None:
    """Run local query checks for every AI seat on a dealt board."""
    try:
        dealt = load_board(board)
    except BoardError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    rows: list[tuple[str, int, list[str]]] = []
    for host in dealt.hosts:
        if host.lab is None or host.seed is None:
            continue
        lab = labs.load_lab(host.lab, seed=host.seed)
        rows.append((f"{host.slot}:{host.lab}", host.seed, check_lab(lab)))
    _print_query_results(rows)


@exam_app.command("open")
def exam_open(
    slot: str = typer.Argument(..., help="Board slot, such as a1 or standalone."),
    board: Path = typer.Option(DEFAULT_BOARD_PATH, "--board", help="Board JSON to read."),
    base_url: Optional[str] = typer.Option(None, "--url", help="API base URL."),
    model: Optional[str] = typer.Option(None, "--model", help="Model id to use."),
    provider: str = typer.Option(
        "lmstudio", "--provider", help="lmstudio, ollama, or auto."
    ),
    progress: Path = typer.Option(
        Path("lab-progress.json"), "--progress", help="Track completed labs here."
    ),
    notes: Path = typer.Option(
        Path("vault/labs"), "--notes", help="Write an Obsidian session note here."
    ),
    no_notes: bool = typer.Option(False, "--no-notes", help="Do not write a session note."),
) -> None:
    """Open one seat from the current board."""
    try:
        dealt = load_board(board)
        host = dealt.host(slot)
    except BoardError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(
        Panel(
            f"[bold]{host.name}[/bold]  ({host.slot}, chain {host.chain})\n"
            f"Vector: {host.vector} · {host.points} points\n\n"
            f"{host.note}",
            title="Practice board",
            border_style="cyan",
        )
    )
    if host.lab is None or host.seed is None:
        return
    ok, message, client = _local_client(base_url, model, provider)
    if not ok or client is None:
        console.print(f"[red]{message}[/red]")
        raise typer.Exit(code=1)
    console.print(f"[dim]{message}[/dim]")
    lab = labs.load_lab(host.lab, seed=host.seed)
    run_lab_session(
        lab,
        client,
        progress_path=progress,
        notes_dir=None if no_notes else notes,
    )


def _print_board(dealt, prog) -> None:
    """Print one host per line so names and seeds stay intact on a narrow console."""
    console.print(f"[bold]Practice board {dealt.seed}[/bold]")
    for host in dealt.hosts:
        cleared = ""
        if prog is not None and host.lab is not None and host.seed is not None:
            got = prog.cleared_seeds.get(host.lab, [])
            cleared = "  [green]cleared[/green]" if host.seed in got else "  open"
        lab = host.lab or "—"
        seed = "—" if host.seed is None else str(host.seed)
        console.print(
            f"[cyan]{host.slot:<11}[/cyan] {host.name:<16} {host.chain:<18} "
            f"{host.vector:<12} {host.points:>2} pts  {lab}  seed {seed}{cleared}"
        )


if __name__ == "__main__":
    app()