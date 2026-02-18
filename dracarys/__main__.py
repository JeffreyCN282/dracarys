"""Entry point for Dracarys — python -m dracarys."""

import asyncio
import logging
import os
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
        loop.run_until_complete(_run_all(app))
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        loop.run_until_complete(app.shutdown())
        loop.close()
        logger.info("Dracarys has gone to sleep.")


async def _run_all(app: Dracarys):
    """Start both Telegram and WhatsApp gateways (whichever are configured)."""
    from dracarys.gateway.whatsapp import WhatsAppGateway
    from dracarys.utils.health import set_whatsapp_gateway

    # Initialize WhatsApp gateway if configured
    whatsapp_gw = None
    wa_token = (
        app.config.get("whatsapp", {}).get("access_token")
        or os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    )
    if wa_token:
        whatsapp_gw = WhatsAppGateway(app)
        whatsapp_gw.configure(app.config)
        await whatsapp_gw.start()
        set_whatsapp_gateway(whatsapp_gw)
        logger.info("WhatsApp gateway configured and registered")

    # Check if Telegram is configured
    telegram_token = app.config["bot"].get("telegram_token", "")

    if telegram_token:
        # run_bot handles app init, health server, and event loop
        # WhatsApp webhook routes are already registered on the same FastAPI app
        await run_bot(app)
    elif whatsapp_gw:
        # WhatsApp-only mode: manually init app and start health server
        await app.initialize()

        from dracarys.utils.health import app as health_app, set_oauth_manager
        set_oauth_manager(app.oauth_manager)

        import threading
        import uvicorn
        config = uvicorn.Config(health_app, host="0.0.0.0", port=8080, log_level="warning")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        logger.info("Health/webhook server started on port 8080 (WhatsApp-only mode)")

        # Wire WhatsApp into scheduler if phone is stored
        wa_phone = await app.store.get_preference("whatsapp_phone")
        if wa_phone:
            app.scheduler.wire(app, whatsapp_gateway=whatsapp_gw, whatsapp_phone=wa_phone)

        logger.info("Dracarys is listening on WhatsApp. Say the word.")

        stop_event = asyncio.Event()
        try:
            await stop_event.wait()
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            await whatsapp_gw.stop()
    else:
        logger.error(
            "No gateway configured. Set TELEGRAM_BOT_TOKEN or "
            "WHATSAPP_ACCESS_TOKEN in .env"
        )


if __name__ == "__main__":
    main()
