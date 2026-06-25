import { useEffect, useState } from "react";
import Flag from "react-world-flags";
import { Navbar } from "../components/Navbar";
import api, { apiError } from "../lib/api";
import { PLATFORMS, PLATFORM_KEYS, fmtINR } from "../lib/platforms";
import { LayoutDashboard, Package, Users, ShoppingCart, Settings as SettingsIcon, Plus, Trash2, Ban, CheckCircle, Wallet, X, ShieldCheck } from "lucide-react";
import { toast } from "sonner";

const TABS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "stock", label: "Stock", icon: Package },
  { id: "users", label: "Users", icon: Users },
  { id: "orders", label: "Orders", icon: ShoppingCart },
  { id: "settings", label: "Settings", icon: SettingsIcon },
];

export default function Admin() {
  const [tab, setTab] = useState("dashboard");
  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500">// admin console</p>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold mb-6">Control Panel</h1>

        <div className="flex flex-wrap gap-2 mb-8 border-b border-border pb-4">
          {TABS.map((t) => (
            <button key={t.id} data-testid={`admin-tab-${t.id}`} onClick={() => setTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2 text-sm rounded-sm border transition-colors ${tab === t.id ? "border-primary text-primary bg-primary/10" : "border-border text-slate-400 hover:text-white"}`}>
              <t.icon className="w-4 h-4" /> {t.label}
            </button>
          ))}
        </div>

        {tab === "dashboard" && <DashboardTab />}
        {tab === "stock" && <StockTab />}
        {tab === "users" && <UsersTab />}
        {tab === "orders" && <OrdersTab />}
        {tab === "settings" && <SettingsTab />}
      </main>
    </div>
  );
}

function DashboardTab() {
  const [s, setS] = useState(null);
  useEffect(() => { api.get("/admin/stats").then(({ data }) => setS(data)); }, []);
  if (!s) return <p className="font-data text-primary cursor-blink">loading</p>;
  const cards = [
    { label: "Revenue", value: fmtINR(s.revenue_inr) },
    { label: "Total Users", value: s.total_users },
    { label: "Total Orders", value: s.total_orders },
    { label: "Available Stock", value: s.available_accounts },
    { label: "Sold Accounts", value: s.sold_accounts },
    { label: "Pending Manual", value: s.pending_manual },
  ];
  return (
    <div>
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        {cards.map((c) => (
          <div key={c.label} className="bg-card border border-border rounded-sm p-6">
            <p className="text-xs uppercase tracking-[0.15em] text-slate-500 mb-2">{c.label}</p>
            <p className="font-data text-3xl text-white" data-testid={`stat-${c.label.toLowerCase().replace(/\s/g,"-")}`}>{c.value}</p>
          </div>
        ))}
      </div>
      <div className="bg-card border border-border rounded-sm p-6">
        <p className="text-xs uppercase tracking-[0.15em] text-slate-500 mb-4">Stock by Platform</p>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {PLATFORM_KEYS.map((k) => {
            const Icon = PLATFORMS[k].icon;
            return (
              <div key={k} className="flex items-center gap-3">
                <Icon className="w-6 h-6" style={{ color: PLATFORMS[k].color }} />
                <div>
                  <p className="font-data text-xl text-white">{s.by_platform[k] || 0}</p>
                  <p className="text-xs text-slate-500">{PLATFORMS[k].label}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function StockTab() {
  const [accounts, setAccounts] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const load = () => api.get("/admin/accounts").then(({ data }) => setAccounts(data.accounts));
  useEffect(() => { load(); }, []);

  const del = async (id) => {
    if (!window.confirm("Delete this account?")) return;
    try { await api.delete(`/admin/accounts/${id}`); toast.success("Deleted"); load(); }
    catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div>
      <div className="flex justify-between items-center mb-4">
        <p className="font-data text-sm text-slate-500">{accounts.length} accounts</p>
        <button onClick={() => setShowForm(true)} data-testid="add-stock-btn" className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors text-sm">
          <Plus className="w-4 h-4" /> Add Stock
        </button>
      </div>
      <div className="bg-card border border-border rounded-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-xs uppercase tracking-wider text-slate-500 border-b border-border">
              <th className="text-left p-3">Platform</th><th className="text-left p-3">Country</th>
              <th className="text-left p-3">Price</th><th className="text-left p-3">Phone</th>
              <th className="text-left p-3">Session</th><th className="text-left p-3">Status</th><th className="p-3"></th>
            </tr>
          </thead>
          <tbody>
            {accounts.map((a) => (
              <tr key={a.id} className="border-b border-border last:border-0 hover:bg-slate-900" data-testid={`stock-row-${a.id}`}>
                <td className="p-3 font-data capitalize">{a.platform}</td>
                <td className="p-3"><span className="flex items-center gap-2"><span className="w-6 h-4 inline-block overflow-hidden"><Flag code={a.country_code} fallback={a.country_code} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></span>{a.country_name}</span></td>
                <td className="p-3 font-data">{fmtINR(a.price_inr)}</td>
                <td className="p-3 font-data text-slate-400">{a.phone_number || "—"}</td>
                <td className="p-3">{a.has_session ? <span className="text-primary text-xs">✓ stored</span> : <span className="text-slate-600 text-xs">—</span>}</td>
                <td className="p-3"><span className={`text-xs px-2 py-0.5 rounded-sm border ${a.status === "available" ? "text-primary border-primary/40" : "text-slate-500 border-slate-700"}`}>{a.status}</span></td>
                <td className="p-3 text-right"><button onClick={() => del(a.id)} data-testid={`delete-stock-${a.id}`} className="text-slate-500 hover:text-rose-400"><Trash2 className="w-4 h-4" /></button></td>
              </tr>
            ))}
            {accounts.length === 0 && <tr><td colSpan={7} className="p-8 text-center text-slate-500 font-data">No stock. Add some.</td></tr>}
          </tbody>
        </table>
      </div>
      {showForm && <StockForm onClose={() => setShowForm(false)} onSaved={() => { setShowForm(false); load(); }} />}
    </div>
  );
}

function StockForm({ onClose, onSaved }) {
  const [f, setF] = useState({ platform: "telegram", country_code: "", country_name: "", price_inr: "", phone_number: "", login_data: "", session_string: "", two_fa_password: "", description: "" });
  const [busy, setBusy] = useState(false);
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const isTg = f.platform === "telegram";

  const save = async () => {
    if (!f.country_code || !f.country_name || !f.price_inr) { toast.error("Fill country code, name and price"); return; }
    setBusy(true);
    try {
      await api.post("/admin/accounts", { ...f, price_inr: parseFloat(f.price_inr) });
      toast.success("Stock added");
      onSaved();
    } catch (e) { toast.error(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="w-full max-w-lg bg-slate-950 border border-border rounded-sm p-6 max-h-[90vh] overflow-y-auto" data-testid="stock-form">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-heading font-bold text-lg">Add Stock Account</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-xs uppercase tracking-wider text-slate-500 mb-1">Platform</label>
            <select value={f.platform} onChange={(e) => set("platform", e.target.value)} data-testid="form-platform" className="w-full px-3 py-2.5 bg-input border border-border rounded-sm font-data text-sm focus:border-primary outline-none">
              {PLATFORM_KEYS.map((k) => <option key={k} value={k}>{PLATFORMS[k].label} {PLATFORMS[k].method === "instant" ? "(Instant OTP)" : "(Manual)"}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Inp label="Country Code (ISO2)" value={f.country_code} onChange={(v) => set("country_code", v.toUpperCase())} testid="form-country-code" placeholder="US" />
            <Inp label="Country Name" value={f.country_name} onChange={(v) => set("country_name", v)} testid="form-country-name" placeholder="United States" />
          </div>
          <Inp label="Price (INR)" type="number" value={f.price_inr} onChange={(v) => set("price_inr", v)} testid="form-price" placeholder="499" />
          <Inp label={isTg ? "Account Phone Number (delivered to buyer)" : "Phone / Label (optional)"} value={f.phone_number} onChange={(v) => set("phone_number", v)} testid="form-phone" placeholder="+1 555 000 1111" />
          {isTg ? (
            <div>
              <label className="block text-xs uppercase tracking-wider text-slate-500 mb-1">Session String (Telethon or Pyrogram)</label>
              <textarea value={f.session_string} onChange={(e) => set("session_string", e.target.value)} data-testid="form-session" rows={3} placeholder="1ApWap... (Telethon) or BQ... (Pyrogram)" className="w-full px-3 py-2 bg-input border border-border rounded-sm font-data text-xs focus:border-primary outline-none" />
              <p className="text-xs text-slate-600 mt-1">Either format works — used to fetch the live login OTP for the buyer.</p>
            </div>
          ) : (
            <div>
              <label className="block text-xs uppercase tracking-wider text-slate-500 mb-1">Login Credentials (delivered on manual approval)</label>
              <textarea value={f.login_data} onChange={(e) => set("login_data", e.target.value)} data-testid="form-logindata" rows={3} placeholder="username: ... password: ..." className="w-full px-3 py-2 bg-input border border-border rounded-sm font-data text-xs focus:border-primary outline-none" />
            </div>
          )}
          <Inp label="2-Step Verification Password (optional)" value={f.two_fa_password} onChange={(v) => set("two_fa_password", v)} testid="form-2fa" placeholder="account cloud / 2FA password" />
          <button onClick={save} disabled={busy} data-testid="save-stock" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50">
            {busy ? "Saving…" : "Add to Inventory"}
          </button>
        </div>
      </div>
    </div>
  );
}

function UsersTab() {
  const [users, setUsers] = useState([]);
  const [fund, setFund] = useState(null);
  const load = () => api.get("/admin/users").then(({ data }) => setUsers(data.users));
  useEffect(() => { load(); }, []);

  const ban = async (u) => {
    try { await api.post(`/admin/users/${u.id}/ban`, { banned: !u.banned }); toast.success(u.banned ? "Unbanned" : "Banned"); load(); }
    catch (e) { toast.error(apiError(e)); }
  };

  const toggleRole = async (u) => {
    const role = u.role === "admin" ? "user" : "admin";
    if (!window.confirm(`Make ${u.email} ${role === "admin" ? "an ADMIN" : "a regular user"}?`)) return;
    try { await api.post(`/admin/users/${u.id}/role`, { role }); toast.success(`Now ${role}`); load(); }
    catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div>
      <div className="bg-card border border-border rounded-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-xs uppercase tracking-wider text-slate-500 border-b border-border">
            <th className="text-left p-3">Email</th><th className="text-left p-3">Name</th><th className="text-left p-3">Role</th>
            <th className="text-left p-3">Wallet</th><th className="text-left p-3">Status</th><th className="p-3"></th>
          </tr></thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-border last:border-0 hover:bg-slate-900" data-testid={`user-row-${u.id}`}>
                <td className="p-3 font-data">{u.email}</td>
                <td className="p-3">{u.name}</td>
                <td className="p-3"><span className={`text-xs px-2 py-0.5 rounded-sm border ${u.role === "admin" ? "text-primary border-primary/40" : "text-slate-400 border-slate-700"}`}>{u.role}</span></td>
                <td className="p-3 font-data">{fmtINR(u.wallet_inr)}</td>
                <td className="p-3">{u.banned ? <span className="text-rose-400 text-xs">banned</span> : <span className="text-primary text-xs">active</span>}</td>
                <td className="p-3 text-right whitespace-nowrap">
                  <button onClick={() => setFund(u)} data-testid={`add-funds-${u.id}`} className="text-primary hover:text-orange-400 mr-3 inline-flex items-center gap-1 text-xs"><Wallet className="w-4 h-4" /> Funds</button>
                  <button onClick={() => toggleRole(u)} data-testid={`role-${u.id}`} className="text-slate-400 hover:text-primary mr-3 inline-flex items-center gap-1 text-xs"><ShieldCheck className="w-4 h-4" /> {u.role === "admin" ? "Demote" : "Make Admin"}</button>
                  <button onClick={() => ban(u)} data-testid={`ban-${u.id}`} className="text-slate-500 hover:text-rose-400"><Ban className="w-4 h-4" /></button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {fund && <FundModal user={fund} onClose={() => setFund(null)} onSaved={() => { setFund(null); load(); }} />}
    </div>
  );
}

function FundModal({ user, onClose, onSaved }) {
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    const amt = parseFloat(amount);
    if (!amt) { toast.error("Enter amount"); return; }
    setBusy(true);
    try { await api.post("/admin/add-funds", { user_id: user.id, amount_inr: amt, note }); toast.success("Funds updated"); onSaved(); }
    catch (e) { toast.error(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="w-full max-w-sm bg-slate-950 border border-border rounded-sm p-6" data-testid="fund-modal">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-heading font-bold text-lg">Add Funds</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>
        <p className="font-data text-sm text-slate-400 mb-1">{user.email}</p>
        <p className="font-data text-xs text-slate-500 mb-4">Current: {fmtINR(user.wallet_inr)}</p>
        <Inp label="Amount INR (negative to deduct)" type="number" value={amount} onChange={setAmount} testid="fund-amount" placeholder="1000" />
        <div className="mt-3"><Inp label="Note (optional)" value={note} onChange={setNote} testid="fund-note" placeholder="Top-up via UPI" /></div>
        <button onClick={save} disabled={busy} data-testid="save-funds" className="w-full mt-4 py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50">{busy ? "Saving…" : "Credit Wallet"}</button>
      </div>
    </div>
  );
}

function OrdersTab() {
  const [orders, setOrders] = useState([]);
  const load = () => api.get("/admin/orders").then(({ data }) => setOrders(data.orders));
  useEffect(() => { load(); }, []);

  const deliver = async (o) => {
    let login_data = o.login_data;
    if (o.platform !== "telegram") {
      login_data = window.prompt("Account credentials to deliver to buyer:", o.login_data || "");
      if (login_data === null) return;
    }
    try { await api.post(`/admin/orders/${o.id}/deliver`, { login_data }); toast.success("Marked delivered"); load(); }
    catch (e) { toast.error(apiError(e)); }
  };

  return (
    <div className="bg-card border border-border rounded-sm overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr className="text-xs uppercase tracking-wider text-slate-500 border-b border-border">
          <th className="text-left p-3">User</th><th className="text-left p-3">Platform</th><th className="text-left p-3">Country</th>
          <th className="text-left p-3">Price</th><th className="text-left p-3">Method</th><th className="text-left p-3">Status</th><th className="p-3"></th>
        </tr></thead>
        <tbody>
          {orders.map((o) => (
            <tr key={o.id} className="border-b border-border last:border-0 hover:bg-slate-900" data-testid={`admin-order-${o.id}`}>
              <td className="p-3 font-data text-slate-400">{o.user_email}</td>
              <td className="p-3 capitalize">{o.platform}</td>
              <td className="p-3">{o.country_name}</td>
              <td className="p-3 font-data">{fmtINR(o.price_inr)}</td>
              <td className="p-3"><span className="text-xs">{o.method}</span></td>
              <td className="p-3"><span className={`text-xs px-2 py-0.5 rounded-sm border ${o.status === "delivered" ? "text-primary border-primary/40" : "text-amber-500 border-amber-500/40"}`}>{o.status}</span></td>
              <td className="p-3 text-right">
                {o.status !== "delivered" && o.method === "manual" && (
                  <button onClick={() => deliver(o)} data-testid={`deliver-${o.id}`} className="inline-flex items-center gap-1 text-xs text-primary hover:text-orange-400"><CheckCircle className="w-4 h-4" /> Deliver</button>
                )}
              </td>
            </tr>
          ))}
          {orders.length === 0 && <tr><td colSpan={7} className="p-8 text-center text-slate-500 font-data">No orders yet.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

function SettingsTab() {
  const [s, setS] = useState({ admin_contact: "", usd_inr_rate: "", admin_emails: [] });
  const [emails, setEmails] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.get("/admin/settings").then(({ data }) => { setS(data); setEmails((data.admin_emails || []).join(", ")); });
  }, []);

  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.put("/admin/settings", {
        admin_contact: s.admin_contact,
        usd_inr_rate: parseFloat(s.usd_inr_rate),
        admin_emails: emails.split(",").map((e) => e.trim()).filter(Boolean),
      });
      setS(data); setEmails((data.admin_emails || []).join(", "));
      toast.success("Settings saved");
    } catch (e) { toast.error(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <div className="max-w-lg bg-card border border-border rounded-sm p-6 space-y-4" data-testid="settings-panel">
      <Inp label="Admin Telegram Contact" value={s.admin_contact} onChange={(v) => setS((p) => ({ ...p, admin_contact: v }))} testid="settings-contact" placeholder="@VAULT_Store_admi" />
      <Inp label="USD → INR Rate" type="number" value={s.usd_inr_rate} onChange={(v) => setS((p) => ({ ...p, usd_inr_rate: v }))} testid="settings-rate" placeholder="83" />
      <div>
        <label className="block text-xs uppercase tracking-wider text-slate-500 mb-1">Admin Emails (comma separated)</label>
        <textarea value={emails} onChange={(e) => setEmails(e.target.value)} data-testid="settings-emails" rows={2} className="w-full px-3 py-2 bg-input border border-border rounded-sm font-data text-sm focus:border-primary outline-none" />
        <p className="text-xs text-slate-600 mt-1">Listed users are promoted to admin.</p>
      </div>
      <button onClick={save} disabled={busy} data-testid="save-settings" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50">{busy ? "Saving…" : "Save Settings"}</button>
    </div>
  );
}

function Inp({ label, value, onChange, type = "text", testid, placeholder }) {
  return (
    <div>
      <label className="block text-xs uppercase tracking-wider text-slate-500 mb-1">{label}</label>
      <input type={type} value={value} data-testid={testid} placeholder={placeholder} onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-2.5 bg-input border border-border rounded-sm font-data text-sm focus:border-primary focus:ring-1 focus:ring-primary outline-none" />
    </div>
  );
}
