import { QrScanner } from "./Extra";
import React, { useEffect, useState } from "react";
import { api, fmtDate } from "../api";
import { Badge, Card, DataTable, Field, Modal, useSort, useToast } from "../ui";
import { t, tLabel } from "../i18n";

export function Users({ isSuper = false }: { isSuper?: boolean }) {
  const [list, setList] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [stFilter, setStFilter] = useState("");
  const [adding, setAdding] = useState(false);
  const [myId, setMyId] = useState(0);
  const [fam, setFam] = useState({ name: "", code: "" });
  const { sort, toggle, qs } = useSort("created", "desc");
  const toast = useToast();
  const load = () => api(`/users?q=${encodeURIComponent(q)}&role=${role}&status=${stFilter}&${qs}`).then(setList).catch(e => toast(e.message, true));
  useEffect(() => { api("/auth/me").then(m => { setMyId(m.user?.sub || 0); setFam({ name: m.familyName || "", code: m.familyCode || "" }); }).catch(() => { }); }, []);
  useEffect(() => { load(); }, [q, role, stFilter, qs]);
  const setActive = async (u: any) => {
    try { await api(`/users/${u.id}/active`, { method: "PATCH", body: { active: !u.isActive } }); toast(u.isActive ? t("Учетная запись заблокирована") : t("Учетная запись разблокирована")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const approve = async (u: any) => {
    try { await api(`/users/${u.id}/approve`, { method: "POST" }); toast(t("Заявка подтверждена: {0} может войти в систему", u.username)); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const toggleRole = async (u: any) => {
    const next = u.role === "ADMIN" ? "PATIENT" : "ADMIN";
    if (!window.confirm(t("Изменить роль {0} на «{1}»?", u.username, next === "ADMIN" ? t("Глава семьи") : t("Член семьи")))) return;
    try { await api(`/users/${u.id}/role`, { method: "PATCH", body: { role: next } }); toast(t("Роль обновлена")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const invite = async (u: any) => {
    try { const r = await api(`/users/${u.id}/invite`, { body: {} }); toast(r.message); load(); } catch (e: any) { toast(e.message, true); }
  };
  const remove = async (u: any) => {
    if (!window.confirm(t("Удалить учетную запись {0}? Связанные данные будут удалены.", u.username))) return;
    try { await api(`/users/${u.id}`, { method: "DELETE" }); toast(t("Учетная запись удалена")); load(); } catch (e: any) { toast(e.message, true); }
  };
  return (
    <Card title={t("Учетные записи пользователей")} actions={<>
      <input className="search" placeholder={t("Логин или e-mail")} value={q} onChange={e => setQ(e.target.value)} />
      <select value={role} onChange={e => setRole(e.target.value)}><option value="">{t("Все роли")}</option>
        {isSuper && <option value="SUPERADMIN">{t("Системный админ")}</option>}
        <option value="ADMIN">{t("Глава семьи")}</option><option value="DOCTOR">{t("Семейный врач")}</option><option value="PATIENT">{t("Члены семьи")}</option></select>
      <select value={stFilter} onChange={e => setStFilter(e.target.value)}><option value="">{t("Все статусы")}</option>
        <option value="pending">{t("Ожидают одобрения")}</option></select>
      {!isSuper && <button className="btn small primary" onClick={() => setAdding(true)}>{t("+ Пригласить врача")}</button>}</>}>
      {fam.code && <div className="ok-box" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, marginBottom: 12 }}>
        <span>{t("Семья «{0}» · Код семьи для регистрации родных и врача:", fam.name || "—")} <b>{fam.code}</b></span>
        <button className="btn small" onClick={() => { navigator.clipboard?.writeText(fam.code); toast(t("Код семьи скопирован")); }}>{t("Копировать")}</button>
      </div>}
      <DataTable sort={sort} onSort={toggle} rows={list} cols={[
        { key: "u", title: t("Логин"), sort: "username", render: u => <><b>{u.username}</b><div className="muted small">{u.email}</div></> },
        { key: "n", title: t("Кто это"), sort: "name", render: u => <>{u.fullName}{isSuper && u.familyName && <div className="muted small">{u.familyName}</div>}</> },
        { key: "r", title: t("Роль"), sort: "role", render: u => <Badge value={u.role} /> },
        { key: "c", title: t("Создан"), sort: "created", render: u => fmtDate(u.createdAt) },
        {
          key: "s", title: t("Состояние"), render: u => !u.isApproved ? <span className="badge b-medium">{t("Ожидает одобрения")}</span>
            : u.invitePending ? <span className="badge b-new">{t("Ожидает активации")}</span>
              : u.isActive ? <span className="ok">{t("активен")}</span> : <span className="abn">{t("заблокирован")}</span>
        },
        {
          key: "a", title: "", render: u => u.id !== myId && u.role !== "SUPERADMIN" && <div className="row gap" style={{ flexWrap: "wrap" }}>
            {!u.isApproved ? <button className="btn small primary" onClick={() => approve(u)}>{t("Одобрить")}</button> : <>
              {u.role !== "DOCTOR" && <button className="btn small" onClick={() => toggleRole(u)}>{u.role === "ADMIN" ? t("Сделать членом семьи") : t("Сделать главой семьи")}</button>}
              <button className="btn small" onClick={() => invite(u)} title={t("Письмо со ссылкой для установки пароля")}>{t("Приглашение")}</button>
              <button className="btn small" onClick={() => setActive(u)}>{u.isActive ? t("Заблокировать") : t("Разблокировать")}</button>
            </>}
            <button className="btn small danger" onClick={() => remove(u)}>{t("Удалить")}</button></div>
        }]} />
      {adding && <DoctorForm onClose={() => setAdding(false)} onSaved={load} />}
    </Card>
  );
}

// Приглашение семейного врача: учетная запись врача
function DoctorForm({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<any>({ specialization: t("Врач общей практики"), grantAll: false });
  const toast = useToast();
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const save = async () => {
    if (!f.lastName?.trim() || !f.firstName?.trim() || !f.license?.trim() || !f.username?.trim() || !f.email?.trim()) {
      toast(t("Заполните ФИО, лицензию, логин и e-mail врача"), true); return;
    }
    try { await api("/doctors", { body: f }); toast(f.password ? t("Врач добавлен") : t("Приглашение отправлено на {0}", f.email)); onSaved(); onClose(); } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={t("Пригласить семейного врача")} onClose={onClose}>
    <div className="grid2">
      <Field label={t("Фамилия")}><input onChange={set("lastName")} /></Field>
      <Field label={t("Имя")}><input onChange={set("firstName")} /></Field>
      <Field label={t("Специализация")}><input value={f.specialization} onChange={set("specialization")} /></Field>
      <Field label={t("Место работы")}><input onChange={set("workplace")} placeholder={t("Городская поликлиника №…")} /></Field>
      <Field label={t("Номер лицензии")}><input onChange={set("license")} /></Field>
      <Field label={t("Телефон")}><input onChange={set("phone")} placeholder="+375…" /></Field>
      <Field label={t("Логин")}><input onChange={set("username")} /></Field>
      <Field label={t("Пароль (пусто — приглашение на e-mail)")}><input type="password" onChange={set("password")} /></Field>
      <Field label="E-mail"><input onChange={set("email")} /></Field>
    </div>
    <label className="check" style={{ marginBottom: 8 }}><input type="checkbox" checked={!!f.grantAll} onChange={e => setF({ ...f, grantAll: e.target.checked })} /> {t("Сразу открыть доступ ко всем членам семьи")}</label>
    <p className="muted small">{t("Удобнее оставить пароль пустым: врачу придет письмо со ссылкой, по которой он сам задаст пароль. Доступ к конкретному члену семьи открывается в разделе «Члены семьи».")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Пригласить")}</button></div>
  </Modal>;
}

const ACTION_RU: Record<string, string> = {
  LOGIN: t("Вход"), LOGIN_FAILED: t("Неудачный вход"), CREATE_MEMBER: t("Добавлен член семьи"), UPDATE_MEMBER: t("Изменен профиль"),
  CREATE_DOCTOR: t("Приглашен врач"), CREATE: t("Создание"), UPDATE: t("Изменение"), DELETE: t("Удаление"), ARCHIVE: t("Архивирование"),
  IMPORT: t("Импорт"), REPORT: t("Отчет"), ORDER_PLACED: t("Заказ в аптеку"), ORDER_RECEIVED: t("Заказ получен"), SET_STOCK: t("Инвентаризация аптечки"),
  ACK: t("Меры по оповещению"), SOS: t("Кнопка «Мне плохо»"), ADD_VITALS: t("Запись в дневник"), CREATE_PRESCRIPTION: t("Назначение препарата"),
  CANCEL_PRESCRIPTION: t("Отмена назначения"), ADD_RECOMMENDATION: t("Рекомендация врача"), INSIGHT_DONE: t("Совет выполнен"),
  INSIGHT_DISMISSED: t("Совет отклонен"), INVITE: t("Отправлено приглашение"), SETUP: t("Создание семьи"), UPDATE_RULE: t("Изменено правило помощника"), BLOCK: t("Блокировка"), UNBLOCK: t("Разблокировка"),
  SET_THRESHOLD: t("Изменение нормы"), ADD_CONDITION: t("Добавлено заболевание"),
};

export function Audit() {
  const [list, setList] = useState<any[]>([]);
  const [action, setAction] = useState("");
  useEffect(() => { api(`/audit?action=${action}`).then(setList); }, [action]);
  return (
    <Card title={t("Журнал аудита")} actions={<select value={action} onChange={e => setAction(e.target.value)}>
      <option value="">{t("Все действия")}</option>{Object.entries(ACTION_RU).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>}>
      <DataTable rows={list} cols={[
        { key: "t", title: t("Время"), render: e => fmtDate(e.At, true) },
        { key: "u", title: t("Пользователь"), render: e => e.User },
        { key: "a", title: t("Действие"), render: e => <span className={e.Action === "LOGIN_FAILED" ? "abn" : ""}>{ACTION_RU[e.Action] || e.Action}</span> },
        { key: "o", title: t("Объект"), render: e => e.Entity + (e.EntityID ? ` #${e.EntityID}` : "") },
        { key: "d", title: t("Подробности"), render: e => e.Details || "—" },
        { key: "i", title: t("IP-адрес"), render: e => e.IP }]} />
    </Card>
  );
}

// Регистрация смарт-часов Wear OS
export function Devices() {
  const [list, setList] = useState<any[]>([]);
  const [patients, setPatients] = useState<any[]>([]);
  const [f, setF] = useState<any>({ patientId: 0, deviceUid: "", deviceKey: "", model: "" });
  const [issued, setIssued] = useState<any>(null);
  const [scan, setScan] = useState(false);
  const toast = useToast();
  const load = () => api("/devices").then(setList).catch(e => toast(e.message, true));
  useEffect(() => {
    load();
    api("/members").then(d => { setPatients(d); setF((x: any) => ({ ...x, patientId: d[0]?.id })); });
  }, []);
  const register = async () => {
    try { const r = await api("/devices", { body: { ...f, patientId: +f.patientId } }); setIssued(r); setF({ ...f, deviceUid: "", deviceKey: "", model: "" }); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const toggle = async (d: any) => {
    try { await api(`/devices/${d.id}/active`, { method: "PATCH", body: { active: !d.isActive } }); load(); } catch (e: any) { toast(e.message, true); }
  };
  return <div className="stack">
    <Card title={t("Регистрация смарт-часов и телефона с приборами")}>
      <div className="grid3">
        <Field label={t("Член семьи")}><select value={f.patientId} onChange={e => setF({ ...f, patientId: e.target.value })}>
          {patients.map(p => <option key={p.id} value={p.id}>{p.firstName} {p.middleName} ({t(p.relation)})</option>)}</select></Field>
        <Field label={t("Идентификатор часов (показан на экране часов)")}><input value={f.deviceUid} onChange={e => setF({ ...f, deviceUid: e.target.value.trim() })} placeholder="WEAR-…" /></Field>
        <Field label={t("Ключ (с экрана часов)")}><input value={f.deviceKey} onChange={e => setF({ ...f, deviceKey: e.target.value.trim() })} placeholder="xxxx-xxxx-xxxx" /></Field>
        <Field label={t("Модель")}><input value={f.model} onChange={e => setF({ ...f, model: e.target.value })} placeholder={t("Galaxy Watch6 или «Телефон: Health Connect»")} /></Field>
      </div>
      <p className="muted small">{t("Смарт-часы передают пульс, SpO2, шаги и суточную активность. Телефон с Health Connect передает измерения тонометра, глюкометра, термометра и весов с Bluetooth — для него укажите модель, начинающуюся со слова «Телефон».")}</p>
      <div className="row end gap"><button className="btn" onClick={() => setScan(true)}>{t("Сканировать QR с часов")}</button>
        <button className="btn primary" disabled={!f.deviceUid} onClick={register}>{t("Зарегистрировать и выдать ключ")}</button></div>
    </Card>
    <Card title={t("Зарегистрированные устройства")}>
      <DataTable rows={list} cols={[
        { key: "u", title: t("Идентификатор"), render: d => d.deviceUid },
        { key: "p", title: t("Член семьи"), render: d => tLabel(d.patientName) },
        { key: "m", title: t("Модель"), render: d => d.model || "—" },
        { key: "r", title: t("Зарегистрировано"), render: d => fmtDate(d.registeredAt) },
        { key: "l", title: t("Последние данные"), render: d => fmtDate(d.lastSeen, true) },
        { key: "n", title: t("Измерений"), render: d => d.measurements },
        { key: "s", title: t("Состояние"), render: d => d.isActive ? <span className="ok">{t("активно")}</span> : <span className="abn">{t("отключено")}</span> },
        { key: "a", title: "", render: d => <button className={"btn small " + (d.isActive ? "danger" : "")} onClick={() => toggle(d)}>{d.isActive ? t("Отключить") : t("Включить")}</button> }]} />
    </Card>
    {scan && <QrScanner onClose={() => setScan(false)} onResult={v => {
      setScan(false); setF((x: any) => ({ ...x, deviceUid: v.uid, deviceKey: v.key, model: (v as any).model || x.model }));
      toast(t("Данные часов считаны с QR-кода"));
    }} />}
    {issued && <Modal title={t("Устройство зарегистрировано")} onClose={() => setIssued(null)}>
      <p>{t("Устройство привязано к члену семьи. Если ключ был сгенерирован сервером, сохраните его: он показывается один раз и хранится на сервере только в виде хэша.")}</p>
      <div className="info-grid"><div><span>{t("Идентификатор")}</span><b>{issued.deviceUid}</b></div><div><span>{t("Ключ устройства")}</span><b style={{ fontFamily: "monospace" }}>{issued.deviceKey}</b></div></div>
      <div className="row end"><button className="btn primary" onClick={() => setIssued(null)}>{t("Готово")}</button></div>
    </Modal>}
  </div>;
}

// Все семьи системы (SUPERADMIN)
export function Families() {
  const [list, setList] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const toast = useToast();
  const load = () => api("/families").then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const remove = async (f: any) => {
    if (!window.confirm(t("Удалить семью «{0}» и все её учётные записи и медицинские данные?", f.name))) return;
    try { await api(`/families/${f.id}`, { method: "DELETE" }); toast(t("Семья удалена")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const filtered = list.filter(f => !q.trim() || [f.name, f.inviteCode, f.headName, f.headEmail].some(v => (v || "").toLowerCase().includes(q.trim().toLowerCase())));
  return (
    <Card title={t("Семьи системы")} actions={<input className="search" placeholder={t("Поиск семьи, кода или главы")} value={q} onChange={e => setQ(e.target.value)} />}>
      <DataTable rows={filtered} empty={t("Семей нет")} cols={[
        { key: "n", title: t("Семья"), render: f => <><b>{f.name}</b><div className="muted small">ID #{f.id} · {fmtDate(f.createdAt)}</div></> },
        { key: "c", title: t("Код семьи"), render: f => <div className="row gap"><code>{f.inviteCode}</code>
          <button className="btn small" onClick={() => { navigator.clipboard?.writeText(f.inviteCode); toast(t("Код семьи скопирован")); }}>{t("Копировать")}</button></div> },
        { key: "h", title: t("Глава семьи"), render: f => <>{f.headName}<div className="muted small">{f.headEmail}</div></> },
        { key: "m", title: t("Профили / Учетки"), render: f => <>{f.members} / {f.users}{f.pending > 0 && <div className="abn small">{t("Заявок:")} {f.pending}</div>}</> },
        { key: "d", title: t("Устройства"), render: f => f.devices },
        { key: "a", title: t("Оповещения"), render: f => f.openAlerts > 0 ? <span className="abn">{f.openAlerts}</span> : 0 },
        { key: "x", title: "", render: f => <button className="btn small danger" onClick={() => remove(f)}>{t("Удалить")}</button> }]} />
    </Card>
  );
}
