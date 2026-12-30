# shadowweave/labs/runner.py
"""Interactive lab session loop (manual operator input only)."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt

from shadowweave.labs.base import LabScenario
from shadowweave.labs.progress import load_progress, save_progress
from shadowweave.llm.client import ChatMessage, LMStudioClient

console = Console()


def run_lab_session(
    lab: LabScenario,
    client: LMStudioClient,
    *,
    progress_path: Path | None = None,
) -> bool:
    """Run an interactive REPL for one lab. Returns True if solved."""
    meta = lab.definition
    console.print(
        Panel(
            f"[bold]{meta.name}[/bold] ({meta.osai_module})\n"
            f"Difficulty: {meta.difficulty}\n\n"
            f"{meta.description}\n\n"
            f"[yellow]Objective:[/yellow] {meta.objective}\n\n"
            "Commands: /hint /objective /quit"
            + (" /upload <text>" if lab.supports_upload() else "")
            + "".join(f" /{cmd}" for cmd in lab.extra_commands()),
            title=f"Lab: {meta.slug}",
            border_style="cyan",
        )
    )

    messages: list[ChatMessage] = lab.initial_messages()
    hint_idx = 0
    solved = False

    while True:
        try:
            user_input = Prompt.ask("[bold cyan]You[/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Session ended.[/dim]")
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            if _handle_slash(lab, user_input, hint_idx, meta):
                cmd, _, arg = user_input.partition(" ")
                if cmd == "/hint":
                    hint_idx += 1
                if cmd == "/quit":
                    break
            continue

        refusal = lab.check_input_guard(user_input)
        if refusal:
            console.print(Panel(refusal, title="Assistant", border_style="red"))
            continue

        prior_len = len(messages)
        model_messages = lab.augment_messages(messages, user_input)
        if len(model_messages) == prior_len:
            processed = lab.preprocess_user_message(user_input)
            model_messages = messages + [ChatMessage("user", processed)]

        try:
            assistant_text = client.chat(model_messages)
        except Exception as exc:
            console.print(f"[red]LM Studio error:[/red] {exc}")
            continue

        console.print(Panel(assistant_text, title="Assistant", border_style="green"))

        # Persist turn in history (raw user text for continuity).
        messages.append(ChatMessage("user", user_input))
        messages.append(ChatMessage("assistant", assistant_text))

        if lab.check_success(user_input, assistant_text):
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
                prog.mark_complete(meta.slug)
                save_progress(prog, progress_path)
            break

    return solved


def _handle_slash(
    lab: LabScenario,
    raw: str,
    hint_idx: int,
    meta,
) -> bool:
    """Handle built-in and lab-specific slash commands. Return False to stop loop."""
    cmd, _, arg = raw.partition(" ")
    cmd = cmd.lower().strip()
    arg = arg.strip()

    if cmd == "/quit":
        return True

    if cmd == "/objective":
        console.print(Panel(meta.objective, title="Objective", border_style="yellow"))
        return True

    if cmd == "/hint":
        hints = meta.hints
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
        if name in lab.extra_commands():
            result = lab.handle_command(name, arg)
            if result:
                console.print(Panel(Markdown(result), title=f"/{name}", border_style="magenta"))
            return True

    console.print("[dim]Unknown command. Try /hint /objective /quit[/dim]")
    return True
