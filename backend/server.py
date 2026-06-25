from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import os
import uuid
import random
import logging
import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
from typing import List, Optional

from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr

from otp_service import fetch_login_code

# ----------------------------------------------------------------------------
# Setup
# ----------------------------------------------------------------------------
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALGORITHM = "HS256"

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("vault")

app = FastAPI(title="VAULT Store API")
api = APIRouter(prefix="/api")

PLATFORMS = ["telegram", "whatsapp", "facebook", "instagram"]


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
        "type": "access",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def public_user(u: dict) -> dict:
    return {
        "id": u["_id"],
        "email": u["email"],
        "name": u.get("name", ""),
        "role": u.get("role", "user"),
        "wallet_inr": u.get("wallet_inr", 0.0),
        "bot_code": u.get("bot_code"),
        "telegram_chat_id": u.get("telegram_chat_id"),
        "banned": u.get("banned", False),
        "created_at": u.get("created_at"),
    }


async def get_current_user(request: Request) -> dict:
    token = None
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[7:]
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"_id": payload["sub"]})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if user.get("banned"):
        raise HTTPException(status_code=403, detail="Account is banned")
    return user


async def get_admin_user(request: Request) -> dict:
    user = await get_current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def get_settings() -> dict:
    s = await db.settings.find_one({"_id": "global"})
    if not s:
        admins = [os.environ.get("ADMIN_EMAIL", "admin@vaultstore.com")]
        if os.environ.get("ADMIN2_EMAIL"):
            admins.append(os.environ["ADMIN2_EMAIL"])
        s = {
            "_id": "global",
            "admin_contact": os.environ.get("ADMIN_CONTACT", "@VAULT_Store_admi"),
            "usd_inr_rate": 83.0,
            "admin_emails": [e.lower() for e in admins],
        }
        await db.settings.insert_one(s)
    return s


# ----------------------------------------------------------------------------
# Models
# ----------------------------------------------------------------------------
class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class AccountIn(BaseModel):
    platform: str
    country_code: str
    country_name: str
    price_inr: float
    phone_number: Optional[str] = ""
    login_data: Optional[str] = ""
    session_string: Optional[str] = ""
    two_fa_password: Optional[str] = ""
    description: Optional[str] = ""


class AddFundsIn(BaseModel):
    user_id: str
    amount_inr: float
    note: Optional[str] = ""


class SettingsIn(BaseModel):
    admin_contact: Optional[str] = None
    usd_inr_rate: Optional[float] = None
    admin_emails: Optional[List[str]] = None


# ----------------------------------------------------------------------------
# Auth routes
# ----------------------------------------------------------------------------
@api.post("/auth/register")
async def register(body: RegisterIn):
    email = body.email.lower().strip()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    settings = await get_settings()
    role = "admin" if email in [e.lower() for e in settings.get("admin_emails", [])] else "user"
    uid = str(uuid.uuid4())
    bot_code = str(random.randint(100000, 999999))
    doc = {
        "_id": uid,
        "email": email,
        "name": body.name.strip(),
        "password_hash": hash_password(body.password),
        "role": role,
        "wallet_inr": 0.0,
        "bot_code": bot_code,
        "telegram_chat_id": None,
        "banned": False,
        "created_at": now_iso(),
    }
    await db.users.insert_one(doc)
    token = create_token(uid, email)
    return {"token": token, "user": public_user(doc)}


@api.post("/auth/login")
async def login(body: LoginIn):
    email = body.email.lower().strip()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.get("banned"):
        raise HTTPException(status_code=403, detail="Account is banned")
    token = create_token(user["_id"], email)
    return {"token": token, "user": public_user(user)}


@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return public_user(user)


# ----------------------------------------------------------------------------
# Stock / browse
# ----------------------------------------------------------------------------
@api.get("/stock")
async def browse_stock(platform: Optional[str] = None, country: Optional[str] = None):
    """Grouped available stock by platform + country."""
    match = {"status": "available"}
    if platform:
        match["platform"] = platform
    if country:
        match["country_code"] = country
    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": {"platform": "$platform", "country_code": "$country_code", "country_name": "$country_name"},
                "count": {"$sum": 1},
                "price_inr": {"$min": "$price_inr"},
                "description": {"$first": "$description"},
            }
        },
        {"$sort": {"_id.platform": 1, "count": -1}},
    ]
    rows = await db.accounts.aggregate(pipeline).to_list(500)
    settings = await get_settings()
    rate = settings.get("usd_inr_rate", 83.0)
    out = []
    for r in rows:
        out.append({
            "platform": r["_id"]["platform"],
            "country_code": r["_id"]["country_code"],
            "country_name": r["_id"]["country_name"],
            "count": r["count"],
            "price_inr": round(r["price_inr"], 2),
            "price_usd": round(r["price_inr"] / rate, 2) if rate else 0,
            "description": r.get("description", ""),
            "method": "instant" if r["_id"]["platform"] == "telegram" else "manual",
        })
    return {"items": out, "usd_inr_rate": rate}


