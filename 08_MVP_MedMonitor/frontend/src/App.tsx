import React, { useEffect, useState } from "react";
import { api, loadSession, logout, Session, Role, statusLabel, subscribeEvents } from "./api";
import { LangSwitch, NavIcon, ToastHost, useToast } from "./ui";
import Login, { ResetPassword } from "./pages/Login";
import { Outbox, Security } from "./pages/Extra";
import { Medications, PatientToday } from "./pages/Care";
import { Alerts, FamilyBoard, MemberCard, Members } from "./pages/Family";
import { Pharmacy, Products, Rates } from "./pages/Pharmacy";
import { Analytics } from "./pages/Analytics";
import { Audit, Devices, Families, Users } from "./pages/Admin";
import { Labs, VitalsDiary } from "./pages/Vitals";
import { clearNav, getNav, locale, setNav, t, tName, tServer, useLang } from "./i18n";

type Page = { id: string; title: string };
// SUPERADMIN — администратор системы, ADMIN — глава семьи, DOCTOR — семейный врач, PATIENT — член семьи
const MENU: Record<Role, Page[]> = {
  SUPERADMIN: [{ id: "families", title: "Семьи" }, { id: "users", title: "Пользователи" },
    { id: "products", title: "Справочник лекарств" }, { id: "rates", title: "Курсы валют" },
    { id: "audit", title: "Журнал аудита" }, { id: "outbox", title: "Почта" }],
  ADMIN: [{ id: "family", title: "Семья" },
    { id: "alerts", title: "Оповещения" }, { id: "pharmacy", title: "Аптечка" },
    { id: "analytics", title: "Аналитика" }, { id: "members", title: "Члены семьи" },
    { id: "devices", title: "Устройства" }, { id: "products", title: "Справочник лекарств" },
    { id: "users", title: "Пользователи" }, { id: "audit", title: "Журнал аудита" }, { id: "outbox", title: "Почта" }],
  DOCTOR: [{ id: "family", title: "Мои пациенты" }, { id: "alerts", title: "Оповещения" },
    { id: "analytics", title: "Аналитика" }],
  PATIENT: [{ id: "today", title: "Сегодня" }, { id: "diary", title: "Дневник здоровья" },
    { id: "meds", title: "Лекарства" }, { id: "labs", title: "Анализы" },
    { id: "pharmacy", title: "Аптечка" }],
};
const MY: Page = { id: "mine", title: "Мое здоровье" };
const SECURITY: Page = { id: "security", title: "Безопасность" };

