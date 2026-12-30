"""Standalone MCP server entry point for Inspector, LM Studio, and stdio hosts.

Examples::

    python -m shadowweave.mcp.serve
    python -m shadowweave.mcp.serve --http --port 18765
"""

from __future__ import annotations

import argparse

from shadowweave.mcp.sdk_app import build_mcp_server, default_state_from_env

LOOPBACK = "127.0.0.1"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ShadowWeave lab MCP server")
    parser.add_argument(
        "--http",
        action="store_true",
        help="Serve Streamable HTTP on loopback instead of stdio.",
    )
    parser.add_argument("--port", type=int, default=18765, help="HTTP port (loopback only).")
    args = parser.parse_args(argv)

    state = default_state_from_env()
    if args.http:
        from shadowweave.mcp.server import McpServer

        server = McpServer(
            state.root,
            port=args.port,
            hardened=state.hardened,
            token=state.token,
            role=state.role,
        )
        server.start()
        try:
            threading_event_wait()
        finally:
            server.stop()
        return
    mcp = build_mcp_server(state)
    mcp.run()


def threading_event_wait() -> None:
    """Block the standalone HTTP process until interrupted."""
    import threading

    threading.Event().wait()


if __name__ == "__main__":
    main()
