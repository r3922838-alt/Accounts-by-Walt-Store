import os
import re
import asyncio
from pyrogram import Client

API_ID = int(os.environ["TELEGRAM_API_ID"]) if os.environ.get("TELEGRAM_API_ID") else None
API_HASH = os.environ.get("TELEGRAM_API_HASH")

CODE_RE = re.compile(r"(\d[\s\-]?){4,7}")
DIGITS_RE = re.compile(r"\d{4,7}")
TELEGRAM_SERVICE_ID = 777000


def _extract_code(text: str):
    if not text:
        return None
    # Prefer codes near the word "code"
    m = re.search(r"code[^0-9]{0,15}(\d[\s\-]?){4,7}", text, re.IGNORECASE)
    if m:
        digits = re.sub(r"\D", "", m.group(0))
        if 4 <= len(digits) <= 7:
            return digits
    m = DIGITS_RE.search(text)
    return m.group(0) if m else None


async def fetch_login_code(session_string: str):
    """Connect to a stored Telegram account (Pyrogram session string) and read the
    latest login code sent by Telegram service notifications (peer 777000)."""
    if not API_ID or not API_HASH:
        return None, "Telegram API credentials not configured"
    if not session_string or len(session_string) < 10:
        return None, "No valid session string available for this account"

    try:
        app = Client(
            name="vault_otp",
            api_id=API_ID,
            api_hash=API_HASH,
            session_string=session_string,
            in_memory=True,
            no_updates=True,
        )
    except Exception as e:
        return None, f"Invalid session string: {str(e)}"

    try:
        await app.start()
        try:
            code = None
            full_text = None
            async for msg in app.get_chat_history(TELEGRAM_SERVICE_ID, limit=10):
                text = msg.text or msg.caption or ""
                if "code" in text.lower() or "login" in text.lower():
                    c = _extract_code(text)
                    if c:
                        code, full_text = c, text
                        break
            if not code:
                async for msg in app.get_chat_history(TELEGRAM_SERVICE_ID, limit=10):
                    text = msg.text or msg.caption or ""
                    c = _extract_code(text)
                    if c:
                        code, full_text = c, text
                        break
        finally:
            await app.stop()
        if not code:
            return None, "No login code found yet. Trigger the login, then retry."
        return {"code": code, "message": full_text}, None
    except Exception as e:
        return None, f"Failed to read OTP: {str(e)}"
