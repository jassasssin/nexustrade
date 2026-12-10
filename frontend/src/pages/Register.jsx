import React, { useState } from "react";
import { Eye, EyeOff, Mail, Lock, User, AlertCircle, ArrowRight, Check, ShieldCheck } from "lucide-react";
import { api, session } from "../api";
import { useToast } from "../components/ui";

// These rules mirror app/auth.py::validate_registration - the server re-checks every one of them.
const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;
const NAME_RE = /^[A-Za-z][A-Za-z .'\-]{1,59}$/;

export const passwordRules = (pw) => [
  { id: "length", label: "8+ characters", ok: pw.length >= 8 },
  { id: "letter", label: "A letter", ok: /[A-Za-z]/.test(pw) },
  { id: "number", label: "A number", ok: /\d/.test(pw) },
];

/** 0 = empty, 1 = does not meet the rules yet, 2 = Fair, 3 = Good, 4 = Strong. */
export function passwordStrength(pw) {
  if (!pw) return { level: 0, label: "" };
  if (!passwordRules(pw).every((r) => r.ok)) return { level: 1, label: "Too weak" };
  let s = 0;
  if (pw.length >= 12) s++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++;
  if (/[^A-Za-z0-9]/.test(pw)) s++;
  const level = 2 + Math.min(2, s);
  return { level, label: ["", "", "Fair", "Good", "Strong"][level] };
}

export function validateRegister({ name, email, password, confirm }) {
  const e = {};
  const n = name.trim().replace(/\s+/g, " ");
  if (!n) e.name = "Name is required";
  else if (!NAME_RE.test(n)) e.name = "Use 2–60 letters (spaces, . ' - allowed)";
  const mail = email.trim().toLowerCase();
  if (!mail) e.email = "Email is required";
  else if (!EMAIL_RE.test(mail)) e.email = "Enter a valid email address";
  if (!password) e.password = "Password is required";
  else if (password.length < 8) e.password = "Password must be at least 8 characters";
  else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) e.password = "Password must include a letter and a number";
  else if (password.toLowerCase() === mail) e.password = "Password must not be your email address";
  if (!confirm) e.confirm = "Please confirm your password";
  else if (confirm !== password) e.confirm = "Passwords do not match";
  return e;
}

/** Sign in | Create account switch shown at the top of both cards. */
export function AuthTabs({ mode, onSwitch }) {
  return (
    <div className="seg auth-tabs" role="tablist" aria-label="Account">
      <button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "on" : ""} onClick={() => onSwitch("login")} data-testid="tab-signin">Sign in</button>
      <button type="button" role="tab" aria-selected={mode === "register"} className={mode === "register" ? "on" : ""} onClick={() => onSwitch("register")} data-testid="tab-register">Create account</button>
    </div>
  );
}

function FieldError({ id, children }) {
  return <div className="field-error" data-testid={id}><AlertCircle size={13} />{children}</div>;
}

