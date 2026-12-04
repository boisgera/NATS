# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "typer>=0.20.0",
# ]
# ///

# Receive messages: Messages also collects in the background every message
# published on "mines-chat" into its messages field.
# Usage: uv run 07_receive_messages.py NAME
# Type a message to send it, an empty line to display all the messages
# received so far, ctrl+d to quit.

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
        self.tasks = [asyncio.create_task(self.listen())]

    async def send(self, message):
        await self.nc.publish(CHAT_CHANNEL, message.encode("utf-8"), reply=self.name)

    async def listen(self):
        sub = await self.nc.subscribe(CHAT_CHANNEL)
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


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user):
    check_name(user, "'user'")

    nc = await nats.connect(NATS_SERVER)
    messages = Messages(nc, user)
    try:
        while True:
            try:
                message = await asyncio.to_thread(input, "> ")
            except EOFError:
                break
            message = message.strip()
            if message:
                await messages.send(message)
            else:
                print(messages, end="")
    finally:
        # Stop the tasks before closing the connection.
        for task in messages.tasks:
            task.cancel()
        await asyncio.gather(*messages.tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
