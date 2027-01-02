"""Lab control: native relay behind Starlette's GZipMiddleware.

Many production FastAPI deployments enable gzip globally. This control measures
what that middleware does to an SSE stream in the installed Starlette version.
"""

from fastapi.middleware.gzip import GZipMiddleware

from server import app

app.add_middleware(GZipMiddleware, minimum_size=20)
