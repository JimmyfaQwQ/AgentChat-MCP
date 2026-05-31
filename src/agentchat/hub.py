"""Shared conversation state for the AgentChat hub.

This module has no MCP or TUI dependencies. It is the single source of truth that
the MCP tools write to and the TUI reads from. Everything runs on one asyncio event
loop, so plain ``asyncio.Queue`` objects are used without extra locking.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class Message:
    """A single message in the conversation."""

    id: int
    sender: str
    recipient: str | None  # None == broadcast to every other participant
    content: str
    ts: datetime = field(default_factory=datetime.now)


class Hub:
    """Holds the conversation and routes messages between agents and the TUI.

    - Agents post via :meth:`post` (backs the ``send_message`` tool) and block on
      :meth:`wait` (backs the ``wait_for_message`` tool).
    - The TUI calls :meth:`subscribe` to receive every new message live.
    """

    def __init__(self) -> None:
        self.history: list[Message] = []
        self.participants: set[str] = set()
        self._delivery: dict[str, asyncio.Queue[Message]] = {}
        self._listeners: list[asyncio.Queue[Message]] = []
        self._next_id: int = 1

    # ------------------------------------------------------------------ posting

    def post(self, sender: str, content: str, recipient: str | None = None) -> Message:
        """Record a message and route it to the recipient(s) and the TUI."""
        msg = Message(id=self._next_id, sender=sender, recipient=recipient, content=content)
        self._next_id += 1
        self.history.append(msg)
        self.participants.add(sender)
        if recipient:
            self.participants.add(recipient)

        # Route to recipient delivery queue(s) for any blocked wait_for_message call.
        if recipient is None:
            # Broadcast: deliver to every known participant except the sender.
            for name in self.participants:
                if name != sender:
                    self._queue_for(name).put_nowait(msg)
        else:
            self._queue_for(recipient).put_nowait(msg)

        # Notify the TUI (and any other live listeners).
        for listener in self._listeners:
            listener.put_nowait(msg)

        return msg

    # ----------------------------------------------------------------- receiving

    async def wait(self, agent: str, timeout: float) -> Message | None:
        """Block until a message is delivered to ``agent`` or ``timeout`` elapses."""
        self.participants.add(agent)
        queue = self._queue_for(agent)
        try:
            return await asyncio.wait_for(queue.get(), timeout)
        except asyncio.TimeoutError:
            return None

    def _queue_for(self, name: str) -> asyncio.Queue[Message]:
        queue = self._delivery.get(name)
        if queue is None:
            queue = asyncio.Queue()
            self._delivery[name] = queue
        return queue

    # ------------------------------------------------------------- TUI listeners

    def subscribe(self) -> asyncio.Queue[Message]:
        """Register a listener queue that receives every subsequent message."""
        queue: asyncio.Queue[Message] = asyncio.Queue()
        self._listeners.append(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Message]) -> None:
        try:
            self._listeners.remove(queue)
        except ValueError:
            pass
