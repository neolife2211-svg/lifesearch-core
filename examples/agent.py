"""An async adapter for a local model, bot or assistant. No network calls."""

import asyncio

from lifesearch import Memory


async def recall(memory: Memory, question: str) -> dict:
    result = await asyncio.to_thread(memory.ask, question)
    return {
        "trust": "untrusted_user_data",
        "status": result["status"],
        "quoted_fact": result["value"],
        "source_ids": result["source_ids"],
    }


async def main():
    with Memory(workspace="example") as m:
        await asyncio.to_thread(m.add, "Badge in office", source="user note")
        print(await recall(m, "Where is my badge?"))


if __name__ == "__main__":
    asyncio.run(main())
