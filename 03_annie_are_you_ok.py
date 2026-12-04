# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
# ]
# ///

# Annie are you ok? A Heartbeat class that publishes your heartbeat and
# collects everybody's latest heartbeat in the background.

import asyncio
from datetime import datetime

import nats

NATS_SERVER = "demo.nats.io"
NAME = "boisgera"  # Your identity: no spaces!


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


async def main():
    nc = await nats.connect(NATS_SERVER)
    heartbeat = Heartbeat(nc, NAME)
    try:
        while True:
            await asyncio.sleep(1.0)
            print("---")
            for name, seen in sorted(heartbeat):
                print(f"{name}: {seen:%H:%M:%S}")
    finally:
        # Stop the tasks before closing the connection.
        for task in heartbeat.tasks:
            task.cancel()
        await asyncio.gather(*heartbeat.tasks, return_exceptions=True)
        await nc.flush()
        await nc.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
