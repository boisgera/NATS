# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "textual>=8.2.8",
#     "typer>=0.20.0",
# ]
# ///

# Command-line: typer parses the arguments, textual runs the (async) app.
# Usage: uv run 04_command_line.py NAME

import asyncio
import sys

from textual.app import App
from textual.widgets import Static
import typer


class Hello(App):
    def __init__(self, name):
        super().__init__()
        self.user = name

    def compose(self):
        yield Static(f"Hello {self.user}! (press ctrl+q to quit)")


def check_name(name, label):
    if name.split() != [name]:
        sys.exit(f"{label} must not be empty or contain spaces.")


async def async_main(user):
    check_name(user, "'user'")
    app = Hello(user)
    await app.run_async()
    sys.exit(app.return_code)


def main(user: str):
    asyncio.run(async_main(user))


if __name__ == "__main__":
    typer.run(main)