@api.get("/stock/countries")
async def stock_countries():
    rows = await db.accounts.distinct("country_name", {"status": "available"})
    return {"countries": sorted(rows)}


# ----------------------------------------------------------------------------
# Purchase
# ----------------------------------------------------------------------------
@api.post("/purchase")
async def purchase(body: dict, user: dict = Depends(get_current_user)):
    platform = body.get("platform")
    country_code = body.get("country_code")
    if not platform or not country_code:
        raise HTTPException(status_code=400, detail="platform and country_code required")

    account = await db.accounts.find_one({"platform": platform, "country_code": country_code, "status": "available"})
    if not account:
        raise HTTPException(status_code=404, detail="No stock available for this selection")

    price = float(account["price_inr"])
    if user.get("wallet_inr", 0) < price:
        raise HTTPException(status_code=402, detail="Insufficient wallet balance. Please add funds.")

    # Atomically claim the account
    claim = await db.accounts.update_one(
        {"_id": account["_id"], "status": "available"}, {"$set": {"status": "sold", "sold_at": now_iso()}}
    )
    if claim.modified_count == 0:
        raise HTTPException(status_code=409, detail="Account just got sold. Try again.")

    # Deduct wallet
    await db.users.update_one({"_id": user["_id"]}, {"$inc": {"wallet_inr": -price}})
    await db.transactions.insert_one({
        "_id": str(uuid.uuid4()),
        "user_id": user["_id"],
        "amount_inr": -price,
        "type": "debit",
        "description": f"Purchase {platform} account ({account['country_name']})",
        "created_at": now_iso(),
    })

    is_instant = platform == "telegram"
    order_id = str(uuid.uuid4())
    order = {
        "_id": order_id,
        "user_id": user["_id"],
        "user_email": user["email"],
        "account_id": account["_id"],
        "platform": platform,
        "country_code": country_code,
        "country_name": account["country_name"],
        "price_inr": price,
        "method": "instant" if is_instant else "manual",
        "status": "awaiting_otp" if is_instant else "manual_pending",
        "phone_number": account.get("phone_number", ""),
        "login_data": account.get("login_data", "") if not is_instant else account.get("phone_number", ""),
        "session_string": account.get("session_string", "") if is_instant else "",
        "two_fa_password": account.get("two_fa_password", ""),
        "otp_code": None,
        "created_at": now_iso(),
        "delivered_at": now_iso() if is_instant else None,
    }
    await db.orders.insert_one(order)
    return {"order": _order_public(order)}


def _order_public(o: dict) -> dict:
    # Hide manual credentials until the admin marks the order delivered.
    login_data = o.get("login_data")
    two_fa = o.get("two_fa_password")
    if o.get("method") == "manual" and o.get("status") != "delivered":
        login_data = None
        two_fa = None
    return {
        "id": o["_id"],
        "platform": o["platform"],
        "country_name": o.get("country_name"),
        "country_code": o.get("country_code"),
        "price_inr": o.get("price_inr"),
        "method": o.get("method"),
        "status": o.get("status"),
        "phone_number": o.get("phone_number"),
        "login_data": login_data,
        "two_fa_password": two_fa,
        "otp_code": o.get("otp_code"),
        "user_email": o.get("user_email"),
        "created_at": o.get("created_at"),
        "delivered_at": o.get("delivered_at"),
    }


@api.get("/orders")
async def my_orders(user: dict = Depends(get_current_user)):
    rows = await db.orders.find({"user_id": user["_id"]}).sort("created_at", -1).to_list(500)
    return {"orders": [_order_public(o) for o in rows]}


@api.post("/orders/{order_id}/otp")
async def get_order_otp(order_id: str, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"_id": order_id, "user_id": user["_id"]})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["platform"] != "telegram":
        raise HTTPException(status_code=400, detail="OTP fetch is only for Telegram accounts")
    result, err = await fetch_login_code(order.get("session_string", ""))
    if err:
        # Return 200 with a structured error so the message reaches the client
        # (5xx responses get masked by the ingress with a generic gateway page).
        return {"success": False, "error": err}
    await db.orders.update_one(
        {"_id": order_id}, {"$set": {"otp_code": result["code"], "status": "delivered"}}
    )
    return {"success": True, "otp_code": result["code"], "message": result.get("message")}


