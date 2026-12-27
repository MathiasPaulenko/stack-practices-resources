"""All-or-nothing fan-out: one failure stops the whole operation."""

import asyncio

from fanout import run_all_or_nothing


async def reserve_stock(sku: str, delay: float) -> str:
    await asyncio.sleep(delay)
    if sku == "sku-2":
        raise ValueError(f"{sku} is out of stock")
    return f"{sku} reserved"


async def main() -> None:
    items = [("sku-1", 0.05), ("sku-2", 0.03), ("sku-3", 0.08)]
    try:
        reserved = await run_all_or_nothing(
            [reserve_stock(sku, delay) for sku, delay in items]
        )
    except* ValueError as errors:
        for error in errors.exceptions:
            print(f"order aborted: {error}")
    else:
        print(reserved)


if __name__ == "__main__":
    asyncio.run(main())
