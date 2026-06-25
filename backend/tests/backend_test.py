"""VAULT Store backend regression tests.

Covers: auth (register/login/me), stock browse, purchase flow (telegram+manual),
orders, wallet transactions, public settings, and admin endpoints (stats,
accounts CRUD, users, add-funds, ban, orders, deliver, settings, RBAC).

Telegram OTP fetch on demo session is expected to return 502 (per problem
statement) — asserted as PASS-with-note.
"""
import os
import time
import uuid
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://otp-account-hub.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@vaultstore.com"
ADMIN_PASSWORD = "VaultAdmin@2026"
ADMIN2_EMAIL = "rajthakursonu17@gmail.com"
ADMIN2_PASSWORD = "thakur8888"
BUYER_EMAIL = "buyer@test.com"
BUYER_PASSWORD = "Buyer@123"


# ---------------- Fixtures ----------------
@pytest.fixture(scope="session")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
    assert r.status_code == 200, f"Admin login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="session")
def buyer_token():
    # Try to login; if not exists, register
    r = requests.post(f"{API}/auth/login", json={"email": BUYER_EMAIL, "password": BUYER_PASSWORD}, timeout=15)
    if r.status_code != 200:
        rr = requests.post(f"{API}/auth/register", json={"name": "Buyer", "email": BUYER_EMAIL, "password": BUYER_PASSWORD}, timeout=15)
        assert rr.status_code == 200, rr.text
        return rr.json()["token"]
    return r.json()["token"]


@pytest.fixture(scope="session")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture(scope="session")
def buyer_headers(buyer_token):
    return {"Authorization": f"Bearer {buyer_token}"}


@pytest.fixture(scope="session")
def buyer_id(buyer_headers):
    r = requests.get(f"{API}/auth/me", headers=buyer_headers, timeout=15)
    assert r.status_code == 200
    return r.json()["id"]


@pytest.fixture(scope="session", autouse=True)
def ensure_buyer_funds(admin_headers, buyer_id):
    """Ensure buyer has >= 5000 INR."""
    # Top up buyer with 10000 to make sure purchases work
    requests.post(f"{API}/admin/add-funds", headers=admin_headers,
                  json={"user_id": buyer_id, "amount_inr": 10000, "note": "TEST_topup"}, timeout=15)


@pytest.fixture(scope="session")
def seed_stock(admin_headers):
    """Add a telegram + instagram account for purchase tests."""
    ids = {}
    tg = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
        "platform": "telegram", "country_code": "TT", "country_name": "TestLand",
        "price_inr": 100.0, "phone_number": "+10000000001",
        "session_string": "DEMO_SESSION_INVALID", "description": "TEST_tg"
    }, timeout=15)
    assert tg.status_code == 200, tg.text
    ids["tg"] = tg.json()["id"]

    ig = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
        "platform": "instagram", "country_code": "TT", "country_name": "TestLand",
        "price_inr": 50.0, "login_data": "user:pass", "description": "TEST_ig"
    }, timeout=15)
    assert ig.status_code == 200, ig.text
    ids["ig"] = ig.json()["id"]
    yield ids
    # cleanup
    for aid in ids.values():
        requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)


# ---------------- Auth ----------------
class TestAuth:
    def test_root_ok(self):
        r = requests.get(f"{API}/", timeout=10)
        assert r.status_code == 200
        assert r.json().get("status") == "online"

    def test_register_new_user(self):
        email = f"test_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{API}/auth/register", json={"name": "TestU", "email": email, "password": "Pass@123"}, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "token" in data and len(data["token"]) > 10
        assert data["user"]["email"] == email.lower()
        assert data["user"]["role"] == "user"
        assert data["user"]["bot_code"] and len(data["user"]["bot_code"]) == 6

    def test_register_duplicate(self):
        r = requests.post(f"{API}/auth/register", json={"name": "X", "email": BUYER_EMAIL, "password": "x"}, timeout=15)
        assert r.status_code == 400

    def test_login_buyer(self):
        r = requests.post(f"{API}/auth/login", json={"email": BUYER_EMAIL, "password": BUYER_PASSWORD}, timeout=15)
        assert r.status_code == 200
        u = r.json()["user"]
        assert u["email"] == BUYER_EMAIL
        assert u["role"] == "user"

    def test_login_admin(self):
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=15)
        assert r.status_code == 200
        assert r.json()["user"]["role"] == "admin"

    def test_login_wrong_password(self):
        r = requests.post(f"{API}/auth/login", json={"email": BUYER_EMAIL, "password": "wrong"}, timeout=15)
        assert r.status_code == 401

    def test_me_requires_auth(self):
        r = requests.get(f"{API}/auth/me", timeout=10)
        assert r.status_code == 401

    def test_me_with_token(self, buyer_headers):
        r = requests.get(f"{API}/auth/me", headers=buyer_headers, timeout=10)
        assert r.status_code == 200
        body = r.json()
        assert body["email"] == BUYER_EMAIL
        assert "wallet_inr" in body and "bot_code" in body


