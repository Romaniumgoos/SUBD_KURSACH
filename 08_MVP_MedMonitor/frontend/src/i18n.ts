import { useSyncExternalStore } from "react";
import en from "./en.json";

export type Lang = "ru" | "en";
export let lang: Lang = localStorage.getItem("medmon.lang") === "en" ? "en" : "ru";
export const locale = () => lang === "en" ? "en-GB" : "ru-RU";

const langListeners = new Set<() => void>();
export const subscribeLang = (fn: () => void) => {
  langListeners.add(fn);
  return () => { langListeners.delete(fn); };
};
export const getLang = (): Lang => lang;
export const useLang = (): Lang => useSyncExternalStore(subscribeLang, getLang, getLang);

export function setLang(l: Lang) {
  if (l === lang) return;
  lang = l;
  localStorage.setItem("medmon.lang", l);
  langListeners.forEach(fn => fn());
}

export function getNav(key: string, fallback = ""): string {
  try { return sessionStorage.getItem("medmon.nav." + key) ?? fallback; } catch { return fallback; }
}

export function setNav(key: string, val: string) {
  try {
    if (val) sessionStorage.setItem("medmon.nav." + key, val);
    else sessionStorage.removeItem("medmon.nav." + key);
  } catch {}
}

export function clearNav() {
  try {
    Object.keys(sessionStorage).filter(k => k.startsWith("medmon.nav.")).forEach(k => sessionStorage.removeItem(k));
  } catch {}
}

const dict = en as Record<string, string>;

export function t(key: string, ...args: (string | number)[]): string {
  const tpl = lang === "en" ? (dict[key] ?? key) : key;
  return tpl.replace(/\{(\d+)\}/g, (_, i) => String(args[+i] ?? ""));
}

const TRANSLIT: Record<string, string> = {
  А: "A", Б: "B", В: "V", Г: "G", Д: "D", Е: "E", Ё: "E", Ж: "Zh", З: "Z", И: "I", Й: "Y",
  К: "K", Л: "L", М: "M", Н: "N", О: "O", П: "P", Р: "R", С: "S", Т: "T", У: "U", Ф: "F",
  Х: "Kh", Ц: "Ts", Ч: "Ch", Ш: "Sh", Щ: "Shch", Ъ: "", Ы: "Y", Ь: "", Э: "E", Ю: "Yu", Я: "Ya",
  а: "a", б: "b", в: "v", г: "g", д: "d", е: "e", ё: "e", ж: "zh", з: "z", и: "i", й: "y",
  к: "k", л: "l", м: "m", н: "n", о: "o", п: "p", р: "r", с: "s", т: "t", у: "u", ф: "f",
  х: "kh", ц: "ts", ч: "ch", ш: "sh", щ: "shch", ъ: "", ы: "y", ь: "", э: "e", ю: "yu", я: "ya",
  "№": "#", "«": "\"", "»": "\"",
};

const hasCyr = (s: string) => /[А-Яа-яЁё]/.test(s);

export function translit(s: string): string {
  if (!s) return s;
  let out = "";
  for (const ch of s) out += TRANSLIT[ch] ?? ch;
  return out;
}

