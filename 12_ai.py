# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "openai>=3.63.0",
#     "rich>=14.2.0",
#     "textual>=8.2.8",
#     "typer>=0.20.0",
# ]
# ///

# AI: an optional --bot NAME runs a bot (with its own heartbeat) that answers
# every message mentioning @NAME, with a quick acknowledgement first.
# Usage: uv run 12_ai.py NAME [--bot BOT_NAME]

import asyncio
from datetime import datetime, timedelta
import sys

from openai import AsyncOpenAI
import nats
from rich.text import Text
from textual.app import App
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Input, RichLog, Static
import typer

NATS_SERVER = "demo.nats.io"
CHAT_CHANNEL = "mines-chat"
MODEL = "ministral-3:3b"
OLLAMA = "http://localhost:11434/v1"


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


class Bot:
    def __init__(self, nc, name):
        self.ai = AsyncOpenAI(base_url=OLLAMA, api_key="unused")
        self.name = name
        self.heartbeat = Heartbeat(nc, name)
        self.messages = Messages(nc, name)
        self.queue = asyncio.Queue()
        self.messages.notify(self.queue)
        self.tasks = [
            *self.heartbeat.tasks,
            *self.messages.tasks,
            asyncio.create_task(self.loop()),
        ]

    async def loop(self):
        while True:
            msg = await self.queue.get()
            sender = msg.reply
            text = msg.data.decode("utf-8", errors="replace")
            if f"@{self.name}" in text and sender != self.name:
                await self.messages.send(f"Hi {sender} 👋! Working on it...")
                try:
                    response = await self.ai.chat.completions.create(
                        model=MODEL,
                        messages=[{"role": "user", "content": text}],
                    )
                    answer = response.choices[0].message.content
                except Exception as error:
                    answer = f"(error: {error})"
                await self.messages.send(f"🤖 {answer}")


class Chat(App):
    def __init__(self, heartbeat, messages):
        super().__init__()
        self.heartbeat = heartbeat
        self.messages = messages

    def compose(self):
        with Horizontal():
            yield Contacts(self.heartbeat)
            yield Conversation(self.messages)


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user, bot):
    check_name(user, "'user'")
    if bot is not None:
        check_name(bot, "'bot'")
        if bot == user:
            sys.exit("'bot' must differ from 'user'.")

    nc = await nats.connect(NATS_SERVER)
    heartbeat = Heartbeat(nc, user)
    messages = Messages(nc, user)
    tasks = heartbeat.tasks + messages.tasks
    if bot is not None:
        tasks += Bot(nc, bot).tasks
    app = Chat(heartbeat, messages)
    try:
        await app.run_async()
    finally:
        # Stop the tasks before closing the connection.
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()
    sys.exit(app.return_code)


def main(user: str, bot: str | None = None):
    asyncio.run(async_main(user, bot))


if __name__ == "__main__":
    typer.run(main)