# ---------------- Stock ----------------
class TestStock:
    def test_browse_stock_open(self, seed_stock):
        r = requests.get(f"{API}/stock", timeout=15)
        assert r.status_code == 200
        body = r.json()
        assert "items" in body and "usd_inr_rate" in body
        assert any(it["platform"] == "telegram" for it in body["items"])

    def test_browse_stock_filter_platform(self, seed_stock):
        r = requests.get(f"{API}/stock?platform=instagram", timeout=15)
        assert r.status_code == 200
        for it in r.json()["items"]:
            assert it["platform"] == "instagram"
            assert it["method"] == "manual"

    def test_settings_public(self):
        r = requests.get(f"{API}/settings/public", timeout=10)
        assert r.status_code == 200
        body = r.json()
        assert body.get("admin_contact")
        assert body.get("usd_inr_rate", 0) > 0


# ---------------- Purchase ----------------
class TestPurchase:
    def test_purchase_requires_auth(self):
        r = requests.post(f"{API}/purchase", json={"platform": "telegram", "country_code": "TT"}, timeout=15)
        assert r.status_code == 401

    def test_purchase_telegram_instant(self, buyer_headers, seed_stock):
        r = requests.post(f"{API}/purchase", headers=buyer_headers,
                          json={"platform": "telegram", "country_code": "TT"}, timeout=15)
        assert r.status_code == 200, r.text
        order = r.json()["order"]
        assert order["platform"] == "telegram"
        assert order["method"] == "instant"
        assert order["status"] == "awaiting_otp"
        assert order["phone_number"]
        # Save order id for OTP test
        TestPurchase.tg_order_id = order["id"]

    def test_telegram_otp_fetch_returns_200_structured_error_on_demo(self, buyer_headers):
        # New contract: 200 + {success:false, error:...} so the error survives the ingress
        oid = getattr(TestPurchase, "tg_order_id", None)
        assert oid, "Previous telegram purchase test must run first"
        r = requests.post(f"{API}/orders/{oid}/otp", headers=buyer_headers, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("success") is False
        assert isinstance(body.get("error"), str) and body["error"]

    def test_purchase_instagram_manual_hides_credentials(self, buyer_headers, seed_stock):
        r = requests.post(f"{API}/purchase", headers=buyer_headers,
                          json={"platform": "instagram", "country_code": "TT"}, timeout=15)
        assert r.status_code == 200, r.text
        order = r.json()["order"]
        assert order["method"] == "manual"
        assert order["status"] == "manual_pending"
        assert order["login_data"] is None, "Manual credentials must NOT be exposed before delivery"
        TestPurchase.manual_order_id = order["id"]

    def test_purchase_no_stock(self, buyer_headers):
        r = requests.post(f"{API}/purchase", headers=buyer_headers,
                          json={"platform": "facebook", "country_code": "ZZ"}, timeout=15)
        assert r.status_code == 404

    def test_purchase_missing_fields(self, buyer_headers):
        r = requests.post(f"{API}/purchase", headers=buyer_headers, json={}, timeout=15)
        assert r.status_code == 400

    def test_purchase_insufficient_balance(self, admin_headers):
        # Create a fresh user with no funds and try to buy
        email = f"TEST_poor_{uuid.uuid4().hex[:6]}@example.com"
        reg = requests.post(f"{API}/auth/register", json={"name": "Poor", "email": email, "password": "Pass@123"}, timeout=15)
        assert reg.status_code == 200
        tok = reg.json()["token"]
        # Add a fresh account for them to try (any platform)
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "whatsapp", "country_code": "ZQ", "country_name": "Zenland",
            "price_inr": 999999.0, "login_data": "x", "description": "TEST_expensive"
        }, timeout=15)
        aid = a.json()["id"]
        try:
            r = requests.post(f"{API}/purchase", headers={"Authorization": f"Bearer {tok}"},
                              json={"platform": "whatsapp", "country_code": "ZQ"}, timeout=15)
            assert r.status_code == 402
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)