const DRUG_EN: Record<string, string> = {
  "Лизиноприл": "Lisinopril",
  "Бисопролол": "Bisoprolol",
  "Аторвастатин": "Atorvastatin",
  "Ацетилсалициловая кислота": "Acetylsalicylic acid",
  "Метформин": "Metformin",
  "Левотироксин натрия": "Levothyroxine sodium",
  "Апиксабан": "Apixaban",
  "Амлодипин": "Amlodipine",
  "Индапамид": "Indapamide",
  "Нитроглицерин": "Nitroglycerin",
  "Парацетамол": "Paracetamol",
  "Ибупрофен": "Ibuprofen",
  "Цетиризин": "Cetirizine",
  "Омепразол": "Omeprazole",
  "Колекальциферол (витамин D3)": "Colecalciferol (Vitamin D3)",
  "Эналаприл": "Enalapril",
  "Лозартан": "Losartan",
  "Валсартан": "Valsartan",
  "Метопролол": "Metoprolol",
  "Периндоприл": "Perindopril",
  "Рамиприл": "Ramipril",
  "Фуросемид": "Furosemide",
  "Спиронолактон": "Spironolactone",
  "Торасемид": "Torasemide",
  "Клопидогрел": "Clopidogrel",
  "Ривароксабан": "Rivaroxaban",
  "Розувастатин": "Rosuvastatin",
  "Кордарон (амиодарон)": "Cordarone (amiodarone)",
  "Гликлазид": "Gliclazide",
  "Дапаглифлозин": "Dapagliflozin",
  "Эмпаглифлозин": "Empagliflozin",
  "Ситаглиптин": "Sitagliptin",
  "Пантопразол": "Pantoprazole",
  "Эзомепразол": "Esomeprazole",
  "Дротаверин": "Drotaverine",
  "Лоперамид": "Loperamide",
  "Урсодезоксихолевая кислота": "Ursodeoxycholic acid",
  "Амоксициллин": "Amoxicillin",
  "Амоксициллин + клавулановая кислота": "Amoxicillin + clavulanic acid",
  "Азитромицин": "Azithromycin",
  "Цефуроксим": "Cefuroxime",
  "Амброксол": "Ambroxol",
  "Ацетилцистеин": "Acetylcysteine",
  "Лоратадин": "Loratadine",
  "Дезлоратадин": "Desloratadine",
  "Нимесулид": "Nimesulide",
  "Диклофенак": "Diclofenac",
  "Магний + пиридоксин (Магне B6)": "Magnesium + pyridoxine (Magne B6)",
  "Небиволол": "Nebivolol",
  "Верапамил": "Verapamil",
  "Симвастатин": "Simvastatin",
  "Варфарин": "Warfarin",
  "Глимепирид": "Glimepiride",
  "Мелоксикам": "Meloxicam",
  "Кетопрофен": "Ketoprofen",
  "Ципрофлоксацин": "Ciprofloxacin",
  "Флуконазол": "Fluconazole",
  "Панкреатин": "Pancreatin",
  "Бетагистин": "Betahistine",
  "Пирацетам": "Piracetam",
};

const FORM_EN: Record<string, string> = {
  "таблетки покрытые оболочкой": "film-coated tablets",
  "таблетки кишечнорастворимые": "enteric-coated tablets",
  "таблетки подъязычные": "sublingual tablets",
  "таблетки с модиф. высвоб.": "modified-release tablets",
  "таблетки шипучие": "effervescent tablets",
  "таблетки ретард": "retard tablets",
  "таблетки": "tablets",
  "капсулы": "capsules",
  "капли": "drops",
  "спрей": "spray",
  "гель": "gel",
  "мазь": "ointment",
  "порошок": "powder",
  "раствор": "solution",
  "сироп": "syrup",
  "суппозитории": "suppositories",
};

const PHRASE_EN: Record<string, string> = {
  "Утром, контролировать давление": "In the morning, monitor blood pressure",
  "Утром до еды; при пульсе ниже 55 – позвонить врачу": "Morning before meals; if pulse < 55, call doctor",
  "Вечером, после ужина": "In the evening, after dinner",
  "После обеда": "After lunch",
  "Во время еды": "With food",
  "Натощак, за 30 минут до завтрака": "On an empty stomach, 30 min before breakfast",
  "Строго по времени, не пропускать!": "Strictly on schedule, do not miss!",
  "Утром": "In the morning",
  "Курс 2 месяца": "2-month course",
  "Курс 7 дней после еды": "7-day course after meals",
  "бланк лаборатории «Синэво»": "Synevo lab report",
  "Аллергия на пенициллин": "Penicillin allergy",
  "Живет одна; плохо слышит — звонить громко, лучше видеозвонком": "Lives alone; hard of hearing — call loudly, video call preferred",
  "Артериальная гипертензия II ст.": "Arterial hypertension stage II",
  "Стенокардия напряжения, ФК II": "Exertional angina, FC II",
  "Целевой HbA1c < 7,5 %": "Target HbA1c < 7.5%",
  "Постоянная форма, антикоагулянт": "Permanent form, anticoagulant",
  "Врач общей практики": "General practitioner",
  "для всей семьи": "for whole family",
  "Успешный вход": "Successful sign-in",
  "Вход в систему": "Signed in",
  "пароль изменен по ссылке из письма": "password changed via email link",
  "создана семья и учетная запись главы семьи": "family and family head account created",
  "повторное использование refresh-токена": "refresh token reuse detected",
};

