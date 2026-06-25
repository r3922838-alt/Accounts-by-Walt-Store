import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import api from "../lib/api";
import { fmtINR, fmtUSD, PLATFORMS } from "../lib/platforms";
import { Wallet, Copy, Check, Bot, Package, Plus, ArrowRight } from "lucide-react";
import { toast } from "sonner";

export default function Dashboard() {
  const { user, refresh } = useAuth();
  const [rate, setRate] = useState(83);
  const [orders, setOrders] = useState([]);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    refresh();
    api.get("/settings/public").then(({ data }) => setRate(data.usd_inr_rate)).catch(() => {});
    api.get("/orders").then(({ data }) => setOrders(data.orders.slice(0, 5))).catch(() => {});
  }, []); // eslint-disable-line

  const copyCode = () => {
    navigator.clipboard.writeText(user.bot_code);
    setCopied(true);
    toast.success("Link code copied");
    setTimeout(() => setCopied(false), 1500);
  };

  const usd = (user?.wallet_inr || 0) / rate;

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500">// dashboard</p>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold mb-8">Welcome, {user?.name || "trader"}<span className="cursor-blink" /></h1>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-4">
          {/* Wallet */}
          <div className="lg:col-span-2 bg-card border border-border rounded-sm p-6">
            <div className="flex items-center justify-between mb-4">
              <span className="flex items-center gap-2 text-xs uppercase tracking-[0.15em] text-slate-500"><Wallet className="w-4 h-4 text-primary" /> Wallet Balance</span>
              <Link to="/add-funds" data-testid="dashboard-add-funds" className="flex items-center gap-1 text-xs text-primary hover:underline"><Plus className="w-3 h-3" /> Add Funds</Link>
            </div>
            <div className="flex items-end gap-6 flex-wrap">
              <div>
                <p className="font-data text-4xl sm:text-5xl text-white tracking-tighter" data-testid="wallet-inr">{fmtINR(user?.wallet_inr)}</p>
                <p className="font-data text-sm text-slate-500 mt-1">≈ {fmtUSD(usd)} <span className="text-slate-600">@ {rate}/USD</span></p>
              </div>
            </div>
          </div>

          {/* Bot link */}
          <div className="bg-card border border-border rounded-sm p-6">
            <span className="flex items-center gap-2 text-xs uppercase tracking-[0.15em] text-slate-500 mb-4"><Bot className="w-4 h-4 text-primary" /> Telegram Bot Link</span>
            <div className="bg-black border border-primary/30 rounded-sm p-4 flex items-center justify-between">
              <code className="font-data text-2xl text-primary tracking-[0.3em]" data-testid="bot-code">{user?.bot_code}</code>
              <button onClick={copyCode} data-testid="copy-bot-code" className="text-slate-400 hover:text-primary transition-colors">
                {copied ? <Check className="w-5 h-5 text-primary" /> : <Copy className="w-5 h-5" />}
              </button>
            </div>
            <p className="text-xs text-slate-500 mt-3 leading-relaxed">In the bot, send <code className="text-primary">/link {user?.bot_code}</code> to connect this account.</p>
          </div>
        </div>

        {/* Platform quick links */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
          {Object.entries(PLATFORMS).map(([k, p]) => {
            const Icon = p.icon;
            return (
              <Link key={k} to={`/stock?platform=${k}`} data-testid={`quick-${k}`} className="bg-card border border-border rounded-sm p-4 hover:border-primary/50 transition-colors flex items-center gap-3">
                <Icon className="w-6 h-6" style={{ color: p.color }} />
                <span className="font-heading font-bold">{p.label}</span>
              </Link>
            );
          })}
        </div>

        {/* Recent orders */}
        <div className="bg-card border border-border rounded-sm p-6">
          <div className="flex items-center justify-between mb-4">
            <span className="flex items-center gap-2 text-xs uppercase tracking-[0.15em] text-slate-500"><Package className="w-4 h-4 text-primary" /> Recent Orders</span>
            <Link to="/orders" className="flex items-center gap-1 text-xs text-primary hover:underline">View all <ArrowRight className="w-3 h-3" /></Link>
          </div>
          {orders.length === 0 ? (
            <p className="text-sm text-slate-500 font-data py-6 text-center">No orders yet. <Link to="/stock" className="text-primary">Browse stock →</Link></p>
          ) : (
            <div className="space-y-2">
              {orders.map((o) => (
                <div key={o.id} className="flex items-center justify-between py-2 border-b border-border last:border-0">
                  <span className="font-data text-sm">{o.platform} · {o.country_name}</span>
                  <span className={`font-data text-xs px-2 py-0.5 rounded-sm border ${o.status === "delivered" ? "text-primary border-primary/40" : "text-amber-500 border-amber-500/40"}`}>{o.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