# ---------------- Orders / Wallet ----------------
class TestOrdersWallet:
    def test_my_orders(self, buyer_headers):
        r = requests.get(f"{API}/orders", headers=buyer_headers, timeout=15)
        assert r.status_code == 200
        orders = r.json()["orders"]
        assert isinstance(orders, list)
        # The earlier purchases should be present
        assert len(orders) >= 1

    def test_wallet_transactions(self, buyer_headers):
        r = requests.get(f"{API}/wallet/transactions", headers=buyer_headers, timeout=15)
        assert r.status_code == 200
        tx = r.json()["transactions"]
        assert isinstance(tx, list)
        # should contain at least a debit
        assert any(t["type"] == "debit" for t in tx)


# ---------------- Admin RBAC ----------------
class TestAdminRBAC:
    def test_non_admin_cannot_access(self, buyer_headers):
        for ep in ["/admin/stats", "/admin/accounts", "/admin/users", "/admin/orders", "/admin/settings"]:
            r = requests.get(f"{API}{ep}", headers=buyer_headers, timeout=10)
            assert r.status_code == 403, f"{ep} did not return 403 for non-admin"

    def test_no_auth_admin_endpoints(self):
        r = requests.get(f"{API}/admin/stats", timeout=10)
        assert r.status_code == 401


# ---------------- Admin Endpoints ----------------
class TestAdmin:
    def test_stats(self, admin_headers):
        r = requests.get(f"{API}/admin/stats", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        body = r.json()
        for k in ["total_users", "total_orders", "available_accounts", "sold_accounts", "revenue_inr", "by_platform"]:
            assert k in body

    def test_list_accounts(self, admin_headers, seed_stock):
        r = requests.get(f"{API}/admin/accounts", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json()["accounts"], list)

    def test_add_and_delete_account(self, admin_headers):
        r = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "facebook", "country_code": "FB", "country_name": "FBLand",
            "price_inr": 25.0, "login_data": "x:y", "description": "TEST_fb"
        }, timeout=15)
        assert r.status_code == 200
        aid = r.json()["id"]
        d = requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)
        assert d.status_code == 200
        # second delete -> 404
        d2 = requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)
        assert d2.status_code == 404

    def test_invalid_platform_rejected(self, admin_headers):
        r = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "snapchat", "country_code": "XX", "country_name": "X",
            "price_inr": 10.0
        }, timeout=15)
        assert r.status_code == 400

    def test_list_users_and_add_funds(self, admin_headers, buyer_id):
        r = requests.get(f"{API}/admin/users", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        before = next(u for u in r.json()["users"] if u["id"] == buyer_id)
        before_bal = before["wallet_inr"]
        f = requests.post(f"{API}/admin/add-funds", headers=admin_headers,
                         json={"user_id": buyer_id, "amount_inr": 123.45, "note": "TEST_addfunds"}, timeout=15)
        assert f.status_code == 200
        new_bal = f.json()["user"]["wallet_inr"]
        assert round(new_bal - before_bal, 2) == 123.45

    def test_ban_unban_user(self, admin_headers, buyer_id):
        r = requests.post(f"{API}/admin/users/{buyer_id}/ban", headers=admin_headers, json={"banned": True}, timeout=10)
        assert r.status_code == 200 and r.json()["banned"] is True
        # unban
        r2 = requests.post(f"{API}/admin/users/{buyer_id}/ban", headers=admin_headers, json={"banned": False}, timeout=10)
        assert r2.status_code == 200 and r2.json()["banned"] is False

    def test_list_orders_and_deliver(self, admin_headers, buyer_headers, seed_stock):
        # create a fresh manual order
        # need to add a fresh manual account because seed_stock may be consumed
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "whatsapp", "country_code": "WA", "country_name": "WaLand",
            "price_inr": 10.0, "login_data": "user:pass", "description": "TEST_wa"
        }, timeout=15)
        aid = a.json()["id"]
        p = requests.post(f"{API}/purchase", headers=buyer_headers, json={"platform": "whatsapp", "country_code": "WA"}, timeout=15)
        assert p.status_code == 200
        oid = p.json()["order"]["id"]
        assert p.json()["order"]["login_data"] is None  # hidden pre-delivery

        # list
        lo = requests.get(f"{API}/admin/orders", headers=admin_headers, timeout=15)
        assert lo.status_code == 200
        assert any(o["id"] == oid for o in lo.json()["orders"])

        # deliver
        dlv = requests.post(f"{API}/admin/orders/{oid}/deliver", headers=admin_headers,
                            json={"login_data": "delivered:creds"}, timeout=15)
        assert dlv.status_code == 200

        # buyer should now see credentials
        mo = requests.get(f"{API}/orders", headers=buyer_headers, timeout=15)
        order = next(o for o in mo.json()["orders"] if o["id"] == oid)
        assert order["status"] == "delivered"
        assert order["login_data"] == "delivered:creds"

    def test_settings_get_and_update(self, admin_headers):
        g = requests.get(f"{API}/admin/settings", headers=admin_headers, timeout=10)
        assert g.status_code == 200
        original = g.json()
        u = requests.put(f"{API}/admin/settings", headers=admin_headers, json={
            "admin_contact": "@VAULT_Store_admi",
            "usd_inr_rate": 84.5,
            "admin_emails": original.get("admin_emails", [ADMIN_EMAIL]),
        }, timeout=15)
        assert u.status_code == 200
        assert u.json()["usd_inr_rate"] == 84.5
        # restore original
        requests.put(f"{API}/admin/settings", headers=admin_headers, json={
            "usd_inr_rate": original.get("usd_inr_rate", 83.0),
        }, timeout=10)


