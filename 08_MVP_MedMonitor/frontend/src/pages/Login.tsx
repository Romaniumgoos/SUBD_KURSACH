import React, { useEffect, useState } from "react";
import { api, saveSession, Session } from "../api";
import { Field, LangSwitch } from "../ui";
import { getNav, setNav, t } from "../i18n";

export default function Login({ onLogin }: { onLogin: (s: Session) => void }) {
  const [mode, setModeState] = useState<"login" | "register" | "verify" | "forgot" | "setup">(() => {
    const m = getNav("loginMode");
    return m === "register" || m === "verify" || m === "forgot" || m === "setup" ? m : "login";
  });
  const setMode = (m: "login" | "register" | "verify" | "forgot" | "setup") => { setModeState(m); setNav("loginMode", m); };
  const [verifyEmail, setVerifyEmailState] = useState<string>(() => getNav("verifyEmail"));
  const setVerifyEmail = (e: string) => { setVerifyEmailState(e); setNav("verifyEmail", e); };
  useEffect(() => { api<{ needed: boolean }>("/setup").then(r => { if (r.needed) setMode("setup"); }).catch(() => {}); }, []);
  const [info, setInfo] = useState("");
  const [f, setF] = useState<Record<string, string>>({ role: "PATIENT" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const regRole = f.role || "PATIENT";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setInfo(""); setBusy(true);
    try {
      if (mode === "forgot") {
        const r = await api("/auth/forgot", { body: { email: f.email } });
        setInfo(r.message); return;
      }
      if (mode === "verify") {
        const email = (verifyEmail || f.email || "").trim();
        const r = await api("/auth/verify-email", { body: { email, code: (f.code || "").trim() } });
        setInfo(r.message);
        setVerifyEmail("");
        setMode("login");
        setF({ role: "PATIENT", username: f.username || "" });
        return;
      }
      if (mode === "register") {
        if (f.password !== f.password2) { setError(t("Пароли не совпадают")); return; }
        const r = await api("/auth/register", { body: { ...f, role: regRole } });
        if (r.needsVerify) {
          setVerifyEmail(r.email || f.email || "");
          setInfo(r.message);
          setF({ ...f, code: "" });
          setMode("verify");
          return;
        }
        setInfo(r.message);
        setMode("login");
        setF({ role: "PATIENT", username: f.username });
        return;
      }
      if (mode === "setup") {
        if (f.password !== f.password2) { setError(t("Пароли не совпадают")); return; }
        await api("/setup", { body: { ...f, relation: "глава семьи" } });
      }
      const s = await api<Session>("/auth/login", { body: { username: f.username, password: f.password } });
      saveSession(s); onLogin(s);
    } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }

  async function resendCode() {
    const email = (verifyEmail || f.email || "").trim();
    if (!email) { setError(t("Укажите адрес электронной почты")); return; }
    setError(""); setInfo(""); setBusy(true);
    try {
      const r = await api("/auth/resend-code", { body: { email } });
      setInfo(r.message);
    } catch (err: any) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <div className="login-page">
      <div className="login-brand">
        <div className="logo big">♥</div>
        <h1>MedMonitor Home</h1>
        <p>{t("Семейный мониторинг здоровья: заботится о близких, пока вы заняты")}</p>
        <ul>
          <li>{t("Смарт-часы, тонометр и глюкометр передают показатели сами — без тетрадок")}</li>
          <li>{t("Система отслеживает тревожные отклонения показателей и напоминает о приеме лекарств")}</li>
          <li>{t("Напоминает о лекарствах и следит, чтобы они не заканчивались в аптечке")}</li>
          <li>{t("Если человек не ответил — сообщит родным, при опасности — сразу семейному врачу")}</li>
        </ul>
      </div>
      <form className="login-card" onSubmit={submit}>
        <div className="lang-corner"><LangSwitch /></div>
        {mode !== "setup" && mode !== "forgot" && mode !== "verify" && (
          <div className="tabs" style={{ marginTop: 18 }}>
            <button type="button" className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setError(""); }}>{t("Вход")}</button>
            <button type="button" className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setError(""); setInfo(""); }}>{t("Регистрация")}</button>
          </div>
        )}
        <h2>{mode === "forgot" ? t("Восстановление пароля") : mode === "verify" ? t("Подтверждение e-mail") : mode === "setup" ? t("Создание семьи") : mode === "register" ? t("Регистрация") : t("Вход")}</h2>
        {mode === "verify" ? <>
          <p className="muted">{t("На почту {0} отправлен 6-значный код подтверждения. Введите его ниже:", verifyEmail || f.email || "—")}</p>
          {!verifyEmail && <Field label={t("Электронная почта")}><input type="email" value={f.email || ""} onChange={set("email")} required /></Field>}
          <Field label={t("Код подтверждения (6 цифр)")}>
            <input
              inputMode="numeric"
              maxLength={6}
              value={f.code || ""}
              onChange={e => setF({ ...f, code: e.target.value.replace(/\D/g, "").slice(0, 6) })}
              placeholder="123456"
              required
              autoFocus
              style={{ letterSpacing: "0.28em", fontFamily: "var(--font-mono)", fontSize: 18, textAlign: "center" }}
            />
          </Field>
        </> : mode === "setup" ? <>
          <p className="muted">{t("Первый запуск: в системе еще нет главы семьи. Создайте свою учетную запись — затем добавите родных и пригласите семейного врача по e-mail.")}</p>
          <div className="grid2"><Field label={t("Фамилия")}><input value={f.lastName || ""} onChange={set("lastName")} required /></Field>
            <Field label={t("Имя")}><input value={f.firstName || ""} onChange={set("firstName")} required /></Field>
            <Field label={t("Дата рождения")}><input type="date" value={f.birthDate || ""} onChange={set("birthDate")} required /></Field>
            <Field label={t("Пол")}><select value={f.gender || ""} onChange={set("gender")} required><option value="">—</option><option value="F">{t("Женский")}</option><option value="M">{t("Мужской")}</option></select></Field>
            <Field label="E-mail"><input type="email" value={f.email || ""} onChange={set("email")} required /></Field>
            <Field label={t("Логин")}><input value={f.username || ""} onChange={set("username")} required minLength={3} /></Field>
            <Field label={t("Пароль")}><input type="password" value={f.password || ""} onChange={set("password")} required minLength={8} /></Field>
            <Field label={t("Повторите пароль")}><input type="password" value={f.password2 || ""} onChange={set("password2")} required /></Field></div>
        </> : mode === "register" ? <>
          <p className="muted small">{regRole === "ADMIN"
            ? t("Создаётся новая семья с уникальным кодом для приглашения родных и врача. Вход открывается сразу.")
            : regRole === "DOCTOR"
            ? t("Заявка врача на подключение к семье по её коду. Вход откроется после подтверждения главой семьи.")
            : t("Заявка на присоединение к семье по коду от главы семьи. Вход откроется после подтверждения.")}</p>
          <Field label={t("Роль")}><select value={regRole} onChange={set("role")}>
            <option value="PATIENT">{t("Пациент (член семьи)")}</option>
            <option value="DOCTOR">{t("Семейный врач")}</option>
            <option value="ADMIN">{t("Глава семьи (создать новую семью)")}</option>
          </select></Field>
          <div className="grid2"><Field label={t("Фамилия")}><input value={f.lastName || ""} onChange={set("lastName")} required /></Field>
            <Field label={t("Имя")}><input value={f.firstName || ""} onChange={set("firstName")} required /></Field>
            {regRole === "ADMIN" ? <Field label={t("Название семьи")}><input value={f.familyName || ""} onChange={set("familyName")} placeholder={t("Например, Семья Ивановых")} /></Field>
              : <Field label={t("Код семьи")}><input value={f.familyCode || ""} onChange={set("familyCode")} placeholder="ROGAL-2026" required /></Field>}
            <Field label={t("Телефон")}><input value={f.phone || ""} onChange={set("phone")} placeholder="+375291234567" /></Field>
            {regRole === "DOCTOR" ? <>
              <Field label={t("Специализация")}><input value={f.specialization || ""} onChange={set("specialization")} placeholder={t("Терапевт")} required /></Field>
              <Field label={t("Номер лицензии")}><input value={f.license || ""} onChange={set("license")} placeholder="BY-123456" required /></Field>
            </> : <>
              <Field label={t("Дата рождения")}><input type="date" value={f.birthDate || ""} onChange={set("birthDate")} required /></Field>
              <Field label={t("Пол")}><select value={f.gender || ""} onChange={set("gender")} required><option value="">—</option><option value="F">{t("Женский")}</option><option value="M">{t("Мужской")}</option></select></Field>
            </>}
            <Field label="E-mail"><input type="email" value={f.email || ""} onChange={set("email")} required /></Field>
            <Field label={t("Логин")}><input value={f.username || ""} onChange={set("username")} required minLength={3} /></Field>
            <Field label={t("Пароль")}><input type="password" value={f.password || ""} onChange={set("password")} required minLength={8} /></Field>
            <Field label={t("Повторите пароль")}><input type="password" value={f.password2 || ""} onChange={set("password2")} required /></Field></div>
        </> : mode === "forgot" ? <>
          <p className="muted">{t("Укажите адрес электронной почты учетной записи. Мы отправим ссылку для установки нового пароля (действует 30 минут).")}</p>
          <Field label={t("Электронная почта")}><input type="email" value={f.email || ""} onChange={set("email")} required autoFocus /></Field>
        </> : <>
          <Field label={t("Логин или e-mail")}><input value={f.username || ""} onChange={set("username")} required autoFocus /></Field>
          <Field label={t("Пароль")}><input type="password" value={f.password || ""} onChange={set("password")} required /></Field>
        </>}
        {error && <div className="alert-box">{error}</div>}
        {info && <div className="ok-box">{info}</div>}
        <button className="btn primary wide" disabled={busy}>{mode === "login" ? t("Войти") : mode === "verify" ? t("Подтвердить код") : mode === "setup" ? t("Создать семью и войти") : mode === "register" ? (regRole === "ADMIN" ? t("Создать семью") : t("Отправить заявку")) : t("Отправить ссылку")}</button>
        {mode === "verify" && <button type="button" className="btn wide" style={{ marginTop: 8 }} disabled={busy} onClick={resendCode}>{t("Отправить код повторно")}</button>}
        {mode === "login" && <div className="row between" style={{ marginTop: 10 }}>
          <a className="small" onClick={() => { setMode("forgot"); setError(""); }}>{t("Забыли пароль?")}</a>
          <a className="small" onClick={() => { setVerifyEmail(""); setMode("verify"); setError(""); setInfo(""); }}>{t("Ввести код подтверждения")}</a>
        </div>}
        {(mode === "forgot" || mode === "verify") && <a className="small center block" onClick={() => { setMode("login"); setError(""); setInfo(""); }}>{t("← Вернуться ко входу")}</a>}
        <p className="muted small center">{t("Медицинские данные защищены в соответствии с Законом Республики Беларусь «О защите персональных данных»")}</p>
      </form>
    </div>
  );
}