const VITAL_EN: Record<string, string> = {
  "Пульс": "Pulse",
  "Сатурация SpO2": "SpO2 saturation",
  "Давление систолическое": "Systolic pressure",
  "Давление диастолическое": "Diastolic pressure",
  "Глюкоза крови": "Blood glucose",
  "Температура тела": "Body temperature",
  "Масса тела": "Body weight",
  "Частота дыхания": "Respiratory rate",
  "Вариабельность пульса (RMSSD)": "Heart rate variability (RMSSD)",
  "Температура кожи": "Skin temperature",
  "Шаги за сутки": "Steps per day",
  "Энергозатраты за сутки": "Calories per day",
  "Пройдено за сутки": "Distance per day",
  "Этажей за сутки": "Floors per day",
  "Гликированный гемоглобин": "Glycated hemoglobin",
  "Холестерин общий": "Total cholesterol",
  "Холестерин ЛПНП": "LDL cholesterol",
  "Гемоглобин": "Hemoglobin",
  "Креатинин": "Creatinine",
};

export function tDose(s: string): string {
  if (lang !== "en" || !s) return s;
  let out = s;
  for (const [ru, enVal] of Object.entries(FORM_EN)) out = out.replace(new RegExp(ru, "gi"), enVal);
  out = out
    .replace(/(\d),(\d)/g, "$1.$2")
    .replace(/\bмкг\b/g, "mcg")
    .replace(/\bмг\b/g, "mg")
    .replace(/\bМЕ\b/g, "IU")
    .replace(/\bЕД\b/g, "U")
    .replace(/таб\./g, "tabs")
    .replace(/капс\./g, "caps")
    .replace(/амп\./g, "amps")
    .replace(/фл\./g, "vials")
    .replace(/пач\./g, "packs")
    .replace(/саше/g, "sachets")
    .replace(/шт\./g, "pcs")
    .replace(/дн\./g, "d.")
    .replace(/\bмл\b/g, "mL")
    .replace(/\bуд\/мин\b/g, "bpm")
    .replace(/мм рт\. ст\./g, "mmHg")
    .replace(/ммоль\/л/g, "mmol/L")
    .replace(/мкмоль\/л/g, "µmol/L")
    .replace(/\bг\/л\b/g, "g/L")
    .replace(/\bв мин\b/g, "/min")
    .replace(/\bкг\b/g, "kg")
    .replace(/\bмс\b/g, "ms")
    .replace(/\bшаг\b/g, "steps")
    .replace(/\bккал\b/g, "kcal")
    .replace(/\bкм\b/g, "km")
    .replace(/\bэтаж\b/g, "fl.")
    .replace(/\bлет\b/g, "yrs");
  return hasCyr(out) ? translit(out) : out;
}

export function tDrug(s: string): string {
  if (lang !== "en" || !s) return s;
  if (DRUG_EN[s]) return DRUG_EN[s];
  let out = s;
  for (const [ru, enVal] of Object.entries(DRUG_EN)) {
    if (out.includes(ru)) out = out.split(ru).join(enVal);
  }
  out = tDose(out);
  return hasCyr(out) ? translit(out) : out;
}

export function tName(s: string): string {
  if (lang !== "en" || !s) return s;
  const m = s.match(/^(.+?)\s*\(([^)]+)\)$/);
  if (m) return `${tName(m[1])} (${t(m[2])})`;
  return translit(s);
}

export function tAddr(s: string): string {
  if (lang !== "en" || !s) return s;
  let out = s
    .replace(/Белфармация,\s*аптека №/gi, "Belpharmatsiya, Pharmacy #")
    .replace(/Белфармация/gi, "Belpharmatsiya")
    .replace(/Планета здоровья/gi, "Planeta Zdorovya")
    .replace(/10-я городская поликлиника г\.\s*Минска/gi, "10th City Polyclinic of Minsk")
    .replace(/городская поликлиника №/gi, "City Polyclinic #")
    .replace(/г\.\s*Минск,?\s*/gi, "Minsk, ")
    .replace(/\bг\.\s*/gi, "")
    .replace(/\bул\.\s*/gi, "st. ")
    .replace(/\bпр-т\s*/gi, "ave. ")
    .replace(/\bпр\.\s*/gi, "ave. ")
    .replace(/\bпер\.\s*/gi, "ln. ")
    .replace(/\bд\.\s*/gi, "bldg. ")
    .replace(/\bкв\.\s*/gi, "apt. ")
    .replace(/\bаптека №/gi, "Pharmacy #")
    .replace(/\bАптека\b/g, "Pharmacy");
  return hasCyr(out) ? translit(out) : out;
}

