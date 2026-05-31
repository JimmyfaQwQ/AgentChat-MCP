"""Textual TUI that renders the live agent conversation (view-only)."""

from __future__ import annotations

import asyncio

from rich.text import Text
from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, RichLog, Static

from .hub import Hub, Message

# A small palette; each sender is assigned a stable color by name hash.
_PALETTE = ["cyan", "magenta", "green", "yellow", "blue", "red", "bright_cyan", "bright_magenta"]


def _color_for(name: str) -> str:
    return _PALETTE[hash(name) % len(_PALETTE)]


class ChatTUI(App):
    """A read-only live feed of the conversation flowing through the hub."""

    CSS = """
    #status {
        height: 1;
        dock: bottom;
        padding: 0 1;
        background: $panel;
        color: $text-muted;
    }
    RichLog {
        padding: 0 1;
    }
    """

    BINDINGS = [("q", "quit", "Quit")]

    def __init__(self, hub: Hub, title: str = "AgentChat") -> None:
        super().__init__()
        self.hub = hub
        self.title = title
        self._queue: asyncio.Queue[Message] | None = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield RichLog(highlight=False, markup=False, wrap=True, id="log")
        yield Static(self._status_text(), id="status")
        yield Footer()

    def on_mount(self) -> None:
        log = self.query_one("#log", RichLog)
        # Render anything already in history (messages may predate the TUI).
        for msg in self.hub.history:
            log.write(self._render(msg))
        self._queue = self.hub.subscribe()
        self.run_worker(self._consume(), exclusive=False)

    async def _consume(self) -> None:
        assert self._queue is not None
        log = self.query_one("#log", RichLog)
        status = self.query_one("#status", Static)
        while True:
            msg = await self._queue.get()
            log.write(self._render(msg))
            status.update(self._status_text())

    def _render(self, msg: Message) -> Text:
        target = msg.recipient or "all"
        line = Text()
        line.append(f"{msg.ts:%H:%M:%S} ", style="dim")
        line.append(f"{msg.sender}", style=f"bold {_color_for(msg.sender)}")
        line.append(" → ", style="dim")
        line.append(f"{target}", style=_color_for(target))
        line.append(": ", style="dim")
        line.append(msg.content)
        return line

    def _status_text(self) -> str:
        participants = ", ".join(sorted(self.hub.participants)) or "(none yet)"
        return f"participants: {participants}   |   messages: {len(self.hub.history)}"

    def on_unmount(self) -> None:
        if self._queue is not None:
            self.hub.unsubscribe(self._queue)
