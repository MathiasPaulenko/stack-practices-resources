"""Deadlines: capture partial results out-of-band or lose them."""

import asyncio


async def scrape_source(name: str, delay: float, sink: dict) -> str:
    await asyncio.sleep(delay)
    sink[name] = f"data from {name}"
    return name


async def main() -> None:
    sink: dict[str, str] = {}
    try:
        async with asyncio.timeout(0.15):
            async with asyncio.TaskGroup() as group:
                group.create_task(scrape_source("fast", 0.05, sink))
                group.create_task(scrape_source("slow", 5.0, sink))
    except TimeoutError:
        pass
    print(f"deadline expired; partial results kept: {sorted(sink)}")


if __name__ == "__main__":
    asyncio.run(main())
