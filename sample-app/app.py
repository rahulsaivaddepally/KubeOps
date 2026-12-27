"""Configurable sample microservice for demonstrating Kubernetes failure scenarios.

Environment variables:
  APP_NAME             Display name for the service
  APP_VERSION          Version string
  CRASH_ON_START       If "true", exits immediately with CRASH_EXIT_CODE (Scenario 1)
  CRASH_EXIT_CODE      Exit code when crashing (default: 1)
  ALLOCATE_MEMORY_MB   Amount of RAM to intentionally hold in MB (Scenario 4)
  ALLOCATE_STEP_MB     Chunk size when allocating memory (default: 16)
"""

import logging
import os
import sys
import threading
import time
from typing import List

from fastapi import FastAPI, Response

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("sample-app")

APP_NAME = os.getenv("APP_NAME", "demo-service")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
CRASH_ON_START = os.getenv("CRASH_ON_START", "false").lower() == "true"
CRASH_EXIT_CODE = int(os.getenv("CRASH_EXIT_CODE", "1"))
ALLOCATE_MEMORY_MB = int(os.getenv("ALLOCATE_MEMORY_MB", "0"))
ALLOCATE_STEP_MB = max(1, int(os.getenv("ALLOCATE_STEP_MB", "16")))
START_TIME = time.time()

# Keep references so Python does not garbage-collect allocated memory blocks.
_MEMORY_BALLAST: List[bytearray] = []
_REQUEST_COUNT = 0

if CRASH_ON_START:
    logger.error("Starting demo app '%s' v%s", APP_NAME, APP_VERSION)
    logger.error("CRASH_ON_START=true detected! Simulating fatal startup error.")
    logger.critical("Exiting with status code %d", CRASH_EXIT_CODE)
    sys.exit(CRASH_EXIT_CODE)


def _allocate_memory_worker() -> None:
    if ALLOCATE_MEMORY_MB <= 0:
        return
    logger.info("ALLOCATE_MEMORY_MB=%d configured; gradually allocating memory.", ALLOCATE_MEMORY_MB)
    allocated = 0
    while allocated < ALLOCATE_MEMORY_MB:
        chunk = min(ALLOCATE_STEP_MB, ALLOCATE_MEMORY_MB - allocated)
        _MEMORY_BALLAST.append(bytearray(chunk * 1024 * 1024))
        allocated += chunk
        logger.info("Allocated %d / %d MB", allocated, ALLOCATE_MEMORY_MB)
        time.sleep(1.0)


threading.Thread(target=_allocate_memory_worker, daemon=True).start()

app = FastAPI(title=APP_NAME, version=APP_VERSION)


@app.get("/")
def root():
    global _REQUEST_COUNT
    _REQUEST_COUNT += 1
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "status": "running",
        "allocated_memory_mb": len(_MEMORY_BALLAST) * ALLOCATE_STEP_MB,
    }


@app.get("/health")
def health():
    return {"status": "healthy", "service": APP_NAME, "version": APP_VERSION}


@app.get("/metrics")
def metrics():
    uptime = round(time.time() - START_TIME, 2)
    alloc_mb = ALLOCATE_MEMORY_MB
    body = (
        "# HELP sample_app_requests_total Total HTTP requests handled.\n"
        "# TYPE sample_app_requests_total counter\n"
        f'sample_app_requests_total{{service="{APP_NAME}"}} {_REQUEST_COUNT}\n'
        "# HELP sample_app_uptime_seconds Service uptime in seconds.\n"
        "# TYPE sample_app_uptime_seconds gauge\n"
        f'sample_app_uptime_seconds{{service="{APP_NAME}"}} {uptime}\n'
        "# HELP sample_app_configured_memory_mb Configured ballast memory in MB.\n"
        "# TYPE sample_app_configured_memory_mb gauge\n"
        f'sample_app_configured_memory_mb{{service="{APP_NAME}"}} {alloc_mb}\n'
    )
    return Response(content=body, media_type="text/plain; version=0.0.4")
