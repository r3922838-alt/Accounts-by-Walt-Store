"""VAULT Store Telegram bot — interactive, button driven.
Runs as a separate supervisor process (long polling). Shares MongoDB + accounts with the website.
Purchases & OTP fetch go through the backend API using a JWT minted for the linked user, so all
business logic stays in one place (server.py)."""
import os
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import jwt
import httpx
from motor.motor_asyncio import AsyncIOMotorClient
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("vault-bot")

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
JWT_SECRET = os.environ["JWT_SECRET"]
ADMIN_CONTACT = os.environ.get("ADMIN_CONTACT", "@VAULT_Store_admi")
API = "http://localhost:8001/api"

mongo = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = mongo[os.environ["DB_NAME"]]

PLATFORM_EMOJI = {"telegram": "✈️", "whatsapp": "🟢", "facebook": "🔵", "instagram": "📸"}
PLATFORM_LABEL = {"telegram": "Telegram", "whatsapp": "WhatsApp", "facebook": "Facebook", "instagram": "Instagram"}


def flag(code):
    code = (code or "").upper()
    if len(code) != 2 or not code.isalpha():
        return "🏳️"
    return chr(0x1F1E6 + ord(code[0]) - 65) + chr(0x1F1E6 + ord(code[1]) - 65)


def make_token(user):
    payload = {"sub": user["_id"], "email": user["email"], "type": "access",
               "exp": datetime.now(timezone.utc) + timedelta(minutes=10)}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


async def linked_user(chat_id):
    return await db.users.find_one({"telegram_chat_id": chat_id})


async def api_get(path, user=None):
    headers = {"Authorization": f"Bearer {make_token(user)}"} if user else {}
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.get(f"{API}{path}", headers=headers)
        return r.status_code, (r.json() if r.content else {})


async def api_post(path, user, body=None):
    headers = {"Authorization": f"Bearer {make_token(user)}"}
    async with httpx.AsyncClient(timeout=90) as c:
        r = await c.post(f"{API}{path}", headers=headers, json=body or {})
        try:
            return r.status_code, r.json()
        except Exception:
            return r.status_code, {}


def main_menu_kb(linked):
    if not linked:
        return InlineKeyboardMarkup([[InlineKeyboardButton("🔗 How to link account", callback_data="help")]])
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛒 Browse & Buy", callback_data="browse"),
         InlineKeyboardButton("💰 Balance", callback_data="balance")],
        [InlineKeyboardButton("📦 My Orders", callback_data="orders"),
         InlineKeyboardButton("➕ Add Funds", callback_data="addfunds")],
        [InlineKeyboardButton("❓ Help", callback_data="help")],
    ])


WELCOME = (
    "🔐 *VAULT STORE*\n\n"
    "Marketplace for verified Telegram, WhatsApp, Facebook & Instagram accounts from around the world.\n"
    "✈️ Telegram → *instant live OTP*\n"
    "🟢🔵📸 Others → *manual delivery via admin*\n"
)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = await linked_user(update.effective_chat.id)
    if user:
        text = WELCOME + f"\n✅ Linked as *{user['email']}*\nChoose an option below:"
    else:
        text = WELCOME + "\n⚠️ Not linked yet. Get your *6-digit code* from the website dashboard and send `/link <code>`."
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=main_menu_kb(bool(user)))


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "*How to use VAULT Store bot*\n\n"
        "1️⃣ Create an account on the website and add funds (contact admin).\n"
        f"2️⃣ Copy your *6-digit link code* from the dashboard.\n"
        "3️⃣ Send `/link <code>` here to connect.\n"
        "4️⃣ Tap *Browse & Buy* to purchase accounts.\n"
        "5️⃣ For Telegram accounts, tap *Get Live OTP* to read the login code instantly.\n\n"
        f"Need funds or help? Contact {ADMIN_CONTACT}"
    )
    if update.message:
        await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: `/link 123456` (get the code from your website dashboard)", parse_mode=ParseMode.MARKDOWN)
        return
    code = context.args[0].strip()
    user = await db.users.find_one({"bot_code": code})
    if not user:
        await update.message.reply_text("❌ Invalid code. Check your dashboard and try again.")
        return
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"telegram_chat_id": update.effective_chat.id}})
    await update.message.reply_text(
        f"✅ Linked to *{user['email']}*!", parse_mode=ParseMode.MARKDOWN, reply_markup=main_menu_kb(True)
    )


