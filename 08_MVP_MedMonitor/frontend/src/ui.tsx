import React, { createContext, useContext, useState } from "react";
import { STATUS_RU } from "./api";
import { t, lang, setLang } from "./i18n";

export const Card = ({ title, actions, children, className = "" }:
  { title?: string; actions?: React.ReactNode; children: React.ReactNode; className?: string }) => (
  <section className={"card " + className}>
    {(title || actions) && <header className="card-head"><h3>{title}</h3><div className="row gap">{actions}</div></header>}
    {children}
  </section>
);

export const Badge = ({ value }: { value: string }) =>
  <span className={"badge b-" + value.toLowerCase()}>{STATUS_RU[value] || value}</span>;

export const Stat = ({ label, value, hint, tone = "" }: { label: string; value: React.ReactNode; hint?: React.ReactNode; tone?: string }) => (
  <div className={"stat " + tone}><div className="stat-label">{label}</div><div className="stat-value">{value}</div>{hint && <div className="stat-hint">{hint}</div>}</div>
);

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="modal-bg" onMouseDown={onClose}>
      <div className="modal" onMouseDown={e => e.stopPropagation()}>
        <header className="card-head"><h3>{title}</h3><button className="btn ghost" onClick={onClose}>✕</button></header>
        {children}
      </div>
    </div>
  );
}

// Таблица с сортировкой по заголовкам колонок (сортировку выполняет сервер)
export interface Col<T> { key: string; title: string; render: (r: T) => React.ReactNode; sort?: string; width?: string }
export function DataTable<T>({ cols, rows, sort, onSort, empty = t("Нет данных") }:
  { cols: Col<T>[]; rows: T[]; sort?: { key: string; dir: "asc" | "desc" }; onSort?: (k: string) => void; empty?: string }) {
  return (
    <div className="table-wrap"><table>
      <thead><tr>{cols.map(c => (
        <th key={c.key} style={{ width: c.width }} className={c.sort ? "sortable" : ""} onClick={() => c.sort && onSort?.(c.sort)}>
          {c.title}{c.sort && sort?.key === c.sort ? (sort.dir === "asc" ? " ▲" : " ▼") : ""}
        </th>))}</tr></thead>
      <tbody>
        {rows.length === 0 && <tr><td colSpan={cols.length} className="muted center">{empty}</td></tr>}
        {rows.map((r, i) => <tr key={i}>{cols.map(c => <td key={c.key}>{c.render(r)}</td>)}</tr>)}
      </tbody>
    </table></div>
  );
}

export function useSort(initial: string, dir: "asc" | "desc" = "asc") {
  const [sort, setSort] = useState({ key: initial, dir });
  const toggle = (k: string) => setSort(s => ({ key: k, dir: s.key === k && s.dir === "asc" ? "desc" : "asc" }));
  return { sort, toggle, qs: `sort=${sort.key}&dir=${sort.dir}` };
}

// Всплывающие уведомления
const ToastCtx = createContext<(msg: string, err?: boolean) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastHost({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string; err?: boolean }[]>([]);
  const push = (msg: string, err?: boolean) => {
    const id = Date.now() + Math.random();
    setItems(x => [...x, { id, msg, err }]);
    setTimeout(() => setItems(x => x.filter(it => it.id !== id)), 3500);
  };
  return <ToastCtx.Provider value={push}>{children}
    <div className="toasts">{items.map(it => <div key={it.id} className={"toast " + (it.err ? "err" : "")}>{it.msg}</div>)}</div>
  </ToastCtx.Provider>;
}

// Переключатель языка интерфейса (русский / английский)
export function LangSwitch() {
  return <div className="lang-switch" role="group" aria-label="Language">
    <button className={lang === "ru" ? "on" : ""} onClick={() => lang !== "ru" && setLang("ru")}>RU</button>
    <button className={lang === "en" ? "on" : ""} onClick={() => lang !== "en" && setLang("en")}>EN</button>
  </div>;
}
