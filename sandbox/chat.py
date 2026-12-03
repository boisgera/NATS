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

    def alive(self, delay=3.0):
        now = datetime.now().astimezone()
        return sorted(
            name
            for name, seen in self.heartbeats.items()
            if now - seen <= timedelta(seconds=delay)
        )


class Chat:
    NAME = "mines-chat"

    def __init__(self, nc, name):
        self.nc = nc
        self.name = name
        self.messages = []
        self.listen_task = asyncio.create_task(self.listen())

    async def send(self, message):
        await self.nc.publish(Chat.NAME, message.encode("utf-8"), reply=self.name)

    async def listen(self):
        sub = await self.nc.subscribe(Chat.NAME)
        while True:
            msg = await sub.next_msg(timeout=None)
            self.messages.append(msg)

    def __iter__(self):
        return iter(self.messages)

    def __str__(self):
        text = ""
        for msg in self:
            text += f"{msg.reply}: {msg.data.decode('utf-8')}\n"
        return text


class ChatApp(App):
    CSS = """
    #people-column {
        width: 24;
        border: round $primary;
        border-title-color: $text;
    }
    #messages {
        height: 1fr;
        border: round $primary;
        border-title-color: $text;
    }
    """

    def __init__(self, username, server=NATS_SERVER):
        super().__init__()
        self.username = username
        self.server = server
        self.nc = None
        self.heartbeat = None
        self.chat = None
        self.shown = 0  # number of messages already displayed

    def compose(self):
        widgets = [
            Horizontal(
                people := VerticalScroll(
                    Static(id="people"),
                    id="people-column",
                ),
                Vertical(
                    messages := RichLog(id="messages", wrap=True, min_width=0),
                    Input(id="input", placeholder="Type a message…"),
                ),
            )
        ]
        people.border_title = "People"
        messages.border_title = "Chat"
        return widgets

    async def on_mount(self):
        try:
            self.nc = await nats.connect(self.server)
        except (OSError, asyncio.TimeoutError, nats.errors.Error) as error:
            self.exit(
                return_code=1,
                message=f"Cannot connect to {self.server}: {error!r}",
            )
            return
        self.heartbeat = Heartbeat(self.nc, self.username)
        self.chat = Chat(self.nc, self.username)
        self.set_interval(0.5, self.show_people)
        self.set_interval(0.1, self.show_messages)
        self.query_one("#input").focus()

    async def on_unmount(self):
        if self.nc is None:
            return
        # The tasks must be over before we close the connection.
        tasks = [
            self.heartbeat.listen_task,
            self.heartbeat.publish_task,
            self.chat.listen_task,
        ]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.nc.close()

    def show_people(self):
        alive = set(self.heartbeat.alive())
        lines = []
        for name in sorted(self.heartbeat.heartbeats):
            color = "red" if name in alive else "grey50"
            lines.append(Text.assemble(("♥", color), " ", name))
        self.query_one("#people", Static).update(Text("\n").join(lines))

    def show_messages(self):
        log = self.query_one("#messages", RichLog)
        for msg in self.chat.messages[self.shown :]:
            text = msg.data.decode("utf-8", errors="replace")
            log.write(Text.assemble((msg.reply or "?", "bold"), ": ", text))
            self.shown += 1

    async def on_input_submitted(self, event):
        message = event.value.strip()
        if message and self.chat is not None:
            event.input.clear()
            await self.chat.send(message)


def main():
    args = sys.argv[1:]
    if len(args) != 1:
        sys.exit("Usage: python app.py NAME")
    name = args[0]
    if name.split() != [name]:
        sys.exit("NAME must not be empty or contain spaces.")
    app = ChatApp(name)
    app.run()
    sys.exit(app.return_code)


if __name__ == "__main__":
    main()
