from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from aiohttp import web


@dataclass(slots=True)
class ControlledServer:
    latency_s: float
    reject_above: int | None = None
    in_flight: int = 0
    max_in_flight: int = 0
    total_requests: int = 0
    rejected_requests: int = 0
    runner: web.AppRunner | None = field(default=None, init=False)
    site: web.TCPSite | None = field(default=None, init=False)
    port: int = field(default=0, init=False)

    async def handle_work(self, request: web.Request) -> web.Response:
        self.total_requests += 1
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            if self.reject_above is not None and self.in_flight > self.reject_above:
                self.rejected_requests += 1
                return web.json_response({"result": "rejected"}, status=429)
            await asyncio.sleep(self.latency_s)
            return web.json_response({"result": "ok"})
        finally:
            self.in_flight -= 1

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/work", self.handle_work)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await self.site.start()
        server = self.site._server
        if server is None or not server.sockets:
            raise RuntimeError("controlled server did not bind a socket")
        self.port = int(server.sockets[0].getsockname()[1])

    async def close(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()
        self.runner = None
        self.site = None

    @property
    def url(self) -> str:
        if not self.port:
            raise RuntimeError("server is not running")
        return f"http://127.0.0.1:{self.port}/work"