# ----------------------------------------------------------------------------
# Wallet / funds info
# ----------------------------------------------------------------------------
@api.get("/wallet/transactions")
async def wallet_transactions(user: dict = Depends(get_current_user)):
    rows = await db.transactions.find({"user_id": user["_id"]}).sort("created_at", -1).to_list(200)
    return {"transactions": [{
        "id": t["_id"], "amount_inr": t["amount_inr"], "type": t["type"],
        "description": t["description"], "created_at": t["created_at"],
    } for t in rows]}


@api.get("/settings/public")
async def public_settings():
    s = await get_settings()
    return {"admin_contact": s.get("admin_contact"), "usd_inr_rate": s.get("usd_inr_rate", 83.0)}


# ----------------------------------------------------------------------------
# Admin routes
# ----------------------------------------------------------------------------
@api.get("/admin/stats")
async def admin_stats(admin: dict = Depends(get_admin_user)):
    total_users = await db.users.count_documents({})
    total_orders = await db.orders.count_documents({})
    available = await db.accounts.count_documents({"status": "available"})
    sold = await db.accounts.count_documents({"status": "sold"})
    pending = await db.orders.count_documents({"status": "manual_pending"})
    rev_rows = await db.orders.aggregate([{"$group": {"_id": None, "rev": {"$sum": "$price_inr"}}}]).to_list(1)
    revenue = rev_rows[0]["rev"] if rev_rows else 0
    by_platform = await db.accounts.aggregate([
        {"$match": {"status": "available"}},
        {"$group": {"_id": "$platform", "count": {"$sum": 1}}},
    ]).to_list(10)
    return {
        "total_users": total_users,
        "total_orders": total_orders,
        "available_accounts": available,
        "sold_accounts": sold,
        "pending_manual": pending,
        "revenue_inr": round(revenue, 2),
        "by_platform": {r["_id"]: r["count"] for r in by_platform},
    }


@api.get("/admin/accounts")
async def admin_list_accounts(admin: dict = Depends(get_admin_user)):
    rows = await db.accounts.find({}).sort("created_at", -1).to_list(2000)
    return {"accounts": [{
        "id": a["_id"], "platform": a["platform"], "country_code": a["country_code"],
        "country_name": a["country_name"], "price_inr": a["price_inr"], "status": a["status"],
        "phone_number": a.get("phone_number", ""), "has_session": bool(a.get("session_string")),
        "has_2fa": bool(a.get("two_fa_password")),
        "created_at": a.get("created_at"),
    } for a in rows]}


@api.post("/admin/accounts")
async def admin_add_account(body: AccountIn, admin: dict = Depends(get_admin_user)):
    if body.platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail="Invalid platform")
    aid = str(uuid.uuid4())
    doc = {
        "_id": aid,
        "platform": body.platform,
        "country_code": body.country_code.upper(),
        "country_name": body.country_name,
        "price_inr": float(body.price_inr),
        "phone_number": body.phone_number or "",
        "login_data": body.login_data or "",
        "session_string": body.session_string or "",
        "two_fa_password": body.two_fa_password or "",
        "description": body.description or "",
        "status": "available",
        "created_at": now_iso(),
    }
    await db.accounts.insert_one(doc)
    return {"id": aid, "ok": True}