# ---------------- New: Second Admin + Role Toggle ----------------
class TestAdmin2AndRoleToggle:
    def test_admin2_login_is_admin(self):
        """Second seeded admin (owner) must log in and have role 'admin'."""
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN2_EMAIL, "password": ADMIN2_PASSWORD}, timeout=15)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["user"]["role"] == "admin"
        assert body["user"]["email"] == ADMIN2_EMAIL.lower()
        # store for next test
        TestAdmin2AndRoleToggle.admin2_token = body["token"]

    def test_admin2_can_access_admin_endpoints(self):
        tok = getattr(TestAdmin2AndRoleToggle, "admin2_token", None)
        assert tok, "admin2 login must have run"
        r = requests.get(f"{API}/admin/stats", headers={"Authorization": f"Bearer {tok}"}, timeout=10)
        assert r.status_code == 200

    def test_non_admin_cannot_call_role_endpoint(self, buyer_headers, buyer_id):
        """RBAC: regular user must NOT be able to promote anyone."""
        r = requests.post(f"{API}/admin/users/{buyer_id}/role",
                          headers=buyer_headers, json={"role": "admin"}, timeout=10)
        assert r.status_code == 403, r.text

    def test_role_endpoint_requires_auth(self, buyer_id):
        r = requests.post(f"{API}/admin/users/{buyer_id}/role", json={"role": "admin"}, timeout=10)
        assert r.status_code == 401

    def test_promote_and_demote_buyer(self, admin_headers, buyer_id):
        """Admin can promote buyer to admin, then demote back to user.
        Validate: settings.admin_emails sync + actual role change in /admin/users."""
        try:
            # Promote
            r = requests.post(f"{API}/admin/users/{buyer_id}/role",
                              headers=admin_headers, json={"role": "admin"}, timeout=10)
            assert r.status_code == 200, r.text
            assert r.json()["role"] == "admin"

            # Verify via GET /admin/users
            lst = requests.get(f"{API}/admin/users", headers=admin_headers, timeout=10)
            buyer = next(u for u in lst.json()["users"] if u["id"] == buyer_id)
            assert buyer["role"] == "admin"

            # Verify admin_emails synced
            s = requests.get(f"{API}/admin/settings", headers=admin_headers, timeout=10)
            assert BUYER_EMAIL.lower() in [e.lower() for e in s.json().get("admin_emails", [])]

            # Buyer's own /auth/me reflects new role (need fresh login since JWT only has email/sub)
            bl = requests.post(f"{API}/auth/login", json={"email": BUYER_EMAIL, "password": BUYER_PASSWORD}, timeout=10)
            assert bl.status_code == 200
            assert bl.json()["user"]["role"] == "admin"

        finally:
            # ALWAYS demote back to user so other tests / next runs stay sane
            d = requests.post(f"{API}/admin/users/{buyer_id}/role",
                              headers=admin_headers, json={"role": "user"}, timeout=10)
            assert d.status_code == 200
            assert d.json()["role"] == "user"

            lst = requests.get(f"{API}/admin/users", headers=admin_headers, timeout=10)
            buyer = next(u for u in lst.json()["users"] if u["id"] == buyer_id)
            assert buyer["role"] == "user"

            # admin_emails should no longer contain buyer
            s = requests.get(f"{API}/admin/settings", headers=admin_headers, timeout=10)
            assert BUYER_EMAIL.lower() not in [e.lower() for e in s.json().get("admin_emails", [])]

    def test_role_invalid_value_rejected(self, admin_headers, buyer_id):
        r = requests.post(f"{API}/admin/users/{buyer_id}/role",
                          headers=admin_headers, json={"role": "superuser"}, timeout=10)
        assert r.status_code == 400

    def test_role_unknown_user_404(self, admin_headers):
        r = requests.post(f"{API}/admin/users/no-such-id/role",
                          headers=admin_headers, json={"role": "user"}, timeout=10)
        assert r.status_code == 404