export default function RegisterCard({ onRegistered, onSwitch }) {
  const toast = useToast();
  const [f, setF] = useState({ name: "", email: "", password: "", confirm: "" });
  const [touched, setTouched] = useState({});
  const [showPw, setShowPw] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState("");
  const [emailTaken, setEmailTaken] = useState("");

  const errors = validateRegister(f);
  const shown = (k) => (touched[k] || touched.__submit) && errors[k];
  const rules = passwordRules(f.password);
  const strength = passwordStrength(f.password);

  const set = (k) => (e) => {
    setF((x) => ({ ...x, [k]: e.target.value }));
    if (serverError) setServerError("");
    if (k === "email" && emailTaken) setEmailTaken("");
  };
  const blur = (k) => () => setTouched((t) => ({ ...t, [k]: true }));

  async function submit(ev) {
    ev.preventDefault();
    setTouched({ name: 1, email: 1, password: 1, confirm: 1, __submit: 1 });
    if (Object.keys(errors).length) return;         // blocked in the browser: no request is sent
    setBusy(true);
    setServerError("");
    try {
      const res = await api.register(f.name.trim().replace(/\s+/g, " "), f.email.trim().toLowerCase(), f.password);
      session.save(res.access_token, res.user);
      toast("success", "Account created", `Welcome to NexusTrade, ${res.user.name.split(" ")[0]}.`);
      window.location.hash = "#/dashboard";
      onRegistered(res.user);
    } catch (err) {
      if (err.status === 409) setEmailTaken(err.message);
      else setServerError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const emailError = shown("email") ? errors.email : emailTaken;

  return (
    <form className="login-card compact" onSubmit={submit} noValidate data-testid="register-form" autoComplete="on">
      <AuthTabs mode="register" onSwitch={onSwitch} />
      <div className="eyebrow">New account</div>
      <h2>Join NexusTrade</h2>
      <p className="sub">Start with ₹10,00,000 of virtual cash.</p>

      {serverError && (
        <div className="alert error" role="alert" data-testid="reg-error"><AlertCircle /> <span>{serverError}</span></div>
      )}

      <div className="field">
        <label htmlFor="reg-name">Full name</label>
        <div className="input-wrap">
          <User className="lead" size={16} />
          <input id="reg-name" name="name" autoComplete="name" className={`input ${shown("name") ? "invalid" : ""}`} placeholder="Jordan Ellis"
            value={f.name} onChange={set("name")} onBlur={blur("name")} aria-invalid={!!shown("name")} data-testid="reg-name" />
        </div>
        {shown("name") && <FieldError id="reg-name-error">{errors.name}</FieldError>}
      </div>

      <div className="field">
        <label htmlFor="reg-email">Email</label>
        <div className="input-wrap">
          <Mail className="lead" size={16} />
          <input id="reg-email" name="email" type="email" autoComplete="email" className={`input ${emailError ? "invalid" : ""}`} placeholder="you@example.com"
            value={f.email} onChange={set("email")} onBlur={blur("email")} aria-invalid={!!emailError} data-testid="reg-email" />
        </div>
        {emailError && <FieldError id="reg-email-error">{emailError}</FieldError>}
      </div>

      <div className="field">
        <label htmlFor="reg-password">Password</label>
        <div className="input-wrap">
          <Lock className="lead" size={16} />
          <input id="reg-password" name="password" type={showPw ? "text" : "password"} autoComplete="new-password" className={`input ${shown("password") ? "invalid" : ""}`}
            placeholder="At least 8 characters" value={f.password} onChange={set("password")} onBlur={blur("password")} aria-invalid={!!shown("password")} data-testid="reg-password" />
          <button type="button" className="adorn" onClick={() => setShowPw((s) => !s)} aria-label={showPw ? "Hide password" : "Show password"} data-testid="toggle-reg-password">
            {showPw ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
        <div className="pw-meter" data-testid="reg-strength" data-level={strength.level}>
          <div className="bars">{[1, 2, 3, 4].map((i) => <i key={i} className={i <= strength.level ? `on l${strength.level}` : ""} />)}</div>
          <span>{strength.label}</span>
        </div>
        <ul className="pw-rules">
          {rules.map((r) => (
            <li key={r.id} className={r.ok ? "ok" : ""} data-testid={`pw-rule-${r.id}`} data-ok={r.ok}><Check size={11} strokeWidth={3} />{r.label}</li>
          ))}
        </ul>
        {shown("password") && <FieldError id="reg-password-error">{errors.password}</FieldError>}
      </div>

      <div className="field">
        <label htmlFor="reg-confirm">Confirm password</label>
        <div className="input-wrap">
          <Lock className="lead" size={16} />
          <input id="reg-confirm" name="confirm" type={showPw ? "text" : "password"} autoComplete="new-password" className={`input ${shown("confirm") ? "invalid" : ""}`}
            placeholder="Repeat the password" value={f.confirm} onChange={set("confirm")} onBlur={blur("confirm")} aria-invalid={!!shown("confirm")} data-testid="reg-confirm" />
        </div>
        {shown("confirm") && <FieldError id="reg-confirm-error">{errors.confirm}</FieldError>}
      </div>

      <button className="btn primary block" type="submit" disabled={busy} data-testid="reg-submit">
        {busy ? <><span className="spinner" /> Creating account…</> : <>Create account <ArrowRight size={16} /></>}
      </button>

      <div className="auth-switch">Already have an account? <button type="button" onClick={() => onSwitch("login")} data-testid="link-signin">Sign in</button></div>
      <div className="secure-note"><ShieldCheck size={14} /> bcrypt-hashed passwords · every new account is a trader</div>
    </form>
  );
}
