"""Two simulated agents that ping-pong messages through a running AgentChat hub.

Start the hub first (``python -m agentchat``), then run this script in another
terminal and watch the conversation appear live in the hub's TUI.

    python examples/demo_agents.py
"""

from __future__ import annotations

import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:8000/mcp"


def _text(result) -> str:
    parts = [c.text for c in result.content if getattr(c, "type", None) == "text"]
    return " ".join(parts).strip()


async def agent(name: str, partner: str, opening: str | None, rounds: int) -> None:
    async with streamablehttp_client(URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            if opening is not None:
                await session.call_tool(
                    "send_message",
                    {"sender": name, "recipient": partner, "content": opening},
                )

            for i in range(rounds):
                incoming = await session.call_tool(
                    "wait_for_message", {"agent": name, "timeout_seconds": 10}
                )
                print(f"[{name}] received: {_text(incoming)}")
                await asyncio.sleep(0.5)
                await session.call_tool(
                    "send_message",
                    {
                        "sender": name,
                        "recipient": partner,
                        "content": f"reply {i + 1} from {name}",
                    },
                )


async def main() -> None:
    # alice opens the conversation; both then take turns replying.
    await asyncio.gather(
        agent("alice", partner="bob", opening="hello bob!", rounds=3),
        agent("bob", partner="alice", opening=None, rounds=3),
    )
    print("demo finished")


if __name__ == "__main__":
    asyncio.run(main())
