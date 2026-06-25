import { useEffect, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import Flag from "react-world-flags";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import api, { apiError } from "../lib/api";
import { PLATFORMS, PLATFORM_KEYS, fmtINR, fmtUSD } from "../lib/platforms";
import { Zap, MessageCircle, X, Phone, Copy, Loader2, ShieldQuestion } from "lucide-react";
import { toast } from "sonner";

export default function Browse() {
  const { refresh } = useAuth();
  const [params, setParams] = useSearchParams();
  const platform = params.get("platform") || "all";
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState(null); // {item}
  const [order, setOrder] = useState(null);
  const [buying, setBuying] = useState(false);

  const load = () => {
    setLoading(true);
    const q = platform !== "all" ? `?platform=${platform}` : "";
    api.get(`/stock${q}`).then(({ data }) => setItems(data.items)).finally(() => setLoading(false));
  };
  useEffect(load, [platform]); // eslint-disable-line

  const setPlatform = (p) => {
    if (p === "all") setParams({});
    else setParams({ platform: p });
  };

  const confirmBuy = async () => {
    setBuying(true);
    try {
      const { data } = await api.post("/purchase", { platform: modal.platform, country_code: modal.country_code });
      setOrder(data.order);
      refresh();
      toast.success("Purchase complete");
    } catch (e) {
      toast.error(apiError(e));
    } finally {
      setBuying(false);
    }
  };

  const closeModal = () => { setModal(null); setOrder(null); load(); };

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500">// marketplace</p>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold mb-6">Browse Stock</h1>

        {/* Filters */}
        <div className="flex flex-wrap gap-2 mb-8">
          <FilterBtn active={platform === "all"} onClick={() => setPlatform("all")} label="All" />
          {PLATFORM_KEYS.map((k) => (
            <FilterBtn key={k} active={platform === k} onClick={() => setPlatform(k)} label={PLATFORMS[k].label} icon={PLATFORMS[k].icon} color={PLATFORMS[k].color} />
          ))}
        </div>

        {loading ? (
          <p className="font-data text-primary cursor-blink">loading stock</p>
        ) : items.length === 0 ? (
          <div className="bg-card border border-border rounded-sm p-12 text-center">
            <p className="font-data text-slate-500">No stock available for this filter.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {items.map((it, i) => {
              const meta = PLATFORMS[it.platform];
              const Icon = meta?.icon || ShieldQuestion;
              return (
                <div key={i} data-testid={`stock-card-${it.platform}-${it.country_code}`} className="bg-card border border-border rounded-sm p-5 hover:border-primary/50 transition-colors">
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex items-center gap-3">
                      <Icon className="w-7 h-7" style={{ color: meta?.color }} />
                      <div>
                        <p className="font-heading font-bold">{meta?.label || it.platform}</p>
                        <p className="font-data text-xs text-slate-500">{it.count} available</p>
                      </div>
                    </div>
                    <div className="w-9 h-6 overflow-hidden rounded-sm border border-border">
                      <Flag code={it.country_code} fallback={<span className="text-[9px] text-slate-500">{it.country_code}</span>} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                    </div>
                  </div>
                  <p className="font-data text-sm text-slate-300 mb-1">{it.country_name}</p>
                  <div className="flex items-end justify-between mt-4">
                    <div>
                      <p className="font-data text-2xl text-white">{fmtINR(it.price_inr)}</p>
                      <p className="font-data text-xs text-slate-500">{fmtUSD(it.price_usd)}</p>
                    </div>
                    <span className={`font-data text-[10px] uppercase tracking-wider px-2 py-1 rounded-sm border ${it.method === "instant" ? "border-primary/40 text-primary bg-primary/10" : "border-amber-500/40 text-amber-500 bg-amber-500/10"}`}>
                      {it.method === "instant" ? "Instant" : "Manual"}
                    </span>
                  </div>
                  <button
                    data-testid={`buy-btn-${it.platform}-${it.country_code}`}
                    onClick={() => setModal(it)}
                    className={`w-full mt-4 py-2.5 font-bold rounded-sm transition-all flex items-center justify-center gap-2 ${it.method === "instant" ? "bg-primary text-primary-foreground hover:bg-orange-400" : "border border-slate-700 hover:border-primary hover:text-primary"}`}
                  >
                    {it.method === "instant" ? <><Zap className="w-4 h-4" /> Buy Now</> : <><MessageCircle className="w-4 h-4" /> Buy (Manual)</>}
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {modal && (
        <PurchaseModal modal={modal} order={order} buying={buying} onConfirm={confirmBuy} onClose={closeModal} />
      )}
    </div>
  );
}

function FilterBtn({ active, onClick, label, icon: Icon, color }) {
  return (
    <button
      onClick={onClick}
      data-testid={`filter-${label.toLowerCase()}`}
      className={`flex items-center gap-2 px-4 py-2 text-sm rounded-sm border transition-colors ${active ? "border-primary text-primary bg-primary/10" : "border-border text-slate-400 hover:text-white hover:border-slate-600"}`}
    >
      {Icon && <Icon className="w-4 h-4" style={{ color: active ? undefined : color }} />}
      {label}
    </button>
  );
}

function PurchaseModal({ modal, order, buying, onConfirm, onClose }) {
  const [otp, setOtp] = useState(null);
  const [fetching, setFetching] = useState(false);
  const meta = PLATFORMS[modal.platform];

  const fetchOtp = async () => {
    setFetching(true);
    try {
      const { data } = await api.post(`/orders/${order.id}/otp`);
      if (!data.success) { toast.error(data.error || "Could not read OTP yet"); return; }
      setOtp(data.otp_code);
      toast.success("OTP fetched");
    } catch (e) {
      toast.error(apiError(e));
    } finally {
      setFetching(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-950 border border-border rounded-sm p-6 fade-up" data-testid="purchase-modal">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-heading font-bold text-lg">{order ? "Order Complete" : "Confirm Purchase"}</h3>
          <button onClick={onClose} data-testid="modal-close" className="text-slate-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        {!order ? (
          <>
            <div className="bg-card border border-border rounded-sm p-4 mb-4 space-y-2 font-data text-sm">
              <Row k="Platform" v={meta?.label} />
              <Row k="Country" v={modal.country_name} />
              <Row k="Method" v={modal.method === "instant" ? "Instant OTP" : "Manual (admin)"} />
              <Row k="Price" v={`${fmtINR(modal.price_inr)} / ${fmtUSD(modal.price_usd)}`} />
            </div>
            <p className="text-xs text-slate-500 mb-4">Amount will be deducted from your wallet balance.</p>
            <button onClick={onConfirm} disabled={buying} data-testid="confirm-purchase" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50 flex items-center justify-center gap-2">
              {buying ? <Loader2 className="w-4 h-4 animate-spin" /> : "Confirm & Pay"}
            </button>
          </>
        ) : order.method === "instant" ? (
          <div className="space-y-4" data-testid="instant-result">
            <div className="bg-card border border-border rounded-sm p-4">
              <p className="text-xs uppercase tracking-wider text-slate-500 mb-1 flex items-center gap-2"><Phone className="w-3 h-3" /> Account Number</p>
              <p className="font-data text-lg text-white">{order.phone_number || "—"}</p>
            </div>
            {order.two_fa_password ? (
              <div className="bg-card border border-border rounded-sm p-4">
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-1">2-Step Verification Password</p>
                <p className="font-data text-lg text-white" data-testid="twofa-display">{order.two_fa_password}</p>
              </div>
            ) : null}
            {otp ? (
              <div className="text-center">
                <p className="text-xs uppercase tracking-wider text-slate-500 mb-2">Live Login Code</p>
                <div className="text-5xl font-data text-primary tracking-[0.2em] bg-black p-4 border border-primary/30 rounded-sm" data-testid="otp-display">{otp}</div>
              </div>
            ) : (
              <button onClick={fetchOtp} disabled={fetching} data-testid="fetch-otp" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50 flex items-center justify-center gap-2">
                {fetching ? <><Loader2 className="w-4 h-4 animate-spin" /> Reading code…</> : <><Zap className="w-4 h-4" /> Get Live OTP</>}
              </button>
            )}
            <p className="text-xs text-slate-500">Trigger login on the account to generate a code, then fetch. Re-fetch anytime from My Orders.</p>
          </div>
        ) : (
          <div className="space-y-4" data-testid="manual-result">
            <div className="bg-amber-500/10 border border-amber-500/30 rounded-sm p-4">
              <p className="text-sm text-amber-400">Your order is placed and reserved. Contact admin on Telegram to receive your account credentials.</p>
            </div>
            <a href="https://t.me/VAULT_Store_admi" target="_blank" rel="noreferrer" data-testid="contact-admin-modal" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors flex items-center justify-center gap-2">
              <MessageCircle className="w-4 h-4" /> Contact @VAULT_Store_admi
            </a>
            <Link to="/orders" className="block text-center text-sm text-slate-400 hover:text-primary">View in My Orders →</Link>
          </div>
        )}
      </div>
    </div>
  );
}

function Row({ k, v }) {
  return (
    <div className="flex justify-between">
      <span className="text-slate-500">{k}</span>
      <span className="text-white">{v}</span>
    </div>
  );
}
