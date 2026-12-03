# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "rich>=14.2.0",
#     "textual>=8.2.8",
# ]
# ///

import asyncio
from datetime import datetime, timedelta
import sys

import nats
from rich.text import Text
from textual.app import App
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Input, RichLog, Static

NATS_SERVER = "demo.nats.io"


class Heartbeat:
    def __init__(self, nc, name):
        self.nc = nc
        self.name = name
        self.heartbeats = {}
        self.listen_task = asyncio.create_task(self.listen())
        self.publish_task = asyncio.create_task(self.publish())

    async def publish(self, period=0.5):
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


class Messages:
    NAME = "mines-chat"

    def __init__(self, nc, name):
        self.nc = nc
        self.name = name
        self.messages = []
        self.listeners = []
        self.listen_task = asyncio.create_task(self.listen())

    async def send(self, message):
        await self.nc.publish(Messages.NAME, message.encode("utf-8"), reply=self.name)

    async def listen(self):
        sub = await self.nc.subscribe(Messages.NAME)
        while True:
            msg = await sub.next_msg(timeout=None)
            for queue in self.listeners:
                await queue.put(msg)
            self.messages.append(msg)

    def __iter__(self):
        return iter(self.messages)
    
    def notify(self, queue):
        self.listeners.append(queue)

    def __str__(self):
        text = ""
        for msg in self:
            text += f"{msg.reply}: {msg.data.decode('utf-8')}\n"
        return text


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
            await asyncio.sleep(0.5)

    def update_list(self, delay):
        now = datetime.now().astimezone()
        lines = []
        for name, seen in sorted(self.heartbeat):
            alive = now - seen <= timedelta(seconds=delay)
            color = "red" if alive else "grey50"
            lines.append(Text.assemble(("♥", color), " ", name))
        self.query_one(Static).update(Text("\n").join(lines))


class Conversation(Vertical):
    DEFAULT_CSS = """
    Conversation RichLog {
        height: 1fr;
        border: round $primary;
        border-title-color: $text;
    }
    """

    def __init__(self, messages):
        super().__init__()
        self.messages = messages
        self.queue = asyncio.Queue()

    def compose(self):
        log = RichLog(wrap=True, min_width=0)
        log.border_title = "Chat"
        yield log
        yield Input(placeholder="Type a message…")

    def on_mount(self):
        # Start with the messages that arrived before the app was ready.
        for msg in self.messages:
            self.queue.put_nowait(msg)
        self.messages.notify(self.queue)
        self.sync_task = asyncio.create_task(self.sync())
        self.query_one(Input).focus()

    def on_unmount(self):
        self.sync_task.cancel()

    async def sync(self):
        log = self.query_one(RichLog)
        while True:
            msg = await self.queue.get()
            text = msg.data.decode("utf-8", errors="replace")
            log.write(Text.assemble((msg.reply or "?", "bold"), ": ", text))

    async def on_input_submitted(self, event):
        message = event.value.strip()
        if message:
            event.input.clear()
            await self.messages.send(message)


class Chat(App):
    def __init__(self, heartbeat, messages):
        super().__init__()
        self.heartbeat = heartbeat
        self.messages = messages

    def compose(self):
        with Horizontal():
            yield Contacts(self.heartbeat)
            yield Conversation(self.messages)


async def main():
    args = sys.argv[1:]
    if len(args) != 1:
        sys.exit("Usage: python app.py NAME")
    name = args[0]
    if name.split() != [name]:
        sys.exit("NAME must not be empty or contain spaces.")
    try:
        nc = await nats.connect(NATS_SERVER)
    except (OSError, asyncio.TimeoutError, nats.errors.Error) as error:
        sys.exit(f"Cannot connect to {NATS_SERVER}: {error!r}")
    heartbeat = Heartbeat(nc, name)
    messages = Messages(nc, name)
    app = Chat(heartbeat, messages)
    try:
        await app.run_async()
    finally:
        # Stop the tasks before closing the connection.
        tasks = [
            heartbeat.listen_task,
            heartbeat.publish_task,
            messages.listen_task,
        ]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await nc.close()
    sys.exit(app.return_code)


if __name__ == "__main__":
    asyncio.run(main())
