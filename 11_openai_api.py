# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "openai>=3.63.0",
# ]
# ///

# OpenAI API: a memoryless chat with a local ollama model, through the
# async OpenAI client. Requires `ollama serve` and `ollama pull ministral-3:3b`.
# Usage: uv run 11_openai_api.py (ctrl+d to quit)

import asyncio

from openai import AsyncOpenAI

MODEL = "ministral-3:3b"
OLLAMA = "http://localhost:11434/v1"


async def main():
    ai = AsyncOpenAI(base_url=OLLAMA, api_key="unused")
    while True:
        try:
            text = await asyncio.to_thread(input, "> ")
        except EOFError:
            break
        text = text.strip()
        if not text:
            continue
        try:
            response = await ai.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": text}],
            )
            answer = response.choices[0].message.content
        except Exception as error:
            answer = f"(error: {error})"
        print(f"🤖 {answer}")


if __name__ == "__main__":
    asyncio.run(main())
