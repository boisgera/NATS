# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "typer>=0.20.0",
# ]
# ///

# Listeners: Messages.notify registers an asyncio queue that receives every
# new message as soon as it arrives.
# Usage: uv run 08_listeners.py NAME (ctrl+d to quit)

import asyncio
import sys

import nats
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


async def display(queue):
    while True:
        msg = await queue.get()
        text = msg.data.decode("utf-8", errors="replace")
        print(f"{msg.reply or '?'}: {text}")


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user):
    check_name(user, "'user'")

    nc = await nats.connect(NATS_SERVER)
    messages = Messages(nc, user)
    queue = asyncio.Queue()
    messages.notify(queue)
    tasks = messages.tasks + [asyncio.create_task(display(queue))]
    try:
        while True:
            try:
                message = await asyncio.to_thread(input)
            except EOFError:
                break
            message = message.strip()
            if message:
                await messages.send(message)
    finally:
        # Stop the tasks before closing the connection.
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
