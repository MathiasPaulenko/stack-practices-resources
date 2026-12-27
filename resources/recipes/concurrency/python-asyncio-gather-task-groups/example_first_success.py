"""Race mirrors: keep the first good answer, cancel the rest."""

import asyncio

from fanout import race_first_success


async def fetch_mirror(name: str, delay: float, down: bool = False) -> str:
    await asyncio.sleep(delay)
    if down:
        raise ConnectionError(f"{name} is down")
    return f"payload from {name}"


async def main() -> None:
    result = await race_first_success(
        [
            fetch_mirror("mirror-eu", 0.01, down=True),
            fetch_mirror("mirror-us", 0.05),
            fetch_mirror("mirror-asia", 0.08),
        ]
    )
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
