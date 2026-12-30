"""Interactive REPL for practice environments."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from shadowweave.env.base import EnvContext, PracticeEnv
from shadowweave.env.modes import get_mode, set_mode
from shadowweave.env.sandbox import env_dir
from shadowweave.env.tokens import get_token
from shadowweave.llm.client import LocalLLMClient

console = Console()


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
    except Exception as exc:
        console.print(f"[red]Failed to start {slug}:[/red] {exc}")
        env.shutdown()
        raise

    commands = " /".join(["quit", "help", "mode", *env.extra_commands().keys()])
    console.print(
        Panel(
            f"[bold]{env.definition.name}[/bold] ({env.definition.topic})\n"
            f"Mode: {ctx.mode}    Role: {ctx.role}\n\n"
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
                if not _handle_slash(env, ctx, raw):
                    break
                continue
            try:
                reply = env.handle_line(raw, ctx)
            except Exception as exc:
                console.print(f"[red]Error:[/red] {exc}")
                continue
            console.print(Panel(str(reply), title="Env", border_style="green"))
    finally:
        env.shutdown()


def _handle_slash(env: PracticeEnv, ctx: EnvContext, raw: str) -> bool:
    cmd, _, arg = raw.partition(" ")
    name = cmd.lstrip("/").lower().strip()
    arg = arg.strip()
    if name == "quit":
        return False
    if name == "help":
        lines = ["/quit  End the session", "/help  Show this help", "/mode  Show current mode"]
        for key, blurb in env.extra_commands().items():
            lines.append(f"/{key}  {blurb}")
        if env.definition.defenses:
            lines.append("Hardened defenses:")
            lines.extend(f"  - {d}" for d in env.definition.defenses)
        console.print(Panel("\n".join(lines), title="Help", border_style="blue"))
        return True
    if name == "mode":
        console.print(f"Current mode: {ctx.mode}")
        return True
    if name in env.extra_commands() or name == "role":
        try:
            result = env.handle_command(name, arg, ctx)
        except Exception as exc:
            console.print(f"[red]Error:[/red] {exc}")
            return True
        if result:
            console.print(Panel(str(result), title=f"/{name}", border_style="magenta"))
        return True
    console.print("[dim]Unknown command. Try /help[/dim]")
    return True