@api.delete("/admin/accounts/{account_id}")
async def admin_delete_account(account_id: str, admin: dict = Depends(get_admin_user)):
    res = await db.accounts.delete_one({"_id": account_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"ok": True}


@api.get("/admin/users")
async def admin_list_users(admin: dict = Depends(get_admin_user)):
    rows = await db.users.find({}).sort("created_at", -1).to_list(2000)
    return {"users": [public_user(u) for u in rows]}


@api.post("/admin/add-funds")
async def admin_add_funds(body: AddFundsIn, admin: dict = Depends(get_admin_user)):
    target = await db.users.find_one({"_id": body.user_id})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    await db.users.update_one({"_id": body.user_id}, {"$inc": {"wallet_inr": body.amount_inr}})
    await db.transactions.insert_one({
        "_id": str(uuid.uuid4()),
        "user_id": body.user_id,
        "amount_inr": body.amount_inr,
        "type": "credit",
        "description": body.note or f"Funds added by admin",
        "created_at": now_iso(),
    })
    updated = await db.users.find_one({"_id": body.user_id})
    return {"user": public_user(updated)}


@api.post("/admin/users/{user_id}/ban")
async def admin_ban_user(user_id: str, body: dict, admin: dict = Depends(get_admin_user)):
    banned = bool(body.get("banned", True))
    await db.users.update_one({"_id": user_id}, {"$set": {"banned": banned}})
    return {"ok": True, "banned": banned}


@api.post("/admin/users/{user_id}/role")
async def admin_set_role(user_id: str, body: dict, admin: dict = Depends(get_admin_user)):
    role = body.get("role", "user")
    if role not in ("admin", "user"):
        raise HTTPException(status_code=400, detail="Invalid role")
    target = await db.users.find_one({"_id": user_id})
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if role == "user" and target.get("role") == "admin":
        admin_count = await db.users.count_documents({"role": "admin"})
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="Cannot demote the last remaining admin")
    await db.users.update_one({"_id": user_id}, {"$set": {"role": role}})
    # keep settings admin_emails in sync
    if role == "admin":
        await db.settings.update_one({"_id": "global"}, {"$addToSet": {"admin_emails": target["email"]}})
    else:
        await db.settings.update_one({"_id": "global"}, {"$pull": {"admin_emails": target["email"]}})
    return {"ok": True, "role": role}


@api.get("/admin/orders")
async def admin_list_orders(admin: dict = Depends(get_admin_user)):
    rows = await db.orders.find({}).sort("created_at", -1).to_list(2000)
    return {"orders": [_order_public(o) for o in rows]}


@api.post("/admin/orders/{order_id}/deliver")
async def admin_deliver_order(order_id: str, body: dict, admin: dict = Depends(get_admin_user)):
    login_data = body.get("login_data")
    update = {"status": "delivered", "delivered_at": now_iso()}
    if login_data:
        update["login_data"] = login_data
    res = await db.orders.update_one({"_id": order_id}, {"$set": update})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"ok": True}


@api.get("/admin/settings")
async def admin_get_settings(admin: dict = Depends(get_admin_user)):
    s = await get_settings()
    return {"admin_contact": s.get("admin_contact"), "usd_inr_rate": s.get("usd_inr_rate"), "admin_emails": s.get("admin_emails", [])}


@api.put("/admin/settings")
async def admin_update_settings(body: SettingsIn, admin: dict = Depends(get_admin_user)):
    update = {}
    if body.admin_contact is not None:
        update["admin_contact"] = body.admin_contact
    if body.usd_inr_rate is not None:
        update["usd_inr_rate"] = body.usd_inr_rate
    if body.admin_emails is not None:
        update["admin_emails"] = [e.lower().strip() for e in body.admin_emails if e.strip()]
    await db.settings.update_one({"_id": "global"}, {"$set": update}, upsert=True)
    # promote any newly-listed admin emails
    if body.admin_emails is not None:
        await db.users.update_many({"email": {"$in": update["admin_emails"]}}, {"$set": {"role": "admin"}})
    return await admin_get_settings(admin)


@api.get("/")
async def root():
    return {"message": "VAULT Store API", "status": "online"}


app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await db.users.create_index("email", unique=True)
    await db.accounts.create_index([("platform", 1), ("country_code", 1), ("status", 1)])
    await get_settings()
    admin_accounts = [
        (os.environ.get("ADMIN_EMAIL", "admin@vaultstore.com"), os.environ.get("ADMIN_PASSWORD", "admin123"), "Vault Admin"),
    ]
    if os.environ.get("ADMIN2_EMAIL"):
        admin_accounts.append((os.environ["ADMIN2_EMAIL"], os.environ.get("ADMIN2_PASSWORD", "admin123"), "Raj Thakur"))

    for email, password, name in admin_accounts:
        email = email.lower()
        existing = await db.users.find_one({"email": email})
        if existing is None:
            await db.users.insert_one({
                "_id": str(uuid.uuid4()),
                "email": email,
                "name": name,
                "password_hash": hash_password(password),
                "role": "admin",
                "wallet_inr": 0.0,
                "bot_code": str(random.randint(100000, 999999)),
                "telegram_chat_id": None,
                "banned": False,
                "created_at": now_iso(),
            })
            logger.info("Seeded admin user %s", email)
        else:
            updates = {"role": "admin"}
            if not verify_password(password, existing["password_hash"]):
                updates["password_hash"] = hash_password(password)
            await db.users.update_one({"email": email}, {"$set": updates})
        await db.settings.update_one({"_id": "global"}, {"$addToSet": {"admin_emails": email}})


@app.on_event("shutdown")
async def shutdown():
    client.close()