export default function App() {
  useLang();
  const tokenFromHash = () => location.hash.startsWith("#/reset") ? new URLSearchParams(location.hash.split("?")[1] || "").get("token") : null;
  const [reset, setReset] = useState(tokenFromHash);
  useEffect(() => {
    const on = () => setReset(tokenFromHash());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  const invite = location.hash.includes("invite=1");
  if (reset) return <ToastHost><ResetPassword token={reset} invite={invite} done={() => { location.hash = ""; setReset(null); }} /></ToastHost>;
  return <ToastHost><Main /></ToastHost>;
}

function Main() {
  const [session, setSession] = useState<Session | null>(loadSession());
  const [page, setPage] = useState<string>("");
  const [member, setMember] = useState<number | null>(null);
  const [me, setMe] = useState<{ fullName: string; relation: string; memberId: number | null }>({ fullName: "", relation: "", memberId: null });
  const [cartCount, setCartCount] = useState(0);
  const [unread, setUnread] = useState(0);
  const [tick, setTick] = useState(0);   // новое событие → обновить экраны
  const role = session?.user.role;
  const toast = useToast();

  useEffect(() => {
    if (!session) return;
    const saved = getNav("page");
    const allowed = !!saved && (MENU[session.user.role].some(m => m.id === saved) || saved === "security" || (session.user.role === "ADMIN" && saved === "mine"));
    const nextPage = allowed ? saved : MENU[session.user.role][0].id;
    setPage(nextPage);
    if (allowed) {
      const mId = Number(getNav("member"));
      if (mId > 0) setMember(mId);
    } else {
      setNav("member", "");
    }
    api("/auth/me").then(m => setMe({ fullName: m.fullName || "", relation: m.relation || "", memberId: m.memberId || null })).catch(() => {});
  }, [session]);
  const refreshCart = () => { if (role === "PATIENT" || role === "ADMIN") api("/cart").then(c => setCartCount(c.items.reduce((a: number, i: any) => a + i.quantity, 0))).catch(() => {}); };
  useEffect(() => { refreshCart(); }, [role]);
  // события в реальном времени (PostgreSQL LISTEN/NOTIFY → Server-Sent Events)
  useEffect(() => {
    if (!role) return;
    return subscribeEvents(e => {
      setTick(n => n + 1);
      if (e.type === "reminder") { toast(t("Напоминание. ") + tServer(e.message)); return; }
      setUnread(n => n + 1);
      const who = role === "PATIENT" || !e.patientName ? "" : `${tName(e.patientName)}: `;
      const esc = e.type === "escalation" ? t("Эскалация. ") : "";
      toast(`${e.level === "CRITICAL" ? "⚠ " : ""}${esc}${who}${tServer(e.message)}`, e.level === "CRITICAL" || e.level === "HIGH");
    });
  }, [role]);

  if (!session || !role) return <Login onLogin={setSession} />;
  const menu = [...MENU[role], ...(role === "ADMIN" && me.memberId ? [MY] : []), SECURITY];
  const go = (id: string) => { setMember(null); setNav("member", ""); setPage(id); setNav("page", id); if (id === "alerts" || id === "today") setUnread(0); };
  const open = (id: number) => { setMember(id); setNav("member", String(id)); };
  const current = menu.find(p => p.id === page);
  const pid = role === "PATIENT" ? session.user.pid! : me.memberId!;

  let content: React.ReactNode = null;
  if (member) content = <MemberCard id={member} role={role} refresh={tick} onCart={refreshCart} />;
  else switch (page) {
    case "family": content = <FamilyBoard role={role} open={open} refresh={tick} />; break;
    case "alerts": content = <Alerts role={role} open={open} refresh={tick} />; break;
    case "pharmacy": content = <Pharmacy role={role} onCart={refreshCart} cartCount={cartCount} />; break;
    case "analytics": content = <Analytics role={role} />; break;
    case "members": content = <Members open={open} />; break;
    case "devices": content = <Devices />; break;
    case "products": content = <Products role={role} />; break;
    case "families": content = <Families />; break;
    case "rates": content = role === "SUPERADMIN" ? <Rates /> : null; break;
    case "users": content = <Users isSuper={role === "SUPERADMIN"} />; break;
    case "audit": content = <Audit />; break;
    case "outbox": content = <Outbox />; break;
    case "security": content = <Security />; break;
    case "mine": content = <MemberCard id={pid} role={role} refresh={tick} onCart={refreshCart} />; break;
    case "today": content = <PatientToday patientId={pid} go={go} refresh={tick} onCart={refreshCart} />; break;
    case "diary": content = <VitalsDiary patientId={pid} role={role} refresh={tick} />; break;
    case "meds": content = <Medications patientId={pid} role={role} refresh={tick} />; break;
    case "labs": content = <Labs patientId={pid} role={role} refresh={tick} />; break;
  }

  const alertsPage = role === "PATIENT" ? "today" : "alerts";
  return (
      <div className="layout">
        <aside className="sidebar">
          <div className="brand"><div className="logo">♥</div><div><b>MedMonitor Home</b><small>{t("семейный мониторинг здоровья")}</small></div></div>
          <nav>{menu.map(p => (
            <button key={p.id} className={page === p.id && !member ? "active" : ""} onClick={() => go(p.id)}>
              <span className="ico"><NavIcon name={p.id} /></span>{t(p.title)}{p.id === "pharmacy" && cartCount > 0 && <span className="pill">{cartCount}</span>}
              {p.id === alertsPage && unread > 0 && <span className="pill danger-pill">{unread}</span>}
            </button>))}
          </nav>
          <div className="me">
            <div className="avatar">{(tName(me.fullName || session.user.name))[0]}</div>
            <div><b>{tName(me.fullName || session.user.name)}</b><small>{statusLabel(role)}{me.relation && role === "PATIENT" ? ` · ${t(me.relation)}` : ""}</small></div>
            <button className="btn ghost small" title={t("Выйти")} onClick={async () => { clearNav(); await logout(); setSession(null); }}>{t("Выход")}</button>
          </div>
        </aside>
        <main>
          <header className="topbar">
            <div className="row gap center-v">
              {member && <button className="btn small" onClick={() => { setMember(null); setNav("member", ""); }}>← {t("К списку")}</button>}
              <h2>{member ? <><a onClick={() => { setMember(null); setNav("member", ""); }}>{current ? t(current.title) : ""}</a> {t("/ Карточка члена семьи")}</> : (current ? t(current.title) : "")}</h2>
            </div>
            <div className="row gap center-v">
              <span className="live-pill" title="Server-Sent Events"><i />{t("Live")}</span>
              <span className="muted small topdate">{new Date().toLocaleDateString(locale(), { weekday: "short", day: "numeric", month: "long", year: "numeric" })}</span>
              <LangSwitch />
            </div>
          </header>
          <div className="content">{content}</div>
        </main>
      </div>
  );
}