export function tInstr(s: string): string {
  if (lang !== "en" || !s) return s;
  if (PHRASE_EN[s]) return PHRASE_EN[s];
  if (dict[s]) return dict[s];
  if (VITAL_EN[s]) return VITAL_EN[s];
  let out = s;
  for (const [ru, enVal] of Object.entries(PHRASE_EN)) {
    if (out.includes(ru)) out = out.split(ru).join(enVal);
  }
  out = tDose(out);
  return hasCyr(out) ? translit(out) : out;
}

export function tLabel(s: string): string {
  if (lang !== "en" || !s) return s;
  const m = s.match(/^(.+?)\s*\(([^)]+)\)$/);
  if (m) return `${tName(m[1])} (${t(m[2])})`;
  if (dict[s]) return dict[s];
  return hasCyr(s) ? translit(s) : s;
}

export function tServer(msg: string): string {
  if (lang !== "en" || !msg) return msg;
  const mNorm = msg.match(/^(.+?)\s+([0-9.,]+)\s*(.*?)\s*вне нормы\s*\[([^\]]+)\](.*)$/);
  if (mNorm) {
    const metric = VITAL_EN[mNorm[1].trim()] ?? translit(mNorm[1].trim());
    const val = mNorm[2].trim();
    const unit = mNorm[3].trim() ? " " + tDose(mNorm[3].trim()) : "";
    const bounds = mNorm[4];
    const tail = mNorm[5]
      .replace(" (медицинский прибор)", " (medical device)")
      .replace(" (дневник)", " (diary)")
      .replace(" (часы)", " (watch)");
    return `${metric} ${val}${unit} outside norm [${bounds}]${tail}`;
  }
  const mSpo2 = msg.match(/^SpO2\s+([0-9.,]+)%\s+ниже нормы\s*\(([^)]+)\)(.*)$/);
  if (mSpo2) {
    return `SpO2 ${mSpo2[1]}% below norm (${mSpo2[2]})${mSpo2[3]}`;
  }
  const mMiss = msg.match(/^Пропущено приемов препарата «([^»]+)» за (\d+) суток:\s*(\d+)$/);
  if (mMiss) {
    return `Missed doses of "${tDrug(mMiss[1])}" in ${mMiss[2]} days: ${mMiss[3]}`;
  }
  const mCrit = msg.match(/^(\d+)\s+критическ\S*\s+оповещени\S*$/);
  if (mCrit) {
    return `${mCrit[1]} critical alert${mCrit[1] === "1" ? "" : "s"}`;
  }
  const mHigh = msg.match(/^(\d+)\s+оповещени\S*\s+высокого уровня$/);
  if (mHigh) {
    return `${mHigh[1]} high-level alert${mHigh[1] === "1" ? "" : "s"}`;
  }
  const mUnack = msg.match(/^(\d+)\s+непринят\S*\s+оповещени\S*$/);
  if (mUnack) {
    return `${mUnack[1]} unacknowledged alert${mUnack[1] === "1" ? "" : "s"}`;
  }
  const mMissedWeek = msg.match(/^пропущено доз за неделю:\s*(\d+)$/i);
  if (mMissedWeek) {
    return `doses missed this week: ${mMissedWeek[1]}`;
  }
  const mLowStock = msg.match(/^заканчиваются лекарства:\s*(\d+)$/i);
  if (mLowStock) {
    return `medicines running out: ${mLowStock[1]}`;
  }
  const mDoses = msg.match(/^(\d+)\s+из\s+(\d+)$/);
  if (mDoses) {
    return `${mDoses[1]} of ${mDoses[2]}`;
  }
  const mRem = msg.match(/^осталось\s+(.+)$/i);
  if (mRem) {
    return `remaining ${tDose(mRem[1])}`;
  }
  if (msg.includes("Нажата кнопка «Мне плохо»")) {
    return "Pressed «I feel unwell» button (SOS)";
  }
  const low = msg.toLowerCase();
  if (low.includes("недействительн") || low.includes("неверный логин")) return "Invalid username or password";
  if (low.includes("учетная запись заблокирована")) return "Account is locked";
  if (low.includes("ожидает одобрения")) return "Account is awaiting family head approval";
  if (low.includes("доступ запрещен")) return "Access denied";
  if (low.includes("уже существует")) return "Already exists";
  if (dict[msg]) return dict[msg];
  return hasCyr(msg) ? tInstr(msg) : msg;
}
