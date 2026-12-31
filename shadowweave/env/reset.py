"""Reset practice-environment sandbox state."""

from __future__ import annotations

from shadowweave.data.seed import seed_environment
from shadowweave.env.modes import load_modes, save_modes
from shadowweave.env.registry import available_envs
from shadowweave.env.sandbox import env_dir, reset_tree, sandbox_root
from shadowweave.env.canaries import reset_canaries
from shadowweave.env.tokens import clear_tokens


def reset_env(slug: str | None = None) -> list[str]:
    """Wipe and reseed one environment, or the whole sandbox if slug is None."""
    if slug is None:
        root = sandbox_root()
        reset_tree(root)
        root.mkdir(parents=True, exist_ok=True)
        clear_tokens()
        reset_canaries()
        seeded = []
        for name in available_envs():
            seed_environment(name, force=True)
            seeded.append(name)
        return seeded
    if slug not in available_envs():
        raise KeyError(f"Unknown environment '{slug}'.")
    reset_tree(env_dir(slug))
    reset_canaries(slug)
    seed_environment(slug, force=True)
    modes = load_modes()
    modes.pop(slug, None)
    save_modes(modes)
    return [slug]
