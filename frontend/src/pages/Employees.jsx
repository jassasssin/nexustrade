import React, { useCallback, useEffect, useRef, useState } from "react";
import { Search, Plus, Pencil, Trash2, Users, UserCheck, Plane, Building2, AlertCircle, ShieldAlert, X } from "lucide-react";
import { api } from "../api";
import { fmtDate } from "../format";
import { Avatar, Badge, Empty, Modal, Skeleton, useToast } from "../components/ui";

const POSITIONS = ["Head of Desk", "Senior Trader", "Trader", "Market Maker", "Risk Analyst", "Compliance Officer", "Quant Developer", "Software Engineer", "Operations Analyst"];
const DESKS = ["Equities", "Derivatives", "Risk", "Compliance", "Technology", "Operations"];
const DESK_COLOR = { Equities: "#4cc9f0", Derivatives: "#8b7bff", Risk: "#ffb547", Compliance: "#ff7aa8", Technology: "#2de2c0", Operations: "#6ea8fe" };

const NAME_RE = /^[A-Za-z][A-Za-z .'\-]{1,59}$/;
const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;
const PHONE_RE = /^\+?[0-9][0-9 \-]{6,18}$/;

export function validateEmployee(f) {
  const e = {};
  const name = f.name.trim().replace(/\s+/g, " ");
  if (!name) e.name = "Name is required";
  else if (!NAME_RE.test(name)) e.name = "Use 2–60 letters (spaces, . ' - allowed)";
  if (!f.email.trim()) e.email = "Email is required";
  else if (!EMAIL_RE.test(f.email.trim())) e.email = "Enter a valid email address";
  if (!f.position) e.position = "Choose a position";
  if (!f.desk) e.desk = "Choose a desk";
  if (f.phone.trim() && !PHONE_RE.test(f.phone.trim())) e.phone = "Enter a valid phone number";
  return e;
}

function Field({ k, label, children, full, error }) {
  return (
    <div className={`field ${full ? "full" : ""}`}>
      <label htmlFor={`emp-${k}`}>{label}</label>
      {children}
      {error && <div className="field-error" data-testid={`emp-${k}-error`}><AlertCircle size={13} />{error}</div>}
    </div>
  );
}

const EMPTY = { name: "", email: "", position: "", desk: "", status: "Active", phone: "" };

function EmployeeForm({ mode, initial, onClose, onSaved }) {
  const toast = useToast();
  const [f, setF] = useState(initial ? { ...EMPTY, ...initial, phone: initial.phone || "" } : EMPTY);
  const [touched, setTouched] = useState({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const errors = validateEmployee(f);
  const shown = (k) => (touched[k] || touched.__submit) && errors[k];
  const set = (k) => (e) => { setF((x) => ({ ...x, [k]: e.target.value })); setErr(""); };
  const blur = (k) => () => setTouched((t) => ({ ...t, [k]: true }));

  async function submit(ev) {
    ev.preventDefault();
    setTouched({ name: 1, email: 1, position: 1, desk: 1, phone: 1, __submit: 1 });
    if (Object.keys(errors).length) return;
    setBusy(true);
    setErr("");
    const body = {
      name: f.name.trim().replace(/\s+/g, " "), email: f.email.trim().toLowerCase(),
      position: f.position, desk: f.desk, status: f.status, phone: f.phone.trim() || null,
    };
    try {
      let saved;
      if (mode === "add") saved = await api.addEmployee(body);
      else {
        const changes = Object.fromEntries(Object.entries(body).filter(([k, v]) => (initial[k] ?? null) !== v));
        if (!Object.keys(changes).length) { toast("info", "Nothing to update", "No fields were changed."); onClose(); return; }
        saved = await api.updateEmployee(initial.id, changes);
      }
      toast("success", mode === "add" ? "Employee added" : "Employee updated", saved.name);
      onSaved(saved, mode);
    } catch (e) {
      setErr(e.message);
    } finally { setBusy(false); }
  }

  return (
    <Modal
      title={mode === "add" ? "Add employee" : "Edit employee"}
      subtitle={mode === "add" ? "Create a new record in the exchange staff directory." : `Update details for ${initial.name}.`}
      onClose={onClose} testid={`employee-modal-${mode}`}
    >
      <form onSubmit={submit} noValidate data-testid="employee-form">
        {err && <div className="alert error" role="alert" data-testid="emp-form-error"><AlertCircle /><span>{err}</span></div>}
        <div className="form-grid">
          <Field k="name" label="Full name" full error={shown("name") && errors["name"]}>
            <input id="emp-name" className={`input ${shown("name") ? "invalid" : ""}`} value={f.name} onChange={set("name")} onBlur={blur("name")} placeholder="e.g. Jordan Ellis" data-testid="emp-name" autoFocus />
          </Field>
          <Field k="email" label="Work email" full error={shown("email") && errors["email"]}>
            <input id="emp-email" type="email" className={`input ${shown("email") ? "invalid" : ""}`} value={f.email} onChange={set("email")} onBlur={blur("email")} placeholder="jordan.ellis@nexustrade.com" data-testid="emp-email" />
          </Field>
          <Field k="position" label="Position" error={shown("position") && errors["position"]}>
            <select id="emp-position" className={`select ${shown("position") ? "invalid" : ""}`} value={f.position} onChange={set("position")} onBlur={blur("position")} data-testid="emp-position">
              <option value="">Select…</option>{POSITIONS.map((p) => <option key={p}>{p}</option>)}
            </select>
          </Field>
          <Field k="desk" label="Desk" error={shown("desk") && errors["desk"]}>
            <select id="emp-desk" className={`select ${shown("desk") ? "invalid" : ""}`} value={f.desk} onChange={set("desk")} onBlur={blur("desk")} data-testid="emp-desk">
              <option value="">Select…</option>{DESKS.map((d) => <option key={d}>{d}</option>)}
            </select>
          </Field>
          <Field k="phone" label="Phone (optional)" error={shown("phone") && errors["phone"]}>
            <input id="emp-phone" className={`input ${shown("phone") ? "invalid" : ""}`} value={f.phone} onChange={set("phone")} onBlur={blur("phone")} placeholder="+91 98765 43210" data-testid="emp-phone" />
          </Field>
          <Field k="status" label="Status" error={shown("status") && errors["status"]}>
            <select id="emp-status" className="select" value={f.status} onChange={set("status")} data-testid="emp-status">
              <option>Active</option><option>On Leave</option>
            </select>
          </Field>
        </div>
        <div className="modal-foot">
          <button type="button" className="btn" onClick={onClose} data-testid="emp-cancel">Cancel</button>
          <button type="submit" className="btn primary" disabled={busy} data-testid="emp-submit">{busy ? "Saving…" : mode === "add" ? "Add employee" : "Save changes"}</button>
        </div>
      </form>
    </Modal>
  );
}

function ConfirmDelete({ emp, onClose, onDeleted }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  async function go() {
    setBusy(true);
    try { await api.deleteEmployee(emp.id); toast("success", "Employee removed", emp.name); onDeleted(emp); }
    catch (e) { toast("error", "Could not delete", e.message); setBusy(false); }
  }
  return (
    <Modal title="Remove employee?" subtitle={`${emp.name} will be removed from the directory. This cannot be undone.`} onClose={onClose} testid="delete-modal">
      <div className="modal-foot">
        <button className="btn" onClick={onClose} data-testid="delete-cancel">Keep</button>
        <button className="btn danger" onClick={go} disabled={busy} data-testid="delete-confirm"><Trash2 /> {busy ? "Removing…" : "Remove"}</button>
      </div>
    </Modal>
  );
}

export default function Employees({ user }) {
  const [search, setSearch] = useState("");
  const [desk, setDesk] = useState("");
  const [list, setList] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null);   // {mode:'add'} | {mode:'edit', emp} | {mode:'delete', emp}
  const [fresh, setFresh] = useState(null);   // id of the row to highlight
  const reqId = useRef(0);

  const load = useCallback(async (q = search, d = desk) => {
    const my = ++reqId.current;
    setLoading(true);
    try {
      const [rows, st] = await Promise.all([api.listEmployees(q.trim(), d), api.employeeStats()]);
      if (my !== reqId.current) return;     // a newer request superseded this one
      setList(rows); setStats(st); setError("");
    } catch (e) { if (my === reqId.current) setError(e.message); }
    finally { if (my === reqId.current) setLoading(false); }
  }, [search, desk]);

  // debounced search / filter
  useEffect(() => {
    const t = setTimeout(() => load(search, desk), search ? 220 : 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, desk]);

  if (user.role !== "admin") {
    return (
      <div className="page"><div className="card denied" data-testid="access-denied">
        <ShieldAlert />
        <h2>Admin access required</h2>
        <p className="muted">The staff directory is only available to administrators. You're signed in as <b>{user.role}</b>.</p>
      </div></div>
    );
  }

  const saved = (emp, mode) => { setModal(null); setFresh(emp.id); load(search, desk); setTimeout(() => setFresh(null), 2500); };
  const deleted = () => { setModal(null); load(search, desk); };
  const count = list ? list.length : 0;

  return (
    <div className="page" data-testid="employees-page">
      <div className="page-head">
        <div><div className="eyebrow">Staff directory</div><h1>Employees</h1><p>The people who run the exchange: desks, risk, compliance and engineering.</p></div>
        <button className="btn primary" onClick={() => setModal({ mode: "add" })} data-testid="add-employee-btn"><Plus /> Add employee</button>
      </div>

      <div className="grid g4" style={{ marginBottom: 16 }}>
        {[
          { l: "Headcount", v: stats?.total, I: Users, t: "stat-total" },
          { l: "Active", v: stats?.active, I: UserCheck, t: "stat-active" },
          { l: "On leave", v: stats?.on_leave, I: Plane, t: "stat-leave" },
          { l: "Desks", v: stats ? Object.keys(stats.by_desk).length : undefined, I: Building2, t: "stat-desks" },
        ].map((k) => (
          <div className="card kpi hover" key={k.t}>
            <div className="label">{k.l}<k.I /></div>
            <div className="value" data-testid={k.t}>{k.v === undefined ? <Skeleton h={28} w={60} /> : k.v}</div>
          </div>
        ))}
      </div>

      <div className="toolbar">
        <div className="input-wrap">
          <Search className="lead" size={16} />
          <input className="input" placeholder="Search employees by name…" value={search} onChange={(e) => setSearch(e.target.value)} data-testid="employee-search" aria-label="Search employees by name" />
          {search && <button className="adorn" onClick={() => setSearch("")} aria-label="Clear search" data-testid="search-clear"><X size={15} /></button>}
        </div>
        <button className={`chip ${desk === "" ? "on" : ""}`} onClick={() => setDesk("")} data-testid="desk-all">All desks</button>
        {DESKS.map((d) => (
          <button key={d} className={`chip ${desk === d ? "on" : ""}`} onClick={() => setDesk(desk === d ? "" : d)} data-testid={`desk-${d}`}>
            <i className="desk-dot" style={{ background: DESK_COLOR[d], margin: 0 }} />{d}
            {stats?.by_desk?.[d] !== undefined && <span className="muted mono" style={{ fontSize: 11 }}>{stats.by_desk[d]}</span>}
          </button>
        ))}
        <span className="muted" style={{ marginLeft: "auto", fontSize: 13 }} data-testid="employee-count" data-loading={loading}>
          {list ? `${count} ${count === 1 ? "employee" : "employees"}` : "Loading…"}
        </span>
      </div>

      <div className="card" data-testid="employee-results">
        {error && <div className="alert error" style={{ margin: 16 }} data-testid="employees-error"><AlertCircle /><span>{error}</span></div>}
        <div className="table-wrap">
          <table className="t" data-testid="employee-table">
            <thead><tr><th>Employee</th><th>Position</th><th>Desk</th><th>Status</th><th>Joined</th><th /></tr></thead>
            <tbody>
              {(list || []).map((e) => (
                <tr key={e.id} className={fresh === e.id ? "enter" : ""} data-testid="employee-row" data-employee-id={e.id}>
                  <td>
                    <div className="cell-person">
                      <Avatar name={e.name} />
                      <div><b data-testid="employee-name">{e.name}</b><span data-testid="employee-email">{e.email}</span></div>
                    </div>
                  </td>
                  <td data-testid="employee-position">{e.position}</td>
                  <td data-testid="employee-desk"><i className="desk-dot" style={{ background: DESK_COLOR[e.desk] }} />{e.desk}</td>
                  <td><Badge tone={e.status === "Active" ? "green" : "amber"} dot data-testid="employee-status">{e.status}</Badge></td>
                  <td className="muted">{fmtDate(e.joined_on)}</td>
                  <td>
                    <div className="row-actions">
                      <button className="btn sm" onClick={() => setModal({ mode: "edit", emp: e })} aria-label={`Edit ${e.name}`} data-testid={`edit-${e.id}`}><Pencil /> Edit</button>
                      <button className="icon-btn" onClick={() => setModal({ mode: "delete", emp: e })} aria-label={`Delete ${e.name}`} data-testid={`delete-${e.id}`}><Trash2 size={14} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {list && list.length === 0 && (
            <Empty icon={Users} title="No employees found" testid="employee-empty"
              text={search ? `Nothing matches “${search}”. Try a different name.` : "No employees in this view."} />
          )}
          {!list && !error && <div style={{ padding: 20, display: "grid", gap: 10 }}>{Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} h={44} />)}</div>}
        </div>
      </div>

      {modal?.mode === "add" && <EmployeeForm mode="add" onClose={() => setModal(null)} onSaved={saved} />}
      {modal?.mode === "edit" && <EmployeeForm mode="edit" initial={modal.emp} onClose={() => setModal(null)} onSaved={saved} />}
      {modal?.mode === "delete" && <ConfirmDelete emp={modal.emp} onClose={() => setModal(null)} onDeleted={deleted} />}
    </div>
  );
}
