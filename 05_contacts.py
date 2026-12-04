# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "rich>=14.2.0",
#     "textual>=8.2.8",
#     "typer>=0.20.0",
# ]
# ///

# Contacts: publish your heartbeat and display everybody who has published one,
# with a ❤️ for recent heartbeats and a 🩶 for the others.
# Usage: uv run 05_contacts.py NAME

import asyncio
from datetime import datetime, timedelta
import sys

import nats
from rich.text import Text
from textual.app import App
from textual.containers import VerticalScroll
from textual.widgets import Static
import typer

NATS_SERVER = "demo.nats.io"


class Heartbeat:
    def __init__(self, nc, name):
        self.nc = nc
        self.name = name
        self.heartbeats = {}
        self.tasks = [
            asyncio.create_task(self.listen()),
            asyncio.create_task(self.publish()),
        ]

    async def publish(self, period=1.0):
        while True:
            await self.nc.publish("❤️", self.name.encode("utf-8"))
            await asyncio.sleep(period)

    async def listen(self):
        sub = await self.nc.subscribe("❤️")
        while True:
            msg = await sub.next_msg(timeout=None)
            name = msg.data.decode("utf-8", errors="replace")
            self.heartbeats[name] = datetime.now().astimezone()

    def __iter__(self):
        return iter(self.heartbeats.items())


class Contacts(VerticalScroll):
    DEFAULT_CSS = """
    Contacts {
        width: 24;
        border: round $primary;
        border-title-color: $text;
    }
    """

    def __init__(self, heartbeat):
        super().__init__()
        self.border_title = "Contacts"
        self.heartbeat = heartbeat

    def compose(self):
        yield Static()

    def on_mount(self):
        self.sync_task = asyncio.create_task(self.sync())

    def on_unmount(self):
        self.sync_task.cancel()

    async def sync(self, delay=3.0):
        while True:
            self.update_list(delay)
            await asyncio.sleep(1.0)

    def update_list(self, delay):
        now = datetime.now().astimezone()
        lines = []
        for name, seen in sorted(self.heartbeat):
            alive = now - seen <= timedelta(seconds=delay)
            symbol = "❤️" if alive else "🩶"
            lines.append(Text.assemble(symbol, " ", name))
        self.query_one(Static).update(Text("\n").join(lines))


class ContactsApp(App):
    def __init__(self, heartbeat):
        super().__init__()
        self.heartbeat = heartbeat

    def compose(self):
        yield Contacts(self.heartbeat)


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user):
    check_name(user, "'user'")

    nc = await nats.connect(NATS_SERVER)
    heartbeat = Heartbeat(nc, user)
    app = ContactsApp(heartbeat)
    try:
        await app.run_async()
    finally:
        # Stop the tasks before closing the connection.
        for task in heartbeat.tasks:
            task.cancel()
        await asyncio.gather(*heartbeat.tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()
    sys.exit(app.return_code)


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
