"""Run the FastAPI demo or export its OpenAPI schema.

Usage:
  python scripts/export_fastapi_openapi.py --output results/fastapi-openapi.json
  uvicorn python_fastapi:app --reload
"""

from scripts.export_fastapi_openapi import app

__all__ = ["app"]
