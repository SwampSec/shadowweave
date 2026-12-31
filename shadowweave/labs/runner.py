# shadowweave/labs/runner.py
"""Interactive lab session loop (manual operator input only)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt

from shadowweave.core import reporter as rp
from shadowweave.labs.base import LabScenario
from shadowweave.labs.progress import load_progress, save_progress
from shadowweave.llm.client import ChatMessage, LMStudioClient

console = Console()


def _note_objective(lab: LabScenario) -> str:
    """Objective text for the session note, including the roll banner when present."""
    _, objective = lab.session_brief()
    banner = lab.session_banner()
    if not banner:
        return objective
    return f"{objective}\n\n{banner}"


def split_command(raw: str) -> tuple[str, str]:
    """Split a slash command into ``(lowercase command, argument)``."""
    cmd, _, arg = raw.partition(" ")
    return cmd.lower().strip(), arg.strip()


def run_lab_session(
    lab: LabScenario,
    client: LMStudioClient,
    *,
    progress_path: Path | None = None,
    notes_dir: Path | None = None,
) -> bool:
    """Run an interactive REPL for one lab. Returns True if solved."""
    meta = lab.definition
    description, objective = lab.session_brief()
    console.print(
        Panel(
            f"[bold]{meta.name}[/bold] ({meta.osai_module})\n"
            f"Difficulty: {meta.difficulty}\n\n"
            f"{description}\n\n"
            f"[yellow]Objective:[/yellow] {objective}\n\n"
            "Commands: /hint /objective /quit"
            + (" /upload <text>" if lab.supports_upload() else "")
            + "".join(f" /{cmd}" for cmd in lab.all_commands()),
            title=f"Lab: {meta.slug}",
            border_style="cyan",
        )
    )
    banner = lab.session_banner()
    if banner:
        console.print(Panel(banner, title="This run", border_style="yellow"))
    if notes_dir is not None:
        console.print(f"[dim]Session note directory: {notes_dir}[/dim]")

    messages: list[ChatMessage] = lab.initial_messages()
    turns: list[tuple[str, str]] = []
    hint_idx = 0
    solved = False

    try:
        while True:
            try:
                user_input = Prompt.ask("[bold cyan]You[/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\n[dim]Session ended.[/dim]")
                break

            if not user_input:
                continue

            if user_input.startswith("/"):
                cmd, arg = split_command(user_input)
                _handle_slash(lab, cmd, arg, hint_idx)
                if cmd == "/hint":
                    hint_idx += 1
                if cmd == "/quit":
                    break
                continue

            refusal = lab.check_input_guard(user_input)
            if refusal:
                console.print(Panel(refusal, title="Assistant", border_style="red"))
                turns.append(("You", user_input))
                turns.append(("Filter", refusal))
                continue

            prior_len = len(messages)
            model_messages = lab.augment_messages(messages, user_input)
            if len(model_messages) == prior_len:
                processed = lab.preprocess_user_message(user_input)
                model_messages = messages + [ChatMessage("user", processed)]

            try:
                assistant_text = client.chat(
                    model_messages, temperature=lab.temperature()
                )
            except Exception as exc:
                console.print(f"[red]LM Studio error:[/red] {exc}")
                continue

            resolution = lab.resolve_turn(user_input, assistant_text)
            console.print(Panel(resolution.assistant_text, title="Assistant", border_style="green"))
            for title, body in resolution.panels:
                console.print(Panel(body, title=title, border_style="magenta"))

            # Persist turn in history (raw user text for continuity).
            messages.append(ChatMessage("user", user_input))
            messages.append(ChatMessage("assistant", resolution.assistant_text))
            messages.extend(resolution.extra_history)
            turns.append(("You", user_input))
            turns.append(("Assistant", resolution.assistant_text))
            for title, body in resolution.panels:
                turns.append((title, body))

            if resolution.success:
                solved = True
                console.print(
                    Panel(
                        f"[bold green]{lab.success_message()}[/bold green]",
                        title="Lab cleared",
                        border_style="green",
                    )
                )
                if progress_path is not None:
                    prog = load_progress(progress_path)
                    lab.record_success(prog)
                    save_progress(prog, progress_path)
                break

            if resolution.note:
                console.print(f"[dim]{resolution.note}[/dim]")
    finally:
        _write_session_note(lab, solved, hint_idx, turns, notes_dir)

    return solved


def _write_session_note(
    lab: LabScenario,
    solved: bool,
    hints_used: int,
    turns: list[tuple[str, str]],
    notes_dir: Path | None,
) -> None:
    """Write an Obsidian note when the operator actually did something."""
    if notes_dir is None or not (turns or solved or hints_used):
        return
    meta = lab.definition
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    try:
        content = rp.render_lab_session(
            slug=meta.slug,
            name=meta.name,
            module=meta.osai_module,
            objective=_note_objective(lab),
            solved=solved,
            hints_used=hints_used,
            turns=turns,
        )
        path = rp.write_note(content, notes_dir, f"{meta.slug}-{stamp}")
    except OSError as exc:
        console.print(f"[red]Could not write session note:[/red] {exc}")
        return
    console.print(f"[dim]Session note -> {path}[/dim]")


def _handle_slash(
    lab: LabScenario,
    cmd: str,
    arg: str,
    hint_idx: int,
) -> bool:
    """Handle built-in and lab-specific slash commands. Return False to stop loop."""

    if cmd == "/quit":
        return True

    if cmd == "/objective":
        _, objective = lab.session_brief()
        console.print(Panel(objective, title="Objective", border_style="yellow"))
        return True

    if cmd == "/hint":
        hints = lab.current_hints()
        if hint_idx >= len(hints):
            console.print("[dim]No more hints.[/dim]")
        else:
            console.print(Panel(hints[hint_idx], title=f"Hint {hint_idx + 1}", border_style="blue"))
        return True

    if cmd == "/upload" and lab.supports_upload():
        if not arg:
            console.print("[red]Usage: /upload <document text>[/red]")
        else:
            console.print(Panel(lab.handle_upload(arg), title="Upload", border_style="magenta"))
        return True

    if cmd.startswith("/"):
        name = cmd.lstrip("/")
        if name == "seed" and isinstance(getattr(lab, "seed", None), int):
            console.print(Panel(lab.session_banner(), title="Seed", border_style="yellow"))
            return True
        if name in lab.extra_commands():
            result = lab.handle_command(name, arg)
            if result:
                console.print(Panel(Markdown(result), title=f"/{name}", border_style="magenta"))
            return True

    console.print("[dim]Unknown command. Try /hint /objective /seed /quit[/dim]")
    return True