# --------------------------------------------------------------------------
# Callback handlers
# --------------------------------------------------------------------------
async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    chat_id = q.message.chat_id
    user = await linked_user(chat_id)

    if data == "help":
        text = (
            "*How to use*\n\n"
            "1️⃣ Sign up on the website & add funds.\n"
            "2️⃣ Copy your 6-digit code from the dashboard.\n"
            "3️⃣ Send `/link <code>` here.\n"
            "4️⃣ Browse & Buy, then Get Live OTP for Telegram.\n\n"
            f"Support: {ADMIN_CONTACT}"
        )
        return await q.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb())

    if not user:
        return await q.edit_message_text(
            "⚠️ Link your account first. Send `/link <code>` (code is on the website dashboard).",
            parse_mode=ParseMode.MARKDOWN,
        )

    if data == "menu":
        return await q.edit_message_text(WELCOME + f"\n✅ Linked as *{user['email']}*", parse_mode=ParseMode.MARKDOWN, reply_markup=main_menu_kb(True))

    if data == "balance":
        _, me = await api_get("/auth/me", user)
        _, st = await api_get("/settings/public")
        rate = st.get("usd_inr_rate", 83.0)
        inr = me.get("wallet_inr", 0.0)
        return await q.edit_message_text(
            f"💰 *Wallet Balance*\n\n₹{inr:,.2f} INR\n${inr/rate:,.2f} USD\n\nAdd funds: {ADMIN_CONTACT}",
            parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb(),
        )

    if data == "addfunds":
        return await q.edit_message_text(
            f"➕ *Add Funds*\n\nContact {ADMIN_CONTACT} on Telegram and share your email:\n`{user['email']}`\n\nAdmin will credit your wallet instantly.",
            parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb(),
        )

    if data == "browse":
        return await show_platforms(q)

    if data.startswith("plat|"):
        platform = data.split("|", 1)[1]
        return await show_countries(q, platform)

    if data.startswith("buy|"):
        _, platform, cc = data.split("|")
        return await show_confirm(q, platform, cc)

    if data.startswith("ok|"):
        _, platform, cc = data.split("|")
        return await do_purchase(q, user, platform, cc)

    if data == "orders":
        return await show_orders(q, user)

    if data.startswith("otp|"):
        order_id = data.split("|", 1)[1]
        return await do_otp(q, user, order_id)


def back_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")]])


async def show_platforms(q):
    _, data = await api_get("/stock")
    counts = {}
    for it in data.get("items", []):
        counts[it["platform"]] = counts.get(it["platform"], 0) + it["count"]
    rows = []
    for p in ["telegram", "whatsapp", "facebook", "instagram"]:
        n = counts.get(p, 0)
        tag = "INSTANT OTP" if p == "telegram" else "MANUAL"
        rows.append([InlineKeyboardButton(f"{PLATFORM_EMOJI[p]} {PLATFORM_LABEL[p]} · {n} in stock · {tag}", callback_data=f"plat|{p}")])
    rows.append([InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")])
    await q.edit_message_text("🛒 *Choose a platform*", parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(rows))


async def show_countries(q, platform):
    _, data = await api_get(f"/stock?platform={platform}")
    items = data.get("items", [])
    if not items:
        return await q.edit_message_text(f"No {PLATFORM_LABEL.get(platform, platform)} stock available right now.", reply_markup=back_kb())
    rows = []
    for it in items:
        label = f"{flag(it['country_code'])} {it['country_name']} · ₹{it['price_inr']:,.0f} (${it['price_usd']:,.2f}) · {it['count']} left"
        rows.append([InlineKeyboardButton(label, callback_data=f"buy|{platform}|{it['country_code']}")])
    rows.append([InlineKeyboardButton("⬅️ Back", callback_data="browse")])
    await q.edit_message_text(
        f"{PLATFORM_EMOJI.get(platform,'')} *{PLATFORM_LABEL.get(platform, platform)}* — select a country:",
        parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(rows),
    )


async def show_confirm(q, platform, cc):
    _, data = await api_get(f"/stock?platform={platform}&country={cc}")
    items = data.get("items", [])
    if not items:
        return await q.edit_message_text("Out of stock. Pick another.", reply_markup=back_kb())
    it = items[0]
    method = "Instant live OTP" if platform == "telegram" else "Manual (admin delivery)"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"✅ Confirm · Pay ₹{it['price_inr']:,.0f}", callback_data=f"ok|{platform}|{cc}")],
        [InlineKeyboardButton("⬅️ Back", callback_data=f"plat|{platform}")],
    ])
    await q.edit_message_text(
        f"{PLATFORM_EMOJI.get(platform,'')} *{PLATFORM_LABEL.get(platform, platform)}*\n"
        f"{flag(cc)} {it['country_name']}\n\n"
        f"💵 Price: *₹{it['price_inr']:,.0f}* (${it['price_usd']:,.2f})\n"
        f"⚙️ Delivery: {method}\n\nAmount is deducted from your wallet.",
        parse_mode=ParseMode.MARKDOWN, reply_markup=kb,
    )


