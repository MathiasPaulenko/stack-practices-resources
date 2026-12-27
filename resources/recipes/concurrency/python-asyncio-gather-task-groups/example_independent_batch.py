"""Independent batch: every input deserves its own verdict."""

import asyncio

from fanout import Err, Ok, run_independent_batch


async def lookup_order(order_id: int) -> dict:
    await asyncio.sleep(0.02)
    if order_id == 2:
        raise KeyError(f"order {order_id} not found")
    return {"order": order_id, "total": order_id * 10}


async def main() -> None:
    outcomes = await run_independent_batch(
        [lookup_order(order_id) for order_id in (1, 2, 3)]
    )
    for outcome in outcomes:
        match outcome:
            case Ok(value):
                print(f"ok: {value}")
            case Err(error):
                print(f"skipped: {error!r}")


if __name__ == "__main__":
    asyncio.run(main())
