// Общие компоненты интерфейса: SVG-иконки, карточки, KPI-плитки, бейджи,
// сортируемая таблица, модальные окна (с поддержкой Esc), уведомления и RU/EN.
import React, { createContext, useContext, useEffect, useState } from "react";
import { download, STATUS_RU } from "./api";
import { Lang, lang, setLang, t } from "./i18n";

export function NavIcon({ name }: { name: string }) {
  const s = { width: 17, height: 17, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.9, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  switch (name) {
    case "families":
    case "family": return <svg {...s}><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>;
    case "rates": return <svg {...s}><circle cx="12" cy="12" r="9"/><path d="M14.5 9a2.5 2.5 0 0 0-5 0c0 2 5 2 5 4a2.5 2.5 0 0 1-5 0M12 6v12"/></svg>;
    case "assistant": return <svg {...s}><path d="M12 3l2.2 4.8L19 10l-4.8 2.2L12 17l-2.2-4.8L5 10l4.8-2.2z"/></svg>;
    case "alerts": return <svg {...s}><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>;
    case "pharmacy": return <svg {...s}><path d="M9 3h6"/><path d="M10 3v4l-4.5 7.5A4 4 0 0 0 9 20h6a4 4 0 0 0 3.5-5.5L14 7V3"/><path d="M12 12v4M10 14h4"/></svg>;
    case "analytics": return <svg {...s}><path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/></svg>;
    case "members": return <svg {...s}><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><path d="M20 8v6M23 11h-6"/></svg>;
    case "devices": return <svg {...s}><rect x="7" y="6" width="10" height="12" rx="3"/><path d="M9 6V3h6v3M9 18v3h6v-3"/><path d="M10 12h1.5l1-2 1.5 4 1-2H16"/></svg>;
    case "products": return <svg {...s}><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h10M7 12h10M7 16h6"/></svg>;
    case "users": return <svg {...s}><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>;
    case "audit": return <svg {...s}><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>;
    case "outbox": return <svg {...s}><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>;
    case "today": return <svg {...s}><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>;
    case "diary": return <svg {...s}><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>;
    case "meds": return <svg {...s}><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M9 8h6M12 11v6M9 14h6"/></svg>;
    case "labs": return <svg {...s}><path d="M9 3h6M10 3v5l-5 9a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-9V3"/></svg>;
    case "tips": return <svg {...s}><path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7c.7.6 1 1.3 1 2.3h6c0-1 .3-1.7 1-2.3A7 7 0 0 0 12 2z"/></svg>;
    case "mine": return <svg {...s}><path d="M12 21s-7-4.5-9-9.5A5.5 5.5 0 0 1 12 6a5.5 5.5 0 0 1 9 5.5c-2 5-9 9.5-9 9.5z"/></svg>;
    case "security": return <svg {...s}><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>;
    default: return <svg {...s}><circle cx="12" cy="12" r="4"/></svg>;
  }
}

export function Card({ title, actions, children }: { title?: React.ReactNode; actions?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && <header className="card-head">{title && <h3>{title}</h3>}<div className="row gap">{actions}</div></header>}
      {children}
    </section>
  );
}

export function Badge({ value }: { value: string }) {
  return <span className={"badge b-" + (value || "").toLowerCase()}><i className="bdot" />{STATUS_RU[value] || value}</span>;
}

export function Stat({ label, value, hint, tone = "" }: { label: string; value: string | number; hint?: React.ReactNode; tone?: string }) {
  return (
    <div className={"stat " + tone}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="modal-bg" onMouseDown={e => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <header className="card-head"><h3>{title}</h3><button className="btn ghost small" onClick={onClose} aria-label="Close">✕</button></header>
        {children}
      </div>
    </div>
  );
}

export interface Col<T> { key: string; title: string; sort?: string; render: (row: T) => React.ReactNode }

export function DataTable<T>({ rows, cols, sort, onSort, empty = t("Ничего не найдено") }:
  { rows: T[]; cols: Col<T>[]; sort?: { key: string; dir: string }; onSort?: (k: string) => void; empty?: string }) {
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{cols.map(c => (
          <th key={c.key} className={c.sort && onSort ? "sortable" : ""} onClick={() => c.sort && onSort?.(c.sort)}>
            {c.title}{c.sort && sort?.key === c.sort ? (sort.dir === "asc" ? " ▲" : " ▼") : ""}
          </th>
        ))}</tr></thead>
        <tbody>{rows.length === 0 ? <tr><td colSpan={cols.length} className="muted center pad">{empty}</td></tr>
          : rows.map((r, i) => <tr key={(r as any).id ?? (r as any).ID ?? i}>{cols.map(c => <td key={c.key}>{c.render(r)}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}

export function useSort(defKey: string, defDir: "asc" | "desc" = "asc") {
  const [sort, setSort] = useState({ key: defKey, dir: defDir });
  const toggle = (k: string) => setSort(s => ({ key: k, dir: s.key === k && s.dir === "asc" ? "desc" : "asc" }));
  return { sort, toggle, qs: `sort=${sort.key}&dir=${sort.dir}` };
}

const ToastCtx = createContext<(msg: string, err?: boolean) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastHost({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string; err?: boolean }[]>([]);
  const push = (msg: string, err?: boolean) => {
    const id = Date.now() + Math.random();
    setItems(x => [...x, { id, msg, err }]);
    setTimeout(() => setItems(x => x.filter(i => i.id !== id)), 4500);
  };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts">{items.map(i => <div key={i.id} className={i.err ? "toast err" : "toast"}>{i.msg}</div>)}</div>
    </ToastCtx.Provider>
  );
}

export function LangSwitch() {
  return (
    <div className="lang-switch" title="Interface language">
      <button type="button" className={lang === "ru" ? "on" : ""} onClick={() => lang !== "ru" && setLang("ru")}>RU</button>
      <button type="button" className={lang === "en" ? "on" : ""} onClick={() => lang !== "en" && setLang("en")}>EN</button>
    </div>
  );
}

export function ReportBar({ url, filePrefix, label }: { url: string; filePrefix: string; label?: string }) {
  const [repLang, setRepLang] = useState<Lang>(lang);
  const toast = useToast();
  const dl = async (fmt: "pdf" | "docx" | "xlsx") => {
    const sep = url.includes("?") ? "&" : "?";
    try { await download(`${url}${sep}format=${fmt}&lang=${repLang}`, `${filePrefix}_${repLang}.${fmt}`); }
    catch (e: any) { toast(e.message, true); }
  };
  return (
    <div className="report-bar">
      {label && <span className="muted small">{label}</span>}
      <div className="lang-switch compact" title={t("Язык отчета:")}>
        <button type="button" className={repLang === "ru" ? "on" : ""} onClick={() => setRepLang("ru")}>RU</button>
        <button type="button" className={repLang === "en" ? "on" : ""} onClick={() => setRepLang("en")}>EN</button>
      </div>
      {(["pdf", "docx", "xlsx"] as const).map(fmt => (
        <button key={fmt} type="button" className="btn small" onClick={() => dl(fmt)}>{fmt.toUpperCase()}</button>
      ))}
    </div>
  );
}