// Установка нового пароля по ссылке из письма (#/reset?token=…)
export function ResetPassword({ token, done, invite }: { token: string; done: () => void; invite?: boolean }) {
  const [p1, setP1] = useState(""), [p2, setP2] = useState("");
  const [error, setError] = useState(""), [ok, setOk] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError("");
    if (p1 !== p2) { setError(t("Пароли не совпадают")); return; }
    try { await api("/auth/reset", { body: { token, password: p1 } }); setOk(true); }
    catch (err: any) { setError(err.message); }
  }
  return <div className="login-page single">
    <form className="login-card" onSubmit={submit}>
      <h2>{invite ? t("Добро пожаловать в MedMonitor Home") : t("Новый пароль")}</h2>
      {invite && !ok && <p className="muted">{t("Вас пригласили в семью. Придумайте пароль — затем войдите со своим логином из письма.")}</p>}
      {ok ? <>
        <div className="ok-box">{invite ? t("Пароль задан, регистрация завершена. Войдите со своим логином.") : t("Пароль изменен. Все прежние сеансы входа завершены.")}</div>
        <button type="button" className="btn primary wide" onClick={done}>{t("Перейти ко входу")}</button>
      </> : <>
        <Field label={t("Новый пароль")}><input type="password" value={p1} onChange={e => setP1(e.target.value)} required minLength={8} autoFocus /></Field>
        <Field label={t("Повторите пароль")}><input type="password" value={p2} onChange={e => setP2(e.target.value)} required /></Field>
        <p className="muted small">{t("Не короче 8 символов, должен содержать буквы и цифры.")}</p>
        {error && <div className="alert-box">{error}</div>}
        <button className="btn primary wide">{t("Сохранить пароль")}</button>
      </>}
    </form>
  </div>;
}
