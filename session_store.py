"""Local-only persistence of authorized Pyrofork sessions."""

import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv, set_key

USER_KEY = "SESSION_STRING"
BOT_KEY = "BOT_SESSION_STRING"
ENV_FILE = Path(os.getenv("CLONEBOT_SESSION_ENV") or ".env")


def load_sessions():
    load_dotenv(".env")
    if ENV_FILE != Path(".env"):
        # Compose supplies blank .env entries in the process environment.
        for key, value in dotenv_values(ENV_FILE, interpolate=False).items():
            if key in (USER_KEY, BOT_KEY, "OWNER_ID") and value and not os.getenv(key):
                os.environ[key] = value


def store(key, value):
    if ENV_FILE.is_symlink():
        raise SystemExit("Use a regular private file for session storage.")
    try:
        ENV_FILE.parent.mkdir(parents=True, exist_ok=True)
        ENV_FILE.touch(mode=0o600, exist_ok=True)
        ENV_FILE.chmod(0o600)
        current = dotenv_values(ENV_FILE, interpolate=False).get(key)
        if current != value:
            if value and current:
                raise SystemExit(
                    f"{key} differs from the saved value. Check the active configuration."
                )
            success, _, _ = set_key(str(ENV_FILE), key, value, quote_mode="auto")
            if not success:
                raise SystemExit(f"Could not save {key}. Check .env permissions.")
            ENV_FILE.chmod(0o600)
        os.environ[key] = value
    except OSError:
        raise SystemExit(
            "Cannot write the private session file. Check directory permissions."
        ) from None


async def remember(client, *, bot=False):
    """Export only after checking that the authenticated identity is the expected one."""
    me = client.me
    if bool(me.is_bot) != bot:
        raise SystemExit(
            "Account type mismatch. Use a phone number for the owner and BOT_TOKEN for the bot."
        )
    key = BOT_KEY if bot else USER_KEY
    expected = (
        os.environ["BOT_TOKEN"].partition(":")[0] if bot else os.getenv("OWNER_ID", "").strip()
    )
    if (bot or expected) and str(me.id) != expected:
        raise SystemExit(
            f"Account mismatch for {key}. Verify your configuration before restarting."
        )
    value = os.getenv(key, "").strip()
    if not value:
        value = await client.export_session_string()
        if not isinstance(value, str) or not value.strip():
            raise SystemExit("Telegram returned an empty session.")
    store(key, value)
    if not bot and not expected:
        store("OWNER_ID", str(me.id))
