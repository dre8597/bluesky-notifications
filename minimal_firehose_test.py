import asyncio
import logging
from atproto import AsyncFirehoseSubscribeReposClient, models
from typing import Any

# Configure basic logging
logging.basicConfig(level=logging.DEBUG)

async def on_message_callback(message: Any) -> None:
    """Placeholder callback for received messages."""
    logging.info(f"Received message: {type(message)}")

async def on_error_callback(error: Exception) -> None:
    """Placeholder callback for errors."""
    logging.error(f"An error occurred: {error}")

async def main():
    """Main function to start the firehose client."""
    logging.info("Initializing minimal firehose client...")
    # Initialize with default settings (should use default timeout)
    client = AsyncFirehoseSubscribeReposClient()
    logging.info("Client initialized.")

    try:
        logging.info("Attempting to start client...")
        await client.start(on_message_callback, on_error_callback)
        logging.info("Client start() method finished.")
    except Exception as e:
        logging.error(f"Exception during client start: {e}", exc_info=True)
    finally:
        logging.info("Stopping client (if started)...")
        # Ensure client resources are cleaned up if start() was interrupted or exited
        # await client.stop() # Note: .stop() might not exist or work as expected depending on library state
        logging.info("Client stop attempted.")

if __name__ == "__main__":
    logging.info("Running minimal firehose test...")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("KeyboardInterrupt received, exiting.")
    logging.info("Minimal firehose test finished.")
