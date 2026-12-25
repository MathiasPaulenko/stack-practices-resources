"""Deliberately costly import used only by the collection-overhead experiment."""
from __future__ import annotations

import time

time.sleep(0.35)
HEAVY_IMPORT_READY = True
