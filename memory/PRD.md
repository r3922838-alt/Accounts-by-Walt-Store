# VAULT Store — Account Marketplace (Website + Telegram Bot)

## Original Problem Statement
Telegram bot + linked website to sell Telegram, WhatsApp, Facebook, Instagram accounts by country.
Telegram = instant live OTP delivery; others = manual (contact admin on Telegram). Wallet-based money
system (INR + USD) where admin credits user wallets. Same login for site & bot. Admin panel to manage
stock, users, orders and settings.

## User Choices
- Build both website AND Telegram bot now
- Real instant OTP via Telethon session strings (API ID/Hash provided)
- Auth: email + password (custom JWT)
- Wallet currency: INR + USD (admin-set USD→INR rate)
- Admin contact: @VAULT_Store_admi

## Architecture
- **Backend**: FastAPI (`/app/backend/server.py`), MongoDB (Motor). JWT (Bearer) auth, bcrypt hashing.
  `otp_service.py` = Telethon live OTP fetcher. All routes under `/api`.
- **Telegram bot**: `/app/backend/telegram_bot.py`, separate supervisor process (long polling).
  Commands: /start, /link <code>, /balance, /stock, /help.
- **Frontend**: React + Tailwind, dark terminal/crypto-exchange aesthetic (Azeret Mono / IBM Plex Sans /
  JetBrains Mono, emerald accent). react-icons + react-world-flags.

## Implemented (2026-06-25)
- Email/password register + login (JWT), admin role + admin-email promotion, admin seeding (two admins).
- Update v2: black + orange theme; second owner admin (rajthakursonu17@gmail.com); admins can promote/demote
  other users to admin (last-admin guard); interactive button-driven Telegram bot (browse/buy/OTP in chat);
  live OTP switched to Pyrogram (`otp_service.py`).
- Landing page, user Dashboard (wallet INR+USD, 6-digit bot link code, recent orders, quick links).
- Browse Stock: platform filters, grouped availability, country flags, INR+USD pricing, Instant/Manual badges.
- Purchase flow: wallet debit + transaction; Telegram → instant order + live OTP fetch; others → manual_pending
  order with credentials hidden until admin delivers.
- My Orders page (OTP re-fetch for Telegram; contact-admin for manual).
- Add Funds page (admin Telegram contact + transaction history).
- Admin panel: dashboard stats, stock CRUD (with Telethon session field), users (add funds, ban/unban),
  orders (mark manual delivered), settings (admin contact, USD-INR rate, admin emails).
- Telegram bot live and polling; account linking via dashboard 6-digit code.
- Test data seeded; 30/30 backend tests + frontend flows passing.

## Test Credentials
- Admin: admin@vaultstore.com / VaultAdmin@2026
- Buyer (₹5000 credit): buyer@test.com / Buyer@123

## Backlog / Next
- P1: Real Telethon session strings must be added by admin to enable live OTP end-to-end (demo strings return 502).
- P1: Add brute-force lockout on login (5 fails / 15 min) per auth spec.
- P2: Bot interactive purchase flow (buy directly inside Telegram).
- P2: Guard against negative add-funds; migrate FastAPI startup events to lifespan; typed Pydantic bodies.
- P2: Country/search filter on Browse; order pagination; email notifications.
