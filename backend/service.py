"""Background runner for AVYRA. Runs without a console and logs to a file."""

import logging
import os
import sys
from pathlib import Path

import uvicorn

HOST = "127.0.0.1"
PORT = 8765


def log_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    path = Path(base) / "AVYRA" / "service.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def configure_logging() -> None:
    logging.basicConfig(
        filename=log_path(),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main() -> int:
    configure_logging()
    logging.getLogger("avyra").info("Starting AVYRA service on %s:%s", HOST, PORT)
    # log_config=None: pythonw has no console, so uvicorn must not write to stdout.
    uvicorn.run("backend.main:app", host=HOST, port=PORT, log_config=None,
                access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())