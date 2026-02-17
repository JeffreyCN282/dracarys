"""Entry point for Dracarys — python -m dracarys."""

import asyncio
import logging
import signal
import sys

from dracarys.app import Dracarys
from dracarys.gateway.bot import run_bot

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("dracarys")


def main():
    logger.info("Dracarys is waking up...")

    app = Dracarys()

    # Handle graceful shutdown
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    def shutdown_handler(sig, frame):
        logger.info("Shutdown signal received")
        loop.stop()

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    try:
        loop.run_until_complete(run_bot(app))
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        loop.run_until_complete(app.shutdown())
        loop.close()
        logger.info("Dracarys has gone to sleep.")


if __name__ == "__main__":
    main()
