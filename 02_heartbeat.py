# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "nats-py>=2.11.0",
# ]
# ///

# Identity + Heartbeat: publish your name on the "❤️" subject every second.

import asyncio

import nats

NATS_SERVER = "demo.nats.io"
NAME = "boisgera"  # Your identity: no spaces!


async def main():
    nc = await nats.connect(NATS_SERVER)
    try:
        while True:
            await nc.publish("❤️", NAME.encode("utf-8"))
            print(f"❤️ {NAME}")
            await asyncio.sleep(1.0)
    finally:
        await nc.flush()
        await nc.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
