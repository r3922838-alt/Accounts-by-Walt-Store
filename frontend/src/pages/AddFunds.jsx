import { useEffect, useState } from "react";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../context/AuthContext";
import api from "../lib/api";
import { fmtINR, fmtUSD } from "../lib/platforms";
import { MessageCircle, Wallet, Copy, Check, ArrowDownCircle, ArrowUpCircle } from "lucide-react";
import { toast } from "sonner";

export default function AddFunds() {
  const { user } = useAuth();
  const [contact, setContact] = useState("@VAULT_Store_admi");
  const [rate, setRate] = useState(83);
  const [txns, setTxns] = useState([]);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api.get("/settings/public").then(({ data }) => { setContact(data.admin_contact); setRate(data.usd_inr_rate); }).catch(() => {});
    api.get("/wallet/transactions").then(({ data }) => setTxns(data.transactions)).catch(() => {});
  }, []);

  const handle = contact.replace("@", "");

  return (
    <div className="min-h-screen bg-background">
      <Navbar />
      <main className="max-w-3xl mx-auto px-4 sm:px-6 py-8">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500">// wallet</p>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold mb-6">Add Funds</h1>

        <div className="bg-card border border-border rounded-sm p-6 mb-4">
          <span className="flex items-center gap-2 text-xs uppercase tracking-[0.15em] text-slate-500 mb-3"><Wallet className="w-4 h-4 text-primary" /> Current Balance</span>
          <p className="font-data text-4xl text-white">{fmtINR(user?.wallet_inr)}</p>
          <p className="font-data text-sm text-slate-500 mt-1">≈ {fmtUSD((user?.wallet_inr || 0) / rate)}</p>
        </div>

        <div className="bg-card border border-primary/20 rounded-sm p-6 mb-4">
          <h2 className="font-heading font-bold text-lg mb-3">How to add money</h2>
          <ol className="text-sm text-slate-400 space-y-2 list-decimal list-inside mb-5">
            <li>Contact our admin on Telegram using the button below.</li>
            <li>Share your registered email: <code className="text-primary">{user?.email}</code></li>
            <li>Send the amount you want to top up. Admin credits your wallet instantly.</li>
          </ol>
          <a href={`https://t.me/${handle}`} target="_blank" rel="noreferrer" data-testid="contact-admin-funds" className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-emerald-400 transition-colors flex items-center justify-center gap-2">
            <MessageCircle className="w-4 h-4" /> Contact {contact}
          </a>
          <button
            onClick={() => { navigator.clipboard.writeText(user?.email); setCopied(true); toast.success("Email copied"); setTimeout(() => setCopied(false), 1500); }}
            className="w-full mt-3 py-2.5 border border-slate-700 rounded-sm text-sm hover:border-primary hover:text-primary transition-colors flex items-center justify-center gap-2"
            data-testid="copy-email"
          >
            {copied ? <Check className="w-4 h-4 text-primary" /> : <Copy className="w-4 h-4" />} Copy my email
          </button>
        </div>

        <div className="bg-card border border-border rounded-sm p-6">
          <h2 className="font-heading font-bold text-lg mb-4">Transaction History</h2>
          {txns.length === 0 ? (
            <p className="text-sm text-slate-500 font-data text-center py-4">No transactions yet.</p>
          ) : (
            <div className="space-y-2">
              {txns.map((t) => (
                <div key={t.id} className="flex items-center justify-between py-2 border-b border-border last:border-0">
                  <div className="flex items-center gap-2">
                    {t.amount_inr >= 0 ? <ArrowDownCircle className="w-4 h-4 text-primary" /> : <ArrowUpCircle className="w-4 h-4 text-rose-400" />}
                    <div>
                      <p className="text-sm">{t.description}</p>
                      <p className="font-data text-xs text-slate-500">{new Date(t.created_at).toLocaleString()}</p>
                    </div>
                  </div>
                  <span className={`font-data text-sm ${t.amount_inr >= 0 ? "text-primary" : "text-rose-400"}`}>{t.amount_inr >= 0 ? "+" : ""}{fmtINR(t.amount_inr)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
