import os
import re
import logging

logger = logging.getLogger("vault-otp")

API_ID = int(os.environ["TELEGRAM_API_ID"]) if os.environ.get("TELEGRAM_API_ID") else None
API_HASH = os.environ.get("TELEGRAM_API_HASH")

DIGITS_RE = re.compile(r"\d{4,7}")
TELEGRAM_SERVICE_ID = 777000


def _extract_code(text: str):
    if not text:
        return None
    m = re.search(r"code[^0-9]{0,15}(\d[\s\-]?){4,7}", text, re.IGNORECASE)
    if m:
        digits = re.sub(r"\D", "", m.group(0))
        if 4 <= len(digits) <= 7:
            return digits
    m = DIGITS_RE.search(text)
    return m.group(0) if m else None


async def _fetch_pyrogram(session_string):
    """Returns (code, message, connected)."""
    from pyrogram import Client
    app = Client(
        name="vault_otp",
        api_id=API_ID,
        api_hash=API_HASH,
        session_string=session_string,
        in_memory=True,
        no_updates=True,
    )
    await app.start()
    try:
        async for msg in app.get_chat_history(TELEGRAM_SERVICE_ID, limit=12):
            text = msg.text or msg.caption or ""
            code = _extract_code(text)
            if code:
                return code, text, True
    finally:
        try:
            await app.stop()
        except Exception:
            pass
    return None, None, True


async def _fetch_telethon(session_string):
    """Returns (code, message, connected)."""
    from telethon import TelegramClient
    from telethon.sessions import StringSession
    client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            return None, None, False
        async for msg in client.iter_messages(TELEGRAM_SERVICE_ID, limit=12):
            text = msg.message or ""
            code = _extract_code(text)
            if code:
                return code, text, True
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
    return None, None, True


async def fetch_login_code(session_string: str):
    """Read the latest Telegram login code (peer 777000) from a stored account session.
    Supports BOTH Telethon and Pyrogram session-string formats by trying each in turn."""
    if not API_ID or not API_HASH:
        return None, "Telegram API credentials not configured"
    if not session_string or len(session_string) < 10:
        return None, "No valid session string available for this account"

    connected = False
    last_err = None
    for fn in (_fetch_telethon, _fetch_pyrogram):
        try:
            code, text, conn = await fn(session_string)
            if conn:
                connected = True
            if code:
                return {"code": code, "message": text}, None
        except Exception as e:
            last_err = str(e)
            continue

    if connected:
        return None, "Connected, but no login code found yet. Trigger the login on the account, then retry."
    if last_err:
        logger.warning("OTP session open failed: %s", last_err)
    return None, "Could not open this session (invalid or expired session string)."