async def do_purchase(q, user, platform, cc):
    await q.edit_message_text("⏳ Processing purchase…")
    status, res = await api_post("/purchase", user, {"platform": platform, "country_code": cc})
    if status != 200:
        detail = res.get("detail") if isinstance(res, dict) else None
        msg = detail if isinstance(detail, str) else "Purchase failed."
        return await q.edit_message_text(f"❌ {msg}", reply_markup=back_kb())
    order = res["order"]
    if order["method"] == "instant":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("⚡ Get Live OTP", callback_data=f"otp|{order['id']}")],
            [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")],
        ])
        twofa = f"\n🔐 2FA Password: `{order['two_fa_password']}`" if order.get("two_fa_password") else ""
        await q.edit_message_text(
            f"✅ *Purchase complete!*\n\n📱 Account: `{order.get('phone_number','—')}`{twofa}\n\n"
            "Trigger login on the account, then tap *Get Live OTP* to read the code.",
            parse_mode=ParseMode.MARKDOWN, reply_markup=kb,
        )
    else:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"💬 Contact {ADMIN_CONTACT}", url=f"https://t.me/{ADMIN_CONTACT.lstrip('@')}")],
            [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")],
        ])
        await q.edit_message_text(
            "✅ *Order placed!*\n\nThis is a *manual* delivery. Contact admin with your email to receive the account credentials.",
            parse_mode=ParseMode.MARKDOWN, reply_markup=kb,
        )


async def do_otp(q, user, order_id):
    await q.edit_message_text("⚡ Reading live OTP…")
    status, res = await api_post(f"/orders/{order_id}/otp", user)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 Re-fetch", callback_data=f"otp|{order_id}")],
        [InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")],
    ])
    if status != 200 or not res.get("success"):
        msg = res.get("error") if isinstance(res, dict) else None
        if not msg:
            detail = res.get("detail") if isinstance(res, dict) else None
            msg = detail if isinstance(detail, str) else "Could not read OTP yet."
        return await q.edit_message_text(f"⚠️ {msg}", reply_markup=kb)
    await q.edit_message_text(
        f"🔑 *Live Login Code*\n\n`{res['otp_code']}`\n\n_Tap to copy. Re-fetch for a newer code._",
        parse_mode=ParseMode.MARKDOWN, reply_markup=kb,
    )


async def show_orders(q, user):
    _, data = await api_get("/orders", user)
    orders = data.get("orders", [])
    if not orders:
        return await q.edit_message_text("📦 You have no orders yet.", reply_markup=back_kb())
    rows = []
    lines = ["📦 *My Orders*\n"]
    for o in orders[:8]:
        lines.append(f"{PLATFORM_EMOJI.get(o['platform'],'•')} {PLATFORM_LABEL.get(o['platform'],o['platform'])} · {flag(o.get('country_code'))} {o.get('country_name')} · {o['status']}")
        if o["platform"] == "telegram":
            rows.append([InlineKeyboardButton(f"⚡ OTP · {o.get('country_name')}", callback_data=f"otp|{o['id']}")])
    rows.append([InlineKeyboardButton("⬅️ Main Menu", callback_data="menu")])
    await q.edit_message_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(rows))


def main():
    if not TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set; bot will not start.")
        return
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("link", cmd_link))
    app.add_handler(CallbackQueryHandler(on_callback))
    logger.info("VAULT interactive bot starting (long polling)...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
