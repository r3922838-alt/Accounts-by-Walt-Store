"""VAULT Store Telegram bot. Runs as a separate supervisor process (long polling).
Shares the same MongoDB and user accounts as the website."""
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from motor.motor_asyncio import AsyncIOMotorClient
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("vault-bot")

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
mongo = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = mongo[os.environ["DB_NAME"]]


async def get_settings():
    s = await db.settings.find_one({"_id": "global"})
    return s or {"admin_contact": os.environ.get("ADMIN_CONTACT", "@VAULT_Store_admi"), "usd_inr_rate": 83.0}


async def linked_user(chat_id):
    return await db.users.find_one({"telegram_chat_id": chat_id})


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🔐 *VAULT STORE*\n\n"
        "Marketplace for verified Telegram, WhatsApp, Facebook & Instagram accounts.\n\n"
        "*Commands:*\n"
        "/link `<6-digit code>` — link your website account\n"
        "/balance — check your wallet\n"
        "/stock — see available accounts\n"
        "/help — show help\n\n"
        "Get your 6-digit link code from the website dashboard."
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, context)


async def cmd_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /link <6-digit code> (find it on your website dashboard)")
        return
    code = context.args[0].strip()
    user = await db.users.find_one({"bot_code": code})
    if not user:
        await update.message.reply_text("❌ Invalid code. Check your dashboard and try again.")
        return
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"telegram_chat_id": update.effective_chat.id}})
    await update.message.reply_text(f"✅ Linked to *{user['email']}*. Use /balance and /stock now.", parse_mode="Markdown")


async def cmd_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = await linked_user(update.effective_chat.id)
    if not user:
        await update.message.reply_text("You are not linked yet. Use /link <code> from your dashboard.")
        return
    s = await get_settings()
    rate = s.get("usd_inr_rate", 83.0)
    inr = user.get("wallet_inr", 0.0)
    usd = inr / rate if rate else 0
    await update.message.reply_text(
        f"💰 *Wallet Balance*\n₹{inr:,.2f} INR  |  ${usd:,.2f} USD\n\nTo add funds, contact {s.get('admin_contact')}",
        parse_mode="Markdown",
    )


async def cmd_stock(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pipeline = [
        {"$match": {"status": "available"}},
        {"$group": {"_id": {"p": "$platform", "c": "$country_name"}, "n": {"$sum": 1}, "price": {"$min": "$price_inr"}}},
        {"$sort": {"_id.p": 1}},
    ]
    rows = await db.accounts.aggregate(pipeline).to_list(100)
    if not rows:
        await update.message.reply_text("No stock available right now. Check back soon.")
        return
    s = await get_settings()
    rate = s.get("usd_inr_rate", 83.0)
    lines = ["📦 *Available Stock*\n"]
    emoji = {"telegram": "✈️", "whatsapp": "🟢", "facebook": "🔵", "instagram": "📸"}
    for r in rows:
        p = r["_id"]["p"]
        method = "INSTANT OTP" if p == "telegram" else "MANUAL"
        usd = r["price"] / rate if rate else 0
        lines.append(f"{emoji.get(p,'•')} *{p.title()}* — {r['_id']['c']}\n   {r['n']} in stock · ₹{r['price']:,.0f} (${usd:,.2f}) · {method}")
    lines.append("\n🛒 Purchase on the website dashboard.")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


def main():
    if not TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set; bot will not start.")
        return
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("link", cmd_link))
    app.add_handler(CommandHandler("balance", cmd_balance))
    app.add_handler(CommandHandler("stock", cmd_stock))
    logger.info("VAULT bot starting (long polling)...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
