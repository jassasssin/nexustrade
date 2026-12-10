import React, { useEffect, useState } from "react";
import { Eye, EyeOff, Mail, Lock, ShieldCheck, AlertCircle, TrendingUp, ArrowRight } from "lucide-react";
import { api, session } from "../api";
import { ThreeCanvas, initLoginScene } from "../components/three3d";
import RegisterCard, { AuthTabs } from "./Register";

const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;

export function validateLogin({ email, password }) {
  const errors = {};
  if (!email.trim()) errors.email = "Email is required";
  else if (!EMAIL_RE.test(email.trim())) errors.email = "Enter a valid email address";
  if (!password) errors.password = "Password is required";
  else if (password.length < 8) errors.password = "Password must be at least 8 characters";
  return errors;
}

const modeFromHash = () => (window.location.hash.replace(/^#\/?/, "") === "register" ? "register" : "login");

/** The signed-out page: hero + either the sign-in card or the sign-up card (route: #/register). */
export default function Login({ onLogin }) {
  const [mode, setMode] = useState(modeFromHash());
  useEffect(() => {
    const onHash = () => setMode(modeFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  const switchMode = (m) => { window.location.hash = m === "register" ? "#/register" : ""; };

  const [form, setForm] = useState({ email: "", password: "" });
  const [touched, setTouched] = useState({});
  const [showPw, setShowPw] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState("");

  const errors = validateLogin(form);
  const shown = (k) => (touched[k] || touched.__submit) && errors[k];

  const set = (k) => (e) => {
    setForm((f) => ({ ...f, [k]: e.target.value }));
    if (serverError) setServerError("");
  };
  const blur = (k) => () => setTouched((t) => ({ ...t, [k]: true }));

  async function submit(e) {
    e.preventDefault();
    setTouched({ email: true, password: true, __submit: true });
    if (Object.keys(errors).length) return;       // blocked client-side: no request is sent
    setBusy(true);
    setServerError("");
    try {
      const res = await api.login(form.email.trim(), form.password);
      session.save(res.access_token, res.user);
      onLogin(res.user);
    } catch (err) {
      setServerError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const fill = (email, password) => {
    setForm({ email, password });
    setTouched({});
    setServerError("");
  };

  return (
    <div className="login-page" data-testid="login-page">
      <div className="login-3d">
        <ThreeCanvas init={initLoginScene} testid="login-3d" />
      </div>

      <section className="login-hero">
        <div className="brand">
          <div className="brand-mark"><TrendingUp size={21} strokeWidth={2.6} /></div>
          <div>
            <div className="brand-name">NEXUS<b>TRADE</b></div>
            <div className="brand-sub">MATCHING ENGINE V2</div>
          </div>
        </div>
        <h1>Trade the market.<br /><em>Trust the engine.</em></h1>
        <p className="lead">
          A real-time exchange with a price-time priority matching engine, ACID trade settlement
          and a live order book — now with secure staff and trader access.
        </p>
        <div className="stat-row">
          <div className="stat"><b>Price-time</b><span>priority matching</span></div>
          <div className="stat"><b>ACID</b><span>trade settlement</span></div>
          <div className="stat"><b>0 lost</b><span>shares @ 40 threads</span></div>
          <div className="stat"><b>Live</b><span>WebSocket order book</span></div>
        </div>
      </section>

      <section className="login-side">
        {mode === "register" ? <RegisterCard onRegistered={onLogin} onSwitch={switchMode} /> : (
        <form className="login-card" onSubmit={submit} noValidate data-testid="login-form" autoComplete="on">
          <AuthTabs mode="login" onSwitch={switchMode} />
          <div className="eyebrow" style={{ marginTop: 20 }}>Secure sign-in</div>
          <h2 style={{ marginTop: 8 }}>Welcome back</h2>
          <p className="sub">Sign in to open your trading dashboard.</p>

          {serverError && (
            <div className="alert error" role="alert" data-testid="login-error">
              <AlertCircle /> <span>{serverError}</span>
            </div>
          )}

          <div className="field">
            <label htmlFor="login-email">Email</label>
            <div className="input-wrap">
              <Mail className="lead" size={16} />
              <input
                id="login-email" name="email" type="email" autoComplete="username"
                className={`input ${shown("email") ? "invalid" : ""}`}
                placeholder="you@nexustrade.com"
                value={form.email} onChange={set("email")} onBlur={blur("email")}
                aria-invalid={!!shown("email")} data-testid="login-email"
              />
            </div>
            {shown("email") && <div className="field-error" data-testid="email-error"><AlertCircle size={13} />{errors.email}</div>}
          </div>

          <div className="field">
            <label htmlFor="login-password">Password</label>
            <div className="input-wrap">
              <Lock className="lead" size={16} />
              <input
                id="login-password" name="password" type={showPw ? "text" : "password"} autoComplete="current-password"
                className={`input ${shown("password") ? "invalid" : ""}`}
                placeholder="••••••••"
                value={form.password} onChange={set("password")} onBlur={blur("password")}
                aria-invalid={!!shown("password")} data-testid="login-password"
              />
              <button type="button" className="adorn" onClick={() => setShowPw((s) => !s)}
                aria-label={showPw ? "Hide password" : "Show password"} data-testid="toggle-password">
                {showPw ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
            {shown("password") && <div className="field-error" data-testid="password-error"><AlertCircle size={13} />{errors.password}</div>}
          </div>

          <button className="btn primary block" type="submit" disabled={busy} data-testid="login-submit">
            {busy ? <><span className="spinner" /> Signing in…</> : <>Sign in <ArrowRight size={16} /></>}
          </button>

          <div className="demo-box">
            <small>Demo accounts</small>
            <div className="demo-row">
              <button type="button" className="btn sm" onClick={() => fill("admin@nexustrade.com", "Admin@123")} data-testid="demo-admin">
                Admin<span>trading + staff</span>
              </button>
              <button type="button" className="btn sm" onClick={() => fill("trader@nexustrade.com", "Trader@123")} data-testid="demo-trader">
                Trader<span>trading only</span>
              </button>
            </div>
          </div>
          <div className="auth-switch">New to NexusTrade? <button type="button" onClick={() => switchMode("register")} data-testid="link-register">Create an account</button></div>
          <div className="secure-note"><ShieldCheck size={14} /> bcrypt-hashed passwords · signed JWT sessions</div>
        </form>
        )}
      </section>
    </div>
  );
}
