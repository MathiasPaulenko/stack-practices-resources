"""Progressive results: handle each completion as soon as it lands."""

import asyncio
from contextlib import aclosing

from fanout import Err, Ok, run_progressive


async def check_mirror(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    if name == "mirror-eu":
        raise ConnectionError(f"{name} refused the connection")
    return f"{name} is healthy"


async def main() -> None:
    jobs = {
        "mirror-us": check_mirror("mirror-us", 0.08),
        "mirror-eu": check_mirror("mirror-eu", 0.02),
        "mirror-asia": check_mirror("mirror-asia", 0.05),
    }
    async with aclosing(run_progressive(jobs)) as stream:
        async for name, outcome in stream:
            match outcome:
                case Ok(value):
                    print(f"{name}: {value}")
                case Err(error):
                    print(f"{name}: failed with {type(error).__name__}")


if __name__ == "__main__":
    asyncio.run(main())
