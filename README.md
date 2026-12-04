# NATS

The "Neural Autonomic Transport System", a cross-platform messaging technology.

[![NATS logo](images/nats-horizontal-color.png)](https://nats.io/)


## Prerequisites

Learn the basics of Python async:

- [ ] [asyncio IDS tutorial][github-asyncio]

For further information, refer to the [asyncio documentation][asyncio].

[github-asyncio]: https://github.com/boisgera/asyncio
[asyncio]: https://docs.python.org/3/library/asyncio.html

## Getting Started

- [ ] Have a look at [NATS : Connective Technology for Adaptive Edge & Distributed Systems](https://nats.io/),

- [ ] Install the [official NATS Python client and tools](https://github.com/nats-io/nats.py),

- [ ] Test the NATS client with `01_hello_world.py` (use the NATS demo server),

Optional:

- [ ] Install and start a NATS server locally,

- [ ] Adapt hello world to test your local NATS server.

## Primitives

Learn the basics of the [NATS Python client API](https://nats-io.github.io/nats.py/modules.html):

- [ ] `connect`

- [ ] `subscribe`

- [ ] `publish`

- [ ] `Subscription` and `Subscription.next_msg`,

- [ ] `Message`, `Message.data` and `Message.reply`.

## Practice

From now on, we will use the demo server of NATS.

 - [ ] **Identity.** Select an name to identify yourself (e.g. `boisgera` for myself; don't use spaces in it!).

 - [ ] **Heartbeat.** Send every second a message with subject `"❤️"` 
      and with data your (utf-8 encoded) name.

 - [ ] **Annie are you ok?** Create a `Heartbeat` class that publish your own  
   heartbeat and continuously collects all heartbeats in the background and 
   store the latest date of each heartbeat in a dictionary, with the user 
   named used as a key. 

 - [ ] **Command-line.** 
   Familiarize yourself with the [typer] and [textual] libraries.

 - [ ] **Contacts**. Make a `Contacts` app that 
   takes your name as an argument, continuously publishes your heartbeat and displays a list, refreshed every second, of all the people that published a heartbeat since you have started the app. 
   Sort this list alphabetically and display in front
   of each name a ❤️ for the persons with a recent heartbeat and 🩶 for
   the other.

 - [ ] **Send messages.** Make a `Messages` class with a `send` method who
   publishes each message you give (with the appropriate `reply` field)
   on the "mines-chat" channel.

 - [ ] **Receive messages.** Have `Messages` create a task in the background to 
   collect all messages publishes in the "mines-chat" channel to a `messages` 
   field.

 - [ ] **Listeners.** Add a `notify` method to `Messages` that takes an asyncio 
   Queue and sends it any new message that it receives from "mines-chat" asap.

 - [ ] **Conversation.** Make a `Conversation` app that combines a `RichLog`
   to display the messages and an `Input` to send messages to provide a 
   CLI interface to the `Messages`.

 - [ ] **Chat.** Combine `Contacts` and `Conversation` into a single app.

 - [ ] **Hello AI!**. Install a [ollama] server on your computer and 
   install/test a small model such as `ministral-3:3b` with
   `ollama run ministral-3:3b`.

 - [ ] **OpenAI API**. Use the `openai` async API in a small Python program
   to have a (memoryless) chat with your model.

 - [ ] **AI.** Add an optional value to the CLI named `--bot` to provide the
   name of a bot. If it's provided, publish a heartbeat for it, then every
   time that a message mentions (with "@" then the name of the bot) the bot
   on a message, have the bot quickly acknowledge the question, then work
   on the answer and publishes it as soon as it's available.

[typer]: https://typer.tiangolo.com/ 
[textual]: https://textual.textualize.io/
[ollama]: https://ollama.com/