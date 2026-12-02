// Клиент REST API MedMonitor Home
// SUPERADMIN – администратор системы, ADMIN – глава семьи, DOCTOR – семейный врач, PATIENT – член семьи
import { t, tServer, lang } from "./i18n";
export type Role = "SUPERADMIN" | "ADMIN" | "DOCTOR" | "PATIENT";
export interface Session { token: string; user: { sub: number; name: string; role: Role; pid?: number } }

const KEY = "medmon.session";

export function loadSession(): Session | null {
  try { return JSON.parse(localStorage.getItem(KEY) || "null"); } catch { return null; }
}
export function saveSession(s: Session | null) {
  try { s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY); } catch { /* приватный режим */ }
}

export class ApiError extends Error { constructor(public status: number, msg: string) { super(msg); } }

// Обновление токена доступа по cookie сессии (одновременные запросы ждут
// один общий вызов /auth/refresh)
let refreshing: Promise<boolean> | null = null;
export function refreshToken(): Promise<boolean> {
  if (!refreshing) refreshing = (async () => {
    for (let attempt = 0; attempt < 2; attempt++) {
      const res = await fetch("/api/auth/refresh", { method: "POST", credentials: "same-origin" }).catch(() => null);
      if (res?.ok) { saveSession(await res.json()); return true; }
      if (res?.status !== 409) break;                       // 409 – токен обновила другая вкладка
      await new Promise(r => setTimeout(r, 400));
    }
    return false;
  })().finally(() => { refreshing = null; });
  return refreshing;
}

export function onSessionExpired() { saveSession(null); location.hash = ""; location.reload(); }

async function request(path: string, init: RequestInit, retry = true): Promise<Response> {
  const s = loadSession();
  const headers = new Headers(init.headers);
  if (s) headers.set("Authorization", "Bearer " + s.token);
  const res = await fetch("/api" + path, { ...init, headers, credentials: "same-origin" });
  if (res.status === 401 && s && retry && !path.startsWith("/auth/login")) {
    if (await refreshToken()) return request(path, init, false);
    onSessionExpired();
  }
  return res;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const res = await request(path, {
    method: opts.method || (opts.body !== undefined || opts.form ? "POST" : "GET"),
    headers,
    body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data.error ? tServer(data.error) : t("Ошибка ") + res.status);
  return data as T;
}

export async function logout() {
  await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" }).catch(() => {});
  saveSession(null);
}

// Скачивание файла (отчеты, экспорт) с передачей токена
export async function download(path: string, filename: string) {
  const res = await request(path, {});
  if (!res.ok) throw new ApiError(res.status, t("Не удалось сформировать файл"));
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Поток событий сервера (SSE): оповещения о показателях пациентов и напоминания
// о приеме препаратов в реальном времени. При истечении токена соединение переоткрывается с новым токеном.
export function subscribeEvents(onAlert: (e: any) => void): () => void {
  let es: EventSource | null = null, closed = false, timer: any;
  const open = () => {
    const s = loadSession();
    if (!s || closed) return;
    es = new EventSource("/api/events?access_token=" + encodeURIComponent(s.token));
    const handle = (m: MessageEvent) => { try { onAlert(JSON.parse(m.data)); } catch { /* пропуск */ } };
    es.addEventListener("alert", handle);     // оповещение о показателях
    es.addEventListener("reminder", handle);  // напоминание о приеме препарата
    es.addEventListener("escalation", handle); // оповещение не подтверждено – эскалация главе семьи / врачу
    es.addEventListener("insight", handle);   // новый вывод помощника
    const reopen = async () => { es?.close(); if (closed || !(await refreshToken())) return; timer = setTimeout(open, 1000); };
    es.addEventListener("expired", reopen);
    es.onerror = () => { if (es?.readyState === EventSource.CLOSED) reopen(); };
  };
  open();
  return () => { closed = true; clearTimeout(timer); es?.close(); };
}

// Время семьи. Сервер передает отметки времени как местное время
// семьи (Минск) в виде «…Z», поэтому они отображаются через getUTC*.
// clinicNow() — текущий момент в том же представлении (для сравнений «прошло /
// осталось»), независимо от часового пояса устройства пользователя.
export const CLINIC_TZ = "Europe/Minsk";
export function clinicNow(): number {
  const now = new Date();
  try {
    const s = now.toLocaleString("sv-SE", { timeZone: CLINIC_TZ });      // «2026-11-04 10:20:05»
    return Date.parse(s.replace(" ", "T") + "Z") + now.getMilliseconds();
  } catch { return now.getTime() + 3 * 3600_000; }                       // Минск: UTC+3
}
export const clinicToday = (plusDays = 0) => new Date(clinicNow() + plusDays * 86400_000).toISOString().slice(0, 10);

export const fmtDate = (s?: string | null, time = false) => {
  if (!s) return "—";
  const d = new Date(s);
  const p = (n: number) => String(n).padStart(2, "0");
  const base = lang === "en" ? `${p(d.getUTCDate())}/${p(d.getUTCMonth() + 1)}/${d.getUTCFullYear()}`
    : `${p(d.getUTCDate())}.${p(d.getUTCMonth() + 1)}.${d.getUTCFullYear()}`;
  return time ? `${base} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}` : base;
};
export const money = (v: number) => (lang === "en" ? v.toFixed(2) : v.toFixed(2).replace(".", ",")) + " BYN";

export const STATUS_RU: Record<string, string> = {
  NEW: t("Новый"), SEEN: t("Прочитан"), DONE: t("Выполнен"), DISMISSED: t("Отклонен"),
  CART: t("Корзина"), PLACED: t("Оформлен"), RECEIVED: t("Получен"), CANCELLED: t("Отменен"),
  LOW: t("Низкий"), MEDIUM: t("Средний"), HIGH: t("Высокий"), CRITICAL: t("Критический"),
  RED: t("Нужно внимание"), YELLOW: t("Наблюдать"), GREEN: t("Все хорошо"),
  RX_ACTIVE: t("Действует"), RX_COMPLETED: t("Курс завершен"), RX_CANCELLED: t("Отменено"),
  SUPERADMIN: t("Системный админ"), ADMIN: t("Глава семьи"), DOCTOR: t("Семейный врач"), PATIENT: t("Член семьи"),
};

