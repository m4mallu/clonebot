"""Local session helper. Stop the running bot before using this script."""

import asyncio
import os
import sys

from main import account, controller
from session_store import BOT_KEY, USER_KEY, remember, store


async def run():
    bot = "--bot" in sys.argv
    key = BOT_KEY if bot else USER_KEY
    if not os.getenv("API_ID") or not os.getenv("API_HASH"):
        raise SystemExit("Set API_ID and API_HASH in .env first.")
    if bot and not os.getenv("BOT_TOKEN"):
        raise SystemExit("Set BOT_TOKEN first.")
    client = controller() if bot else account()
    await client.start()
    try:
        await remember(client, bot=bot)
        if not bot:
            print("OWNER_ID=" + str(client.me.id))
        print(f"{key} saved privately.")
        if (
            "--logout" in sys.argv
            and input("Type LOGOUT to revoke this Telegram session: ") == "LOGOUT"
        ):
            await client.log_out()
            store(key, "")
            print(f"Session revoked. Cleared {key}.")
    finally:
        if client.is_connected:
            await client.stop()


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(run())
