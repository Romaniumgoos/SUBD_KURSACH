// Служебные функции: безопасность учетной записи, почтовая очередь,
// сканирование QR-кода часов
import React, { useEffect, useRef, useState } from "react";
import { api, fmtDate } from "../api";
import { Card, DataTable, Field, Modal, useToast } from "../ui";
import { t } from "../i18n";

// ---------------- Безопасность: личный профиль, смена пароля и активные сеансы ----------------
export function Security() {
  const [f, setF] = useState({ oldPassword: "", newPassword: "", repeat: "" });
  const [prof, setProf] = useState<{ memberId: number; phone: string; address: string; notes: string }>({ memberId: 0, phone: "", address: "", notes: "" });
  const [sessions, setSessions] = useState<any[]>([]);
  const toast = useToast();
  const load = () => {
    api("/auth/sessions").then(setSessions).catch(e => toast(e.message, true));
    api("/auth/me").then(m => setProf({ memberId: m.memberId || 0, phone: m.phone || "", address: m.address || "", notes: m.notes || "" })).catch(() => {});
  };
  useEffect(() => { load(); }, []);
  const saveProf = async () => {
    try { await api("/me/profile", { method: "PUT", body: { phone: prof.phone, address: prof.address, notes: prof.notes } }); toast(t("Профиль обновлен")); }
    catch (e: any) { toast(e.message, true); }
  };
  const change = async () => {
    if (f.newPassword !== f.repeat) { toast(t("Пароли не совпадают"), true); return; }
    try {
      await api("/auth/password", { body: { oldPassword: f.oldPassword, newPassword: f.newPassword } });
      toast(t("Пароль изменен, остальные сеансы завершены")); setF({ oldPassword: "", newPassword: "", repeat: "" }); load();
    } catch (e: any) { toast(e.message, true); }
  };
  const revoke = async (s: any) => { await api(`/auth/sessions/${s.id}`, { method: "DELETE" }); toast(t("Сеанс завершен")); load(); };
  const device = (ua: string) => /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows"
    : /Mac OS/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : t("Неизвестное устройство");
  const browser = (ua: string) => /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "";
  return <div className="stack">
    {prof.memberId > 0 && <Card title={t("Личные контакты и особенности ухода")} actions={<button className="btn small primary" onClick={saveProf}>{t("Сохранить профиль")}</button>}>
      <div className="vgrid">
        <Field label={t("Телефон")}><input value={prof.phone} onChange={e => setProf({ ...prof, phone: e.target.value })} placeholder="+375291234567" /></Field>
        <Field label={t("Адрес")}><input value={prof.address} onChange={e => setProf({ ...prof, address: e.target.value })} /></Field>
        <Field label={t("Заметки (аллергии, особенности)")}><input value={prof.notes} onChange={e => setProf({ ...prof, notes: e.target.value })} /></Field>
      </div>
    </Card>}
    <div className="grid2 top">
    <Card title={t("Смена пароля")}>
      <Field label={t("Текущий пароль")}><input type="password" value={f.oldPassword} onChange={e => setF({ ...f, oldPassword: e.target.value })} /></Field>
      <Field label={t("Новый пароль")}><input type="password" value={f.newPassword} onChange={e => setF({ ...f, newPassword: e.target.value })} /></Field>
      <Field label={t("Повторите новый пароль")}><input type="password" value={f.repeat} onChange={e => setF({ ...f, repeat: e.target.value })} /></Field>
      <p className="muted small">{t("Не короче 8 символов, буквы и цифры. После смены пароля сеансы на других устройствах завершаются. После пяти неудачных попыток входа учетная запись блокируется на 15 минут.")}</p>
      <div className="row end"><button className="btn primary" disabled={!f.oldPassword || !f.newPassword} onClick={change}>{t("Изменить пароль")}</button></div>
    </Card>
    <Card title={t("Активные сеансы")}>
      <DataTable rows={sessions} cols={[
        { key: "d", title: t("Устройство"), render: s => <>{device(s.userAgent)} {browser(s.userAgent)}{s.current && <span className="pill ok-pill">{t("текущий")}</span>}</> },
        { key: "i", title: t("IP-адрес"), render: s => s.ip },
        { key: "c", title: t("Вход"), render: s => fmtDate(s.createdAt, true) },
        { key: "a", title: "", render: s => !s.current && <button className="btn small danger" onClick={() => revoke(s)}>{t("Завершить")}</button> }]} />
    </Card>
  </div></div>;
}