# ---------------- New: OTP graceful failure + 2FA password ----------------
class TestOTPGracefulAndTwoFA:
    """Iteration 3 — bug fix + new 2FA feature.

    1) OTP fetch must NOT 500 or surface 'unpack requires a buffer' for bad
       session strings (both random garbage AND a Telethon-looking short string).
       Must return graceful 502 with readable detail.
    2) Admin can store two_fa_password on a stock account → has_2fa=true.
    3) Buying telegram exposes two_fa_password on order; manual hides until
       delivered, then exposed.
    """

    def test_invalid_session_returns_graceful_200_not_500(self, admin_headers, buyer_headers):
        # Admin adds a telegram stock with totally garbage session string
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "telegram", "country_code": "Z1", "country_name": "BadLand1",
            "price_inr": 1.0, "phone_number": "+99900000001",
            "session_string": "NotARealSession123",
            "two_fa_password": "MyCloudPass99",
            "description": "TEST_otp_invalid",
        }, timeout=15)
        assert a.status_code == 200, a.text
        aid = a.json()["id"]
        try:
            p = requests.post(f"{API}/purchase", headers=buyer_headers,
                              json={"platform": "telegram", "country_code": "Z1"}, timeout=20)
            assert p.status_code == 200, p.text
            order = p.json()["order"]
            oid = order["id"]
            assert order["status"] == "awaiting_otp"
            # The order MUST include two_fa_password (instant telegram exposes it immediately)
            assert order.get("two_fa_password") == "MyCloudPass99", (
                f"two_fa_password missing on telegram order: {order}"
            )

            # Hit OTP fetch — NEW CONTRACT: HTTP 200 + {success:false, error:...}
            # This survives the Cloudflare ingress (5xx would be masked).
            for _ in range(2):  # repeat to confirm backend stays healthy
                r = requests.post(f"{API}/orders/{oid}/otp", headers=buyer_headers, timeout=45)
                assert r.status_code == 200, f"expected 200, got {r.status_code}: {r.text[:200]}"
                # Body MUST be valid JSON (not a Cloudflare HTML page)
                ctype = r.headers.get("content-type", "")
                assert "application/json" in ctype, f"non-JSON response (ingress page?): {ctype} body={r.text[:200]}"
                body = r.json()
                assert body.get("success") is False, f"expected success=false, got {body}"
                error = body.get("error") or ""
                assert isinstance(error, str) and error, "error must be non-empty string"
                # Must NOT leak the pyrogram unpack crash internals
                lower = error.lower()
                for bad in ("unpack", "buffer", "bytes"):
                    assert bad not in lower, (
                        f"Internal exception text leaked ({bad!r}) into response: {error}"
                    )
                # Should be the clean fix-message
                assert error == "Could not open this session (invalid or expired session string).", (
                    f"expected clean fix message, got: {error}"
                )

            # Health check: API still responsive
            h = requests.get(f"{API}/", timeout=10)
            assert h.status_code == 200
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)

    def test_telethon_short_session_returns_graceful_200(self, admin_headers, buyer_headers):
        # Telethon-looking but truncated/invalid string (no panic, graceful 200+success:false)
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "telegram", "country_code": "Z2", "country_name": "BadLand2",
            "price_inr": 1.0, "phone_number": "+99900000002",
            "session_string": "1BVtsOHIBu_shortinvalid",
            "description": "TEST_otp_telethon_short",
        }, timeout=15)
        assert a.status_code == 200, a.text
        aid = a.json()["id"]
        try:
            p = requests.post(f"{API}/purchase", headers=buyer_headers,
                              json={"platform": "telegram", "country_code": "Z2"}, timeout=20)
            assert p.status_code == 200, p.text
            oid = p.json()["order"]["id"]
            r = requests.post(f"{API}/orders/{oid}/otp", headers=buyer_headers, timeout=45)
            assert r.status_code == 200, f"expected 200, got {r.status_code}: {r.text[:200]}"
            assert "application/json" in r.headers.get("content-type", "")
            body = r.json()
            assert body.get("success") is False
            error = body.get("error") or ""
            lower = error.lower()
            for bad in ("unpack", "buffer", "bytes"):
                assert bad not in lower, f"Internal exception text leaked ({bad!r}): {error}"
            assert error == "Could not open this session (invalid or expired session string).", (
                f"expected clean fix message, got: {error}"
            )
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)

    def test_admin_list_accounts_returns_has_2fa_flag(self, admin_headers):
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "telegram", "country_code": "Z3", "country_name": "TwoFAland",
            "price_inr": 1.0, "phone_number": "+99900000003",
            "session_string": "fake_session_for_2fa_flag_test",
            "two_fa_password": "MyCloudPass99",
            "description": "TEST_2fa_flag",
        }, timeout=15)
        assert a.status_code == 200, a.text
        aid = a.json()["id"]
        try:
            lst = requests.get(f"{API}/admin/accounts", headers=admin_headers, timeout=15)
            assert lst.status_code == 200
            row = next((x for x in lst.json()["accounts"] if x["id"] == aid), None)
            assert row is not None
            assert row["has_2fa"] is True, f"has_2fa expected True, got: {row}"
            assert row["has_session"] is True
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)

    def test_account_without_2fa_returns_has_2fa_false(self, admin_headers):
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "telegram", "country_code": "Z4", "country_name": "No2FA",
            "price_inr": 1.0, "phone_number": "+99900000004",
            "session_string": "fake_session_no_2fa",
            "description": "TEST_no_2fa",
        }, timeout=15)
        aid = a.json()["id"]
        try:
            lst = requests.get(f"{API}/admin/accounts", headers=admin_headers, timeout=15)
            row = next(x for x in lst.json()["accounts"] if x["id"] == aid)
            assert row["has_2fa"] is False
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)

    def test_manual_purchase_hides_two_fa_until_delivered(self, admin_headers, buyer_headers):
        # Manual platform with a 2FA value set — must be HIDDEN pre-delivery
        a = requests.post(f"{API}/admin/accounts", headers=admin_headers, json={
            "platform": "instagram", "country_code": "Z5", "country_name": "ManualTwoFA",
            "price_inr": 1.0, "login_data": "user:secret",
            "two_fa_password": "ShouldStayHidden",
            "description": "TEST_manual_2fa",
        }, timeout=15)
        assert a.status_code == 200
        aid = a.json()["id"]
        try:
            p = requests.post(f"{API}/purchase", headers=buyer_headers,
                              json={"platform": "instagram", "country_code": "Z5"}, timeout=15)
            assert p.status_code == 200
            order = p.json()["order"]
            oid = order["id"]
            assert order["method"] == "manual"
            assert order["status"] == "manual_pending"
            # Pre-delivery: both creds and 2FA hidden
            assert order.get("login_data") is None
            assert order.get("two_fa_password") is None, (
                f"manual two_fa_password leaked pre-delivery: {order}"
            )

            # Verify GET /orders also hides
            mo = requests.get(f"{API}/orders", headers=buyer_headers, timeout=15)
            o = next(x for x in mo.json()["orders"] if x["id"] == oid)
            assert o["two_fa_password"] is None
            assert o["login_data"] is None

            # Admin delivers
            dlv = requests.post(f"{API}/admin/orders/{oid}/deliver", headers=admin_headers,
                                json={"login_data": "user:secret"}, timeout=15)
            assert dlv.status_code == 200

            # Now buyer should see both
            mo2 = requests.get(f"{API}/orders", headers=buyer_headers, timeout=15)
            o2 = next(x for x in mo2.json()["orders"] if x["id"] == oid)
            assert o2["status"] == "delivered"
            assert o2["login_data"] == "user:secret"
            assert o2["two_fa_password"] == "ShouldStayHidden", (
                f"after delivery, two_fa expected 'ShouldStayHidden', got: {o2}"
            )
        finally:
            requests.delete(f"{API}/admin/accounts/{aid}", headers=admin_headers, timeout=15)

