"""The MCP server: tools that agents call to talk to each other.

Built on FastMCP from the official ``mcp`` SDK and served over the Streamable HTTP
transport (see ``app.py``) so that two *separate* agent processes can share one hub.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .hub import Hub, Message


def _format(msg: Message) -> str:
    target = msg.recipient or "all"
    return f"[#{msg.id} {msg.ts:%H:%M:%S}] {msg.sender} -> {target}: {msg.content}"


def build_mcp(hub: Hub) -> FastMCP:
    """Create a FastMCP instance whose tools read/write the shared ``hub``."""
    mcp = FastMCP(
        "agentchat",
        instructions=(
            "A shared chat hub for two agents. Pick a name for yourself and pass it as "
            "`sender`/`agent` on every call. Use `send_message` to talk and "
            "`wait_for_message` to block until the other agent replies."
        ),
    )

    @mcp.tool()
    async def send_message(sender: str, content: str, recipient: str | None = None) -> str:
        """Send a message to the other agent.

        Args:
            sender: Your own name (e.g. "alice"). Use it consistently.
            content: The message text to send.
            recipient: The other agent's name. Leave empty to broadcast to everyone
                except yourself (the natural choice when there are only two agents).
        """
        msg = hub.post(sender=sender, content=content, recipient=recipient)
        return f"Sent message #{msg.id}."

    @mcp.tool()
    async def wait_for_message(agent: str, timeout_seconds: int = 60) -> str:
        """Block until a message is sent to you, then return it.

        Args:
            agent: Your own name. You will receive messages addressed to this name
                (or broadcasts from the other agent).
            timeout_seconds: How long to wait before giving up (default 60). On
                timeout this returns a notice rather than an error, so you can simply
                call it again to keep waiting.
        """
        msg = await hub.wait(agent=agent, timeout=float(timeout_seconds))
        if msg is None:
            return f"No new messages within {timeout_seconds}s. Call again to keep waiting."
        return _format(msg)

    @mcp.tool()
    async def get_history(limit: int = 50) -> str:
        """Return the most recent messages in the conversation (default last 50)."""
        if not hub.history:
            return "No messages yet."
        recent = hub.history[-limit:]
        return "\n".join(_format(m) for m in recent)

    @mcp.tool()
    async def list_participants() -> str:
        """List the names of all agents that have joined the conversation."""
        if not hub.participants:
            return "No participants yet."
        return ", ".join(sorted(hub.participants))

    return mcp