// ---------------- Почтовая очередь (глава семьи / сисадмин) ----------------
export function Outbox() {
  const [data, setData] = useState<any>({ items: [], smtpConfigured: false });
  const [open, setOpen] = useState<any>(null);
  const [testTo, setTestTo] = useState("");
  const [sending, setSending] = useState(false);
  const toast = useToast();
  const load = () => api("/admin/outbox").then(setData).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const sendTest = async () => {
    setSending(true);
    try {
      const r = await api("/admin/outbox/test", { body: { to: testTo.trim() } });
      toast(r.message || t("Тестовое письмо отправлено"));
      load();
    } catch (e: any) { toast(e.message, true); } finally { setSending(false); }
  };
  const retry = async (id: number) => {
    try { await api(`/admin/outbox/${id}/retry`, { method: "POST" }); toast(t("Письмо поставлено на повторную отправку")); setTimeout(load, 800); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Card title={t("Исходящие письма")} actions={<>
    {data.smtpConfigured && <>
      <input className="search" type="email" value={testTo} onChange={e => setTestTo(e.target.value)} placeholder={t("E-mail для теста (пусто — ваш)")} />
      <button className="btn small primary" disabled={sending} onClick={sendTest}>{sending ? t("Отправка…") : t("Тест SMTP")}</button>
    </>}
    <button className="btn small" onClick={load}>{t("Обновить")}</button>
  </>}>
    {data.smtpConfigured
      ? <div className="ok-box">{t("SMTP подключен: {0}:{1} ({2})", data.smtpHost, data.smtpPort || "587", data.smtpFrom)}</div>
      : <div className="note">{t("Почтовый сервер не настроен (переменные SMTP_HOST, SMTP_USER, SMTP_PASSWORD): письма сохраняются в очереди и отображаются здесь. После настройки SMTP они будут отправлены автоматически.")}</div>}
    <DataTable<any> rows={data.items} cols={[
      { key: "t", title: t("Создано"), render: m => fmtDate(m.createdAt, true) },
      { key: "r", title: t("Получатель"), render: m => m.to },
      { key: "s", title: t("Тема"), render: m => <a onClick={() => setOpen(m)}>{m.subject}</a> },
      { key: "st", title: t("Состояние"), render: m => m.sentAt ? <span className="ok">{t("отправлено")} {fmtDate(m.sentAt, true)}</span>
        : m.lastError ? <span className="abn" title={m.lastError}>{t("ошибка (")}{m.attempts})</span> : <span className="muted">{t("в очереди")}</span> },
      { key: "a", title: "", render: m => !m.sentAt && data.smtpConfigured ? <button className="btn small" onClick={() => retry(m.id)}>{t("Повторить")}</button> : null }]} />
    {open && <Modal title={open.subject} onClose={() => setOpen(null)}>
      <p className="muted small">{t("Кому:")} {open.to}</p>
      {open.lastError && <div className="alert-box">{open.lastError}</div>}
      <pre className="mail-body">{open.body}</pre>
    </Modal>}
  </Card>;
}

// ---------------- Сканирование QR-кода с экрана часов ----------------
// Часы показывают QR-код с идентификатором и ключом устройства; браузер
// распознает его камерой (BarcodeDetector, Chrome / Edge / Android)
export function QrScanner({ onResult, onClose }: { onResult: (v: { uid: string; key: string }) => void; onClose: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    const BD = (window as any).BarcodeDetector;
    if (!BD) { setErr(t("Браузер не поддерживает распознавание QR-кодов. Используйте Chrome или Edge либо введите данные вручную.")); return; }
    let stream: MediaStream | null = null, stop = false;
    const detector = new BD({ formats: ["qr_code"] });
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(async s => {
      stream = s;
      if (!video.current) return;
      video.current.srcObject = s; await video.current.play();
      while (!stop) {
        const codes = await detector.detect(video.current).catch(() => []);
        for (const c of codes) {
          try {
            const v = JSON.parse(c.rawValue);
            if (v.uid && v.key) { stop = true; onResult(v); return; }
          } catch { /* не наш QR-код */ }
        }
        await new Promise(r => setTimeout(r, 250));
      }
    }).catch(() => setErr(t("Нет доступа к камере")));
    return () => { stop = true; stream?.getTracks().forEach(it => it.stop()); };
  }, []);
  return <Modal title={t("Сканирование QR-кода часов")} onClose={onClose}>
    {err ? <div className="alert-box">{err}</div> : <>
      <video ref={video} className="qr-video" muted playsInline />
      <p className="muted small">{t("Откройте на часах приложение MedMonitor → «Подключение» и наведите камеру на QR-код.")}</p></>}
  </Modal>;
}
