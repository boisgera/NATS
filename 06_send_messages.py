# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
#     "typer>=0.20.0",
# ]
# ///

# Send messages: a Messages class whose send method publishes on "mines-chat",
# with your name in the reply field.
# Usage: uv run 06_send_messages.py NAME (ctrl+d to quit)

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

    async def send(self, message):
        await self.nc.publish(CHAT_CHANNEL, message.encode("utf-8"), reply=self.name)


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
    finally:
        await nc.flush()
        await nc.close()


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
