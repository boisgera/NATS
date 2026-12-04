# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "rich>=14.2.0",
#     "textual>=8.2.8",
#     "typer>=0.20.0",
# ]
# ///

# Conversation: a RichLog to display the messages and an Input to send them.
# Usage: uv run 09_conversation.py NAME

import asyncio
import sys

import nats
from rich.text import Text
from textual.app import App
from textual.containers import Vertical
from textual.widgets import Input, RichLog
import typer

NATS_SERVER = "demo.nats.io"
CHAT_CHANNEL = "mines-chat"


class Messages:
    def __init__(self, nc, name):
        self.nc = nc
        self.name = name
        self.messages = []
        self.listeners = []
        self.tasks = [asyncio.create_task(self.listen())]

    async def send(self, message):
        await self.nc.publish(CHAT_CHANNEL, message.encode("utf-8"), reply=self.name)

    async def listen(self):
        sub = await self.nc.subscribe(CHAT_CHANNEL)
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


class ConversationApp(App):
    def __init__(self, messages):
        super().__init__()
        self.messages = messages

    def compose(self):
        yield Conversation(self.messages)


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user):
    check_name(user, "'user'")

    nc = await nats.connect(NATS_SERVER)
    messages = Messages(nc, user)
    app = ConversationApp(messages)
    try:
        await app.run_async()
    finally:
        # Stop the tasks before closing the connection.
        for task in messages.tasks:
            task.cancel()
        await asyncio.gather(*messages.tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()
    sys.exit(app.return_code)


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
