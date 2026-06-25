import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiError } from "../lib/api";
import { Terminal } from "lucide-react";
import { toast } from "sonner";

export default function Auth({ mode }) {
  const isLogin = mode === "login";
  const { login, register } = useAuth();
  const nav = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const u = isLogin ? await login(email, password) : await register(name, email, password);
      toast.success(isLogin ? "Welcome back" : "Account created");
      nav(u.role === "admin" ? "/admin" : "/dashboard");
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-background grid-bg flex items-center justify-center px-4">
      <div className="w-full max-w-md fade-up">
        <Link to="/" className="flex items-center justify-center gap-2 mb-8">
          <Terminal className="w-7 h-7 text-primary" />
          <span className="font-heading font-extrabold text-xl tracking-tighter">VAULT<span className="text-primary">_STORE</span></span>
        </Link>
        <div className="bg-card border border-border rounded-sm p-8">
          <p className="font-data text-xs uppercase tracking-[0.2em] text-slate-500 mb-2">
            // {isLogin ? "authenticate" : "create access"}
          </p>
          <h1 className="font-heading text-2xl font-bold mb-6">{isLogin ? "Sign In" : "Create Account"}</h1>

          <form onSubmit={submit} className="space-y-4">
            {!isLogin && (
              <Field label="Name" value={name} onChange={setName} testid="register-name" placeholder="your name" />
            )}
            <Field label="Email" type="email" value={email} onChange={setEmail} testid="auth-email" placeholder="you@mail.com" />
            <Field label="Password" type="password" value={password} onChange={setPassword} testid="auth-password" placeholder="••••••••" />

            {error && <p data-testid="auth-error" className="text-sm text-rose-400 font-data">{error}</p>}

            <button
              type="submit"
              disabled={busy}
              data-testid="auth-submit"
              className="w-full py-3 bg-primary text-primary-foreground font-bold rounded-sm hover:bg-emerald-400 transition-colors disabled:opacity-50"
            >
              {busy ? "..." : isLogin ? "Sign In" : "Create Account"}
            </button>
          </form>

          <p className="mt-6 text-sm text-slate-400 text-center">
            {isLogin ? "No account? " : "Have an account? "}
            <Link to={isLogin ? "/register" : "/login"} className="text-primary hover:underline" data-testid="auth-switch">
              {isLogin ? "Sign up" : "Sign in"}
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

function Field({ label, value, onChange, type = "text", testid, placeholder }) {
  return (
    <div>
      <label className="block text-xs uppercase tracking-[0.15em] text-slate-500 mb-1.5">{label}</label>
      <input
        type={type}
        value={value}
        required
        data-testid={testid}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        className="w-full px-3 py-2.5 bg-input border border-border rounded-sm text-white font-data text-sm focus:border-primary focus:ring-1 focus:ring-primary outline-none transition-colors"
      />
    </div>
  );
}
