import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { Navbar } from "../components/Navbar";
import { PLATFORMS } from "../lib/platforms";
import api from "../lib/api";
import { Zap, ShieldCheck, Globe, ArrowRight, MessageCircle } from "lucide-react";

const HERO_BG =
  "https://images.unsplash.com/photo-1638184984605-af1f05249a56?crop=entropy&cs=srgb&fm=jpg&q=85&w=1920";

export default function Landing() {
  const [stats, setStats] = useState({});
  useEffect(() => {
    api.get("/stock").then(({ data }) => {
      const agg = {};
      data.items.forEach((i) => { agg[i.platform] = (agg[i.platform] || 0) + i.count; });
      setStats(agg);
    }).catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-background">
      <Navbar />

      {/* Hero */}
      <section className="relative overflow-hidden border-b border-border">
        <div
          className="absolute inset-0 opacity-20"
          style={{ backgroundImage: `url(${HERO_BG})`, backgroundSize: "cover", backgroundPosition: "center" }}
        />
        <div className="absolute inset-0 bg-gradient-to-b from-background/40 via-background/80 to-background" />
        <div className="absolute inset-0 grid-bg opacity-40" />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 py-24 sm:py-32">
          <div className="max-w-3xl fade-up">
            <div className="inline-flex items-center gap-2 px-3 py-1 mb-6 border border-primary/30 bg-primary/10 rounded-sm">
              <span className="w-2 h-2 bg-primary rounded-full animate-pulse" />
              <span className="font-data text-xs uppercase tracking-[0.2em] text-primary">Live · 24/7 Automated Delivery</span>
            </div>
            <h1 className="font-heading text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tighter leading-[1.05]">
              Verified Accounts.<br />
              <span className="text-primary">Instant OTP.</span> Global Stock.
            </h1>
            <p className="mt-6 text-base sm:text-lg text-slate-300 max-w-2xl leading-relaxed">
              The terminal-grade marketplace for Telegram, WhatsApp, Facebook & Instagram accounts from every country.
              Telegram delivers <span className="text-primary font-medium">live OTP instantly</span>. Others handled
              manually by our admin desk.
            </p>
            <div className="mt-8 flex flex-wrap gap-4">
              <Link to="/register" data-testid="hero-get-started" className="inline-flex items-center gap-2 px-6 py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-orange-400 hover:shadow-[0_0_18px_rgba(249,115,22,0.45)] transition-all">
                Get Started <ArrowRight className="w-4 h-4" />
              </Link>
              <Link to="/login" data-testid="hero-login" className="inline-flex items-center gap-2 px-6 py-3 border border-slate-700 rounded-sm hover:border-primary hover:text-primary transition-colors">
                Sign In
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Platforms grid */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500 mb-6">// Available Inventory</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Object.entries(PLATFORMS).map(([key, p]) => {
            const Icon = p.icon;
            return (
              <div key={key} data-testid={`platform-card-${key}`} className="group bg-card border border-border rounded-sm p-6 hover:border-primary/50 transition-colors">
                <div className="flex items-center justify-between mb-6">
                  <Icon className="w-8 h-8" style={{ color: p.color }} />
                  <span className={`font-data text-[10px] uppercase tracking-wider px-2 py-1 rounded-sm border ${p.method === "instant" ? "border-primary/40 text-primary bg-primary/10" : "border-amber-500/40 text-amber-500 bg-amber-500/10"}`}>
                    {p.method === "instant" ? "Instant OTP" : "Manual"}
                  </span>
                </div>
                <h3 className="font-heading font-bold text-xl">{p.label}</h3>
                <p className="font-data text-3xl text-primary mt-2">{stats[key] || 0}<span className="text-sm text-slate-500 ml-1">in stock</span></p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Features */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-24">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { icon: Zap, title: "Instant Telegram OTP", desc: "Buy a Telegram account and pull the live login code in seconds — fully automated, 24/7." },
            { icon: Globe, title: "Worldwide Countries", desc: "Numbers and accounts from dozens of countries. Filter by platform and region instantly." },
            { icon: ShieldCheck, title: "Wallet-Based & Secure", desc: "Top up your wallet via admin, then purchase any account in one click. No card friction." },
          ].map((f, i) => (
            <div key={i} className="bg-card border border-border rounded-sm p-6">
              <f.icon className="w-6 h-6 text-primary mb-4" />
              <h4 className="font-heading font-bold text-lg mb-2">{f.title}</h4>
              <p className="text-sm text-slate-400 leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <footer className="border-t border-border">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <span className="font-heading font-bold tracking-tighter">VAULT<span className="text-primary">_STORE</span></span>
          <a href="https://t.me/VAULT_Store_admi" target="_blank" rel="noreferrer" className="flex items-center gap-2 text-sm text-slate-400 hover:text-primary transition-colors" data-testid="footer-admin-contact">
            <MessageCircle className="w-4 h-4" /> @VAULT_Store_admi
          </a>
        </div>
      </footer>
    </div>
  );
}
