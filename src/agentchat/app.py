"""Entry point: co-run the MCP HTTP server and the Textual TUI on one event loop."""

from __future__ import annotations

import argparse
import asyncio
import logging

import uvicorn

from .hub import Hub
from .server import build_mcp
from .tui import ChatTUI


async def main(host: str = "127.0.0.1", port: int = 8000, title: str = "AgentChat") -> None:
    """Run the hub: serve MCP over Streamable HTTP and render the TUI concurrently."""
    hub = Hub()
    mcp = build_mcp(hub)

    # FastMCP's Streamable HTTP ASGI app (mounts the endpoint at /mcp and carries the
    # session-manager lifespan, which uvicorn runs for us).
    asgi_app = mcp.streamable_http_app()

    config = uvicorn.Config(
        asgi_app,
        host=host,
        port=port,
        # Keep stdout/stderr clean so logs don't corrupt the Textual display.
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)
    # Let Textual own terminal/signal handling; uvicorn's handlers would conflict.
    server.install_signal_handlers = lambda: None  # type: ignore[assignment]

    tui = ChatTUI(hub, title=title)

    server_task = asyncio.create_task(server.serve())
    try:
        await tui.run_async()
    finally:
        # When the TUI exits, shut the HTTP server down too.
        server.should_exit = True
        await server_task


def run_cli() -> None:
    """Console-script / ``python -m agentchat`` entry point."""
    parser = argparse.ArgumentParser(description="AgentChat MCP hub + live TUI")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default 8000)")
    parser.add_argument("--title", default="AgentChat", help="TUI title")
    args = parser.parse_args()

    # Silence noisy loggers that would otherwise paint over the TUI.
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("mcp").setLevel(logging.WARNING)

    try:
        asyncio.run(main(host=args.host, port=args.port, title=args.title))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run_cli()
