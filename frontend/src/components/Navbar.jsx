import { Link, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { fmtINR } from "../lib/platforms";
import { Terminal, LogOut, Wallet, LayoutGrid, Package, ShieldCheck, Plus } from "lucide-react";

export function Navbar() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();

  const link = (to, label, Icon) => {
    const active = loc.pathname === to;
    return (
      <Link
        to={to}
        data-testid={`nav-${label.toLowerCase().replace(/\s/g, "-")}`}
        className={`flex items-center gap-2 px-3 py-2 text-sm rounded-sm transition-colors ${
          active ? "text-primary" : "text-slate-400 hover:text-white"
        }`}
      >
        {Icon && <Icon className="w-4 h-4" />}
        {label}
      </Link>
    );
  };

  return (
    <header className="sticky top-0 z-50 bg-black/80 backdrop-blur-xl border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-16">
        <Link to={user ? "/dashboard" : "/"} data-testid="logo-link" className="flex items-center gap-2">
          <Terminal className="w-6 h-6 text-primary" />
          <span className="font-heading font-extrabold text-lg tracking-tighter">VAULT<span className="text-primary">_STORE</span></span>
        </Link>

        <nav className="hidden md:flex items-center gap-1">
          {user && link("/stock", "Browse", LayoutGrid)}
          {user && link("/dashboard", "Dashboard", Terminal)}
          {user && link("/orders", "Orders", Package)}
          {user && link("/add-funds", "Add Funds", Plus)}
          {user?.role === "admin" && link("/admin", "Admin", ShieldCheck)}
        </nav>

        <div className="flex items-center gap-3">
          {user ? (
            <>
              <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 border border-border rounded-sm bg-card">
                <Wallet className="w-4 h-4 text-primary" />
                <span className="font-data text-sm text-white" data-testid="navbar-wallet">{fmtINR(user.wallet_inr)}</span>
              </div>
              <button
                data-testid="logout-button"
                onClick={() => { logout(); nav("/"); }}
                className="flex items-center gap-2 px-3 py-2 text-sm text-slate-400 hover:text-rose-400 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </>
          ) : (
            <>
              <Link to="/login" data-testid="nav-login" className="px-4 py-2 text-sm border border-slate-700 rounded-sm hover:border-primary hover:text-primary transition-colors">
                Login
              </Link>
              <Link to="/register" data-testid="nav-register" className="px-4 py-2 text-sm bg-primary text-primary-foreground font-bold rounded-sm hover:bg-emerald-400 transition-colors">
                Sign Up
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
