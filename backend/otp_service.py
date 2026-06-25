import os
import re
import asyncio
from telethon import TelegramClient
from telethon.sessions import StringSession

API_ID = int(os.environ["TELEGRAM_API_ID"]) if os.environ.get("TELEGRAM_API_ID") else None
API_HASH = os.environ.get("TELEGRAM_API_HASH")

CODE_RE = re.compile(r"(\d{5,7})")


async def fetch_login_code(session_string: str):
    """Connect to a stored Telegram account session and read the latest login code
    sent by Telegram service notifications (peer 777000)."""
    if not API_ID or not API_HASH:
        return None, "Telegram API credentials not configured"
    if not session_string:
        return None, "No session string available for this account"

    try:
        client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
    except Exception as e:
        return None, f"Invalid session string: {str(e)}"
    try:
        await client.connect()
        if not await client.is_user_authorized():
            return None, "Account session is not authorized (expired/invalid)"

        code = None
        full_text = None
        async for msg in client.iter_messages(777000, limit=8):
            text = msg.message or ""
            if "code" in text.lower() or "login" in text.lower():
                m = CODE_RE.search(text)
                if m:
                    code = m.group(1)
                    full_text = text
                    break
        if not code:
            # fallback: scan any recent service message for a numeric code
            async for msg in client.iter_messages(777000, limit=8):
                text = msg.message or ""
                m = CODE_RE.search(text)
                if m:
                    code = m.group(1)
                    full_text = text
                    break
        if not code:
            return None, "No login code found yet. Trigger the login on the account, then retry."
        return {"code": code, "message": full_text}, None
    except Exception as e:
        return None, f"Failed to read OTP: {str(e)}"
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
