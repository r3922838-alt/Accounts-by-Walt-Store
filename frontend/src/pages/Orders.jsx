import { useEffect, useState } from "react";
import { Navbar } from "../components/Navbar";
import api, { apiError } from "../lib/api";
import { PLATFORMS, fmtINR } from "../lib/platforms";
import { Zap, MessageCircle, Loader2, Copy, Check } from "lucide-react";
import { toast } from "sonner";

export default function Orders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [fetching, setFetching] = useState(null);
  const [otps, setOtps] = useState({});

  const load = () => {
    setLoading(true);
    api.get("/orders").then(({ data }) => setOrders(data.orders)).finally(() => setLoading(false));
  };
  useEffect(load, []);

  const fetchOtp = async (id) => {
    setFetching(id);
    try {
      const { data } = await api.post(`/orders/${id}/otp`);
      if (!data.success) { toast.error(data.error || "Could not read OTP yet"); return; }
      setOtps((o) => ({ ...o, [id]: data.otp_code }));
      toast.success("OTP fetched");
    } catch (e) {
      toast.error(apiError(e));
    } finally {
      setFetching(null);
    }
  };

  const copy = (t) => { navigator.clipboard.writeText(t); toast.success("Copied"); };

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500">// orders</p>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold mb-6">My Orders</h1>

        {loading ? (
          <p className="font-data text-primary cursor-blink">loading orders</p>
        ) : orders.length === 0 ? (
          <div className="bg-card border border-border rounded-sm p-12 text-center font-data text-slate-500">No orders yet.</div>
        ) : (
          <div className="space-y-4">
            {orders.map((o) => {
              const meta = PLATFORMS[o.platform];
              const Icon = meta?.icon;
              const otp = otps[o.id] || o.otp_code;
              return (
                <div key={o.id} data-testid={`order-${o.id}`} className="bg-card border border-border rounded-sm p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      {Icon && <Icon className="w-6 h-6" style={{ color: meta.color }} />}
                      <div>
                        <p className="font-heading font-bold">{meta?.label} · {o.country_name}</p>
                        <p className="font-data text-xs text-slate-500">{new Date(o.created_at).toLocaleString()} · {fmtINR(o.price_inr)}</p>
                      </div>
                    </div>
                    <span className={`font-data text-xs px-2 py-1 rounded-sm border ${o.status === "delivered" ? "text-primary border-primary/40 bg-primary/10" : "text-amber-500 border-amber-500/40 bg-amber-500/10"}`}>{o.status}</span>
                  </div>

                  {o.platform === "telegram" ? (
                    <div className="mt-4 pt-4 border-t border-border">
                      <div className="flex items-center justify-between mb-3">
                        <div>
                          <p className="text-xs uppercase tracking-wider text-slate-500">Account Number</p>
                          <p className="font-data text-white">{o.phone_number || "—"}</p>
                        </div>
                        <button onClick={() => copy(o.phone_number)} className="text-slate-400 hover:text-primary"><Copy className="w-4 h-4" /></button>
                      </div>
                      {o.two_fa_password ? (
                        <div className="flex items-center justify-between mb-3">
                          <div>
                            <p className="text-xs uppercase tracking-wider text-slate-500">2-Step Verification Password</p>
                            <p className="font-data text-white" data-testid={`twofa-${o.id}`}>{o.two_fa_password}</p>
                          </div>
                          <button onClick={() => copy(o.two_fa_password)} className="text-slate-400 hover:text-primary"><Copy className="w-4 h-4" /></button>
                        </div>
                      ) : null}
                      {otp ? (
                        <div className="flex items-center justify-between bg-black border border-primary/30 rounded-sm p-3">
                          <span className="text-xs uppercase tracking-wider text-slate-500">Login Code</span>
                          <span className="font-data text-2xl text-primary tracking-[0.2em]" data-testid={`otp-${o.id}`}>{otp}</span>
                        </div>
                      ) : null}
                      <button onClick={() => fetchOtp(o.id)} disabled={fetching === o.id} data-testid={`fetch-otp-${o.id}`} className="w-full mt-3 py-2.5 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 transition-colors disabled:opacity-50 flex items-center justify-center gap-2">
                        {fetching === o.id ? <><Loader2 className="w-4 h-4 animate-spin" /> Reading…</> : <><Zap className="w-4 h-4" /> {otp ? "Re-fetch OTP" : "Get Live OTP"}</>}
                      </button>
                    </div>
                  ) : o.status === "delivered" && o.login_data ? (
                    <div className="mt-4 pt-4 border-t border-border">
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-xs uppercase tracking-wider text-slate-500">Account Credentials</p>
                          <p className="font-data text-white whitespace-pre-wrap">{o.login_data}</p>
                        </div>
                        <button onClick={() => copy(o.login_data)} className="text-slate-400 hover:text-primary"><Copy className="w-4 h-4" /></button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-4 pt-4 border-t border-border">
                      <a href="https://t.me/VAULT_Store_admi" target="_blank" rel="noreferrer" data-testid={`contact-admin-${o.id}`} className="inline-flex items-center gap-2 px-4 py-2 border border-slate-700 rounded-sm text-sm hover:border-primary hover:text-primary transition-colors">
                        <MessageCircle className="w-4 h-4" /> Contact admin to receive account
                      </a>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
