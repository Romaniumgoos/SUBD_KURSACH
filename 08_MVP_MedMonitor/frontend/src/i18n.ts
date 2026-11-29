// Мультиязычный интерфейс: русский (исходные строки) и английский.
// Строка интерфейса пишется по-русски и оборачивается в t("…"); английский
// перевод берется из словаря en.json. Параметры подставляются вместо {0}, {1}…
import en from "./en.json";

export type Lang = "ru" | "en";
const KEY = "medmon.lang";
const dict: Record<string, string> = en as Record<string, string>;

function initial(): Lang {
  try {
    const v = localStorage.getItem(KEY);
    if (v === "ru" || v === "en") return v;
  } catch { /* приватный режим */ }
  return navigator.language?.startsWith("ru") || navigator.language?.startsWith("be") ? "ru" : "en";
}

export let lang: Lang = initial();
document.documentElement.lang = lang;

export function setLang(l: Lang) {
  try { localStorage.setItem(KEY, l); } catch { /* приватный режим */ }
  location.reload();   // перерисовка всего интерфейса на выбранном языке
}

// Локаль для дат и чисел
export const locale = () => (lang === "en" ? "en-GB" : "ru-RU");

export function t(s: string, ...args: unknown[]): string {
  let r = lang === "en" ? (dict[s] ?? s) : s;
  args.forEach((a, i) => { r = r.split(`{${i}}`).join(String(a ?? "")); });
  return r;
}

// Сообщения сервера (ошибки) переводятся по тому же словарю;
// числа внутри сообщения сохраняются.
export function tServer(msg: string): string {
  if (lang !== "en" || !msg) return msg;
  if (dict[msg]) return dict[msg];
  // «Пульс: значение 250 вне допустимого диапазона 20–250 уд/мин» (ограничение в СУБД)
  const range = msg.match(/^(.+?): значение (.+) вне допустимого диапазона (.+?)–(.+?)(?: (.+))?$/);
  if (range) return `${t(range[1])}: value ${range[2]} is outside the allowed range ${range[3]}–${range[4]}${range[5] ? " " + range[5] : ""}`;
  // числа внутри сообщения заменяются на {0}, {1}…
  const nums: string[] = [];
  const pattern = msg.replace(/\d+(?:[.,]\d+)?/g, m => { nums.push(m); return `{${nums.length - 1}}`; });
  if (dict[pattern]) return t(pattern, ...nums);
  // «Приглашение отправлено на user@mail.by»: перевод начала сообщения
  for (const k of Object.keys(dict)) {
    if ((k.endsWith(" ") || k.endsWith(": ")) && msg.startsWith(k)) return dict[k] + msg.slice(k.length);
  }
  return msg;
}

// «Сергей (отец)» → «Сергей (father)»: имя остается, родство переводится
export function tLabel(s: string): string {
  if (lang !== "en" || !s) return s;
  if (dict[s]) return dict[s];
  const m = s.match(/^(.*) \((.+)\)$/);
  return m && dict[m[2]] ? `${m[1]} (${dict[m[2]]})` : s;
}
