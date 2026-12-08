// Аптечка семьи: остатки лекарств с расчетом «на сколько дней хватит»,
// справочник товаров (импорт/экспорт JSON, XML, CSV), корзина и история заказов.
import React, { useEffect, useRef, useState } from "react";
import { api, download, fmtDate, money, Role } from "../api";
import { Badge, Card, DataTable, Field, Modal, ReportBar, Stat, useSort, useToast } from "../ui";
import { getNav, lang, locale, setNav, t, tAddr, tDose, tDrug, tLabel, tName, translit, useLang } from "../i18n";
import { DRUG_FORMS, DRUG_PACK_SIZES, DRUG_PRESETS, DRUG_STRENGTHS, DRUG_UNITS, MedicineAutocomplete, MedicineRef } from "../medicines";

type Tab = "stock" | "catalog" | "cart" | "orders";

const MoneyCell = ({ byn, cur }: { byn: number; cur?: any }) => !cur || cur.code === "BYN"
  ? <>{money(byn)}</>
  : <><b>{fmtCur(convert(byn, cur), cur.code)}</b><div className="muted small">{money(byn)}</div></>;

function CurrencyBar({ currencies, value, onChange }: { currencies: any[]; value: string; onChange: (c: string) => void }) {
  if (!currencies.length) return null;
  return <div className="lang-switch compact" title={t("Валюта:")}>
    {currencies.map(c => (
      <button key={c.code} type="button" className={value === c.code ? "on" : ""} onClick={() => onChange(c.code)}>{c.code}</button>
    ))}
  </div>;
}

export function Pharmacy({ role, onCart, cartCount, start = "stock" }: { role: Role; onCart: () => void; cartCount: number; start?: Tab }) {
  const [tab, setTabState] = useState<Tab>(() => {
    const saved = getNav("pharmacyTab");
    return saved === "stock" || saved === "catalog" || saved === "cart" || saved === "orders" ? saved : start;
  });
  const setTab = (next: Tab) => { setTabState(next); setNav("pharmacyTab", next); };
  const [currencies, setCurrencies] = useState<any[]>([]);
  const [currency, setCurrencyState] = useState<string>(() => getNav("currency", "BYN") || "BYN");
  const setCurrency = (c: string) => { setCurrencyState(c); setNav("currency", c); };
  const loadRates = () => api("/currencies").then(setCurrencies).catch(() => {});
  useEffect(() => { loadRates(); }, []);
  const cur = currencies.find(c => c.code === currency);
  return <div className="stack">
    <div className="row between" style={{ flexWrap: "wrap", gap: 10 }}>
      <div className="tabs" style={{ marginBottom: 0 }}>
        <button className={tab === "stock" ? "active" : ""} onClick={() => setTab("stock")}>{t("Остатки")}</button>
        <button className={tab === "catalog" ? "active" : ""} onClick={() => setTab("catalog")}>{t("Купить")}</button>
        <button className={tab === "cart" ? "active" : ""} onClick={() => setTab("cart")}>{t("Корзина")}{cartCount ? ` (${cartCount})` : ""}</button>
        <button className={tab === "orders" ? "active" : ""} onClick={() => setTab("orders")}>{t("История заказов")}</button>
      </div>
      <CurrencyBar currencies={currencies} value={currency} onChange={setCurrency} />
    </div>
    {tab === "stock" && <Stock role={role} onCart={onCart} cur={cur} />}
    {tab === "catalog" && <Products role={role} onCart={onCart} shop cur={cur} />}
    {tab === "cart" && <CartView role={role} onChange={onCart} goOrders={() => setTab("orders")} currencies={currencies} currency={currency} setCurrency={setCurrency} />}
    {tab === "orders" && <Orders role={role} />}
  </div>;
}

// ---------------------------------------------------------------- остатки
function Stock({ role, onCart, cur }: { role: Role; onCart: () => void; cur?: any }) {
  const [list, setList] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const toast = useToast();
  const load = () => api("/stock").then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const low = list.filter(s => s.daysLeft != null && s.daysLeft <= s.minDays);
  const totalByn = list.reduce((a, s) => a + s.price * s.quantity / Math.max(1, s.packSize), 0);
  const add = async (s: any) => {
    try { await api("/cart/items", { body: { productId: s.productId, patientId: s.patientId, quantity: 1 } }); toast(t("«{0}» добавлено в корзину", tDrug(s.name))); onCart(); }
    catch (e: any) { toast(e.message, true); }
  };
  const admin = role === "ADMIN";
  return <>
    <div className="stats">
      <Stat label={t("Позиций в аптечке")} value={list.length} />
      <Stat label={t("Заканчиваются")} value={low.length} tone={low.length ? "warn" : ""} hint={t("запаса меньше минимального")} />
      <Stat label={t("Стоимость запаса")} value={cur && cur.code !== "BYN" ? fmtCur(convert(totalByn, cur), cur.code) : money(totalByn)}
        hint={cur && cur.code !== "BYN" ? `${money(totalByn)} · ${t("по текущим ценам")}` : t("по текущим ценам")} />
    </div>
    <Card title={t("Остатки лекарств")} actions={admin && <button className="btn small primary" onClick={() => setEdit({ quantity: 0, minDays: 5 })}>{t("+ Позиция")}</button>}>
      <DataTable rows={list} empty={t("Аптечка пуста")} cols={[
        ...(role !== "PATIENT" ? [{ key: "p", title: t("Для кого"), render: (s: any) => tLabel(s.patientName) }] : []),
        { key: "n", title: t("Препарат"), render: s => <><b>{tDrug(s.name)}</b> {tDose(s.strength)}<div className="muted small">{tDose(s.form)}</div></> },
        { key: "q", title: t("Остаток"), render: s => `${s.quantity} ${tDose(s.unit)}` },
        { key: "u", title: t("Расход в сутки"), render: s => s.dailyUse ? `${s.dailyUse} ${tDose(s.unit)}` : <span className="muted small">{t("не назначено")}</span> },
        { key: "d", title: t("Хватит на"), render: s => s.daysLeft == null ? "—" : <span className={s.daysLeft <= s.minDays ? "abn" : ""}>{s.daysLeft} {t("дн.")}</span> },
        { key: "t", title: t("Обновлено"), render: s => <span className="muted small">{fmtDate(s.updatedAt, true)}</span> },
        { key: "x", title: "", render: s => <div className="row gap">
          {role !== "DOCTOR" && <button className={"btn small " + (s.daysLeft != null && s.daysLeft <= s.minDays ? "primary" : "")} onClick={() => add(s)}>{t("Купить")}</button>}
          {admin && <button className="btn small" onClick={() => setEdit(s)}>{t("Изменить")}</button>}</div> }]} />
      <p className="muted small">{t("Остаток уменьшается автоматически при каждой отметке «Принял» (триггер СУБД) и пополняется, когда заказ отмечен как полученный. «Хватит на» = остаток / суточный расход по активным назначениям.")}</p>
    </Card>
    {edit && <StockModal item={edit} onClose={() => setEdit(null)} onSaved={load} />}
  </>;
}

function StockModal({ item, onClose, onSaved }: { item: any; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<any>(item);
  const [members, setMembers] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [drugQ, setDrugQ] = useState("");
  const toast = useToast();
  useEffect(() => { api("/members").then(setMembers).catch(() => {}); api("/products").then(setProducts).catch(() => {}); }, []);
  const save = async () => {
    try { await api("/stock", { method: "PUT", body: { patientId: +f.patientId, productId: +f.productId, quantity: +f.quantity, minDays: +f.minDays } }); toast(t("Остаток сохранен")); onSaved(); onClose(); }
    catch (e: any) { toast(e.message, true); }
  };
  const onPickDrug = (m: MedicineRef) => {
    setDrugQ(`${tDrug(m.name)} ${tDose(m.strength)}`.trim());
    const found = products.find(p => p.code === m.code || p.id === m.id);
    if (found) setF((x: any) => ({ ...x, productId: found.id, quantity: x.quantity || found.packSize || 30 }));
  };
  return <Modal title={item.id ? t("Остаток: {0}", tDrug(item.name)) : t("Новая позиция аптечки")} onClose={onClose}>
    {!item.id && <div className="grid2">
      <Field label={t("Для кого")}><select value={f.patientId || ""} onChange={e => setF({ ...f, patientId: e.target.value })}><option value="">—</option>
        {members.map(m => <option key={m.id} value={m.id}>{tName(m.firstName)} ({t(m.relation)})</option>)}</select></Field>
      <Field label={t("Препарат")}>
        <MedicineAutocomplete value={drugQ} onChange={setDrugQ} onSelect={onPickDrug} products={products} />
      </Field></div>}
    {!item.id && <Field label={t("Выбрать из списка")}><select value={f.productId || ""} onChange={e => setF({ ...f, productId: e.target.value })}><option value="">—</option>
      {products.map(p => <option key={p.id} value={p.id}>{tDrug(p.name)} {tDose(p.strength)}</option>)}</select></Field>}
    <div className="grid2">
      <Field label={t("Остаток (единиц)")}><input type="number" min={0} step="any" value={f.quantity} onChange={e => setF({ ...f, quantity: e.target.value })} /></Field>
      <Field label={t("Предупреждать, если хватит меньше чем на (дней)")}><input type="number" min={1} value={f.minDays} onChange={e => setF({ ...f, minDays: e.target.value })} /></Field></div>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

// ---------------------------------------------------------------- справочник лекарств
export function Products({ role, onCart, shop = false, cur }: { role: Role; onCart?: () => void; shop?: boolean; cur?: any }) {
  const curLang = useLang();
  const [list, setList] = useState<any[]>([]);
  const [members, setMembers] = useState<any[]>([]);
  const [currencies, setCurrencies] = useState<any[]>([]);
  const [localCur, setLocalCurState] = useState<string>(() => getNav("currency", "BYN") || "BYN");
  const setLocalCur = (c: string) => { setLocalCurState(c); setNav("currency", c); };
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState<any>(null);
  const [buy, setBuy] = useState<any>(null);
  const { sort, toggle, qs } = useSort("name");
  const file = useRef<HTMLInputElement>(null);
  const toast = useToast();
  const admin = (role === "ADMIN" || role === "SUPERADMIN") && !shop;
  const activeCur = cur || currencies.find(c => c.code === localCur);
  const load = () => api(`/products?q=${encodeURIComponent(q)}&${qs}`).then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, [q, qs]);
  useEffect(() => { if (!cur) api("/currencies").then(setCurrencies).catch(() => {}); }, [cur]);
  useEffect(() => { if (role === "ADMIN") api("/members").then(setMembers).catch(() => {}); }, [role]);
  const add = async (p: any, patientId?: number) => {
    try { await api("/cart/items", { body: { productId: p.id, patientId, quantity: 1 } }); toast(t("«{0}» добавлено в корзину", tDrug(p.name))); onCart?.(); setBuy(null); }
    catch (e: any) { toast(e.message, true); }
  };
  const remove = async (p: any) => {
    if (!window.confirm(t("Удалить «{0}»?", tDrug(p.name)))) return;
    try { const r = await api(`/products/${p.id}`, { method: "DELETE" }); toast(r?.result === "archived" ? t("Товар используется — перенесен в архив") : t("Товар удален")); load(); } catch (e: any) { toast(e.message, true); }
  };
  const imp = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return;
    const form = new FormData(); form.append("file", f);
    try { const r = await api("/products/import", { form }); toast(t("Импортировано записей: {0}", r.imported)); load(); } catch (err: any) { toast(err.message, true); }
    e.target.value = "";
  };
  return (
    <Card title={admin ? t("Справочник лекарств") : t("Лекарства")} actions={<>
      <input className="search" placeholder={t("Название, код или АТХ")} value={q} onChange={e => setQ(e.target.value)} />
      {!cur && <CurrencyBar currencies={currencies} value={localCur} onChange={setLocalCur} />}
      {admin && <>
        <button className="btn small" onClick={() => download(`/products/export?format=json&lang=${curLang}`, `products_${curLang}.json`)}>JSON</button>
        <button className="btn small" onClick={() => download(`/products/export?format=xml&lang=${curLang}`, `products_${curLang}.xml`)}>XML</button>
        <button className="btn small" onClick={() => download(`/products/export?format=csv&lang=${curLang}`, `products_${curLang}.csv`)}>CSV</button>
        <button className="btn small" onClick={() => file.current?.click()}>{t("Импорт…")}</button>
        <input ref={file} type="file" accept=".json,.xml,.csv" hidden onChange={imp} />
        <button className="btn small primary" onClick={() => setEdit({ category: "Лекарство", form: "таблетки", packSize: 30, unit: "таб.", price: 0 })}>{t("+ Добавить")}</button></>}</>}>
      <DataTable sort={sort} onSort={toggle} rows={list} cols={[
        { key: "c", title: t("Код"), sort: "code", render: p => <span className="muted small">{p.code}</span> },
        { key: "n", title: t("Наименование"), sort: "name", render: p => <><b>{tDrug(p.name)}</b>{!p.isActive && <span className="muted small"> {t("(архив)")}</span>}</> },
        { key: "s", title: t("Упаковка"), render: p => `${p.packSize} ${tDose(p.unit)}` },
        { key: "p", title: t("Цена"), sort: "price", render: p => <MoneyCell byn={p.price} cur={activeCur} /> },
        { key: "a", title: "", render: p => admin
          ? <div className="row gap"><button className="btn small" onClick={() => setEdit(p)}>{t("Изменить")}</button><button className="btn small danger" onClick={() => remove(p)}>{t("Удалить")}</button></div>
          : role !== "DOCTOR" && <button className="btn small primary" onClick={() => role === "ADMIN" ? setBuy(p) : add(p)}>{t("В корзину")}</button> }]} />
      {edit && <ProductModal item={edit} products={list} onClose={() => setEdit(null)} onSaved={load} />}
      {buy && <Modal title={t("Для кого «{0}»?", tDrug(buy.name))} onClose={() => setBuy(null)}>
        <div className="row gap" style={{ flexWrap: "wrap" }}>{members.map(m => <button key={m.id} className="btn" onClick={() => add(buy, m.id)}>{tName(m.firstName)} ({t(m.relation)})</button>)}
          <button className="btn ghost" onClick={() => add(buy)}>{t("Для всей семьи")}</button></div>
      </Modal>}
    </Card>
  );
}

function SelectOrCustom({
  value,
  options,
  onChange,
  formatOption,
  placeholder = "",
  numeric = false,
}: {
  value: string;
  options: { value: string; label: string }[];
  onChange: (v: string) => void;
  formatOption?: (v: string) => string;
  placeholder?: string;
  numeric?: boolean;
}) {
  const hasOpt = options.some(o => o.value === value);
  const [customMode, setCustomMode] = useState(!hasOpt && value !== "");
  useEffect(() => {
    if (hasOpt || value === "") setCustomMode(false);
    else setCustomMode(true);
  }, [value, hasOpt]);
  return (
    <div className="stack" style={{ gap: 6 }}>
      <select
        value={customMode ? "__custom__" : (hasOpt ? value : "")}
        onChange={e => {
          if (e.target.value === "__custom__") { setCustomMode(true); }
          else { setCustomMode(false); onChange(e.target.value); }
        }}
      >
        <option value="">{t("— выбрать из списка —")}</option>
        {options.map(o => <option key={o.value} value={o.value}>{formatOption ? formatOption(o.label) : o.label}</option>)}
        <option value="__custom__">{t("Другое (ввести вручную)…")}</option>
      </select>
      {customMode && (
        <input
          type={numeric ? "number" : "text"}
          min={numeric ? 1 : undefined}
          value={value}
          placeholder={placeholder}
          onChange={e => onChange(e.target.value)}
        />
      )}
    </div>
  );
}

function makeDrugCode(name: string, strength: string): string {
  const stem = translit(name).toUpperCase().replace(/[^A-Z]/g, "").slice(0, 4) || "MED";
  const num = (strength.match(/\d+/) || ["1"])[0];
  return `${stem}-${num}`;
}

function ProductModal({ item, products, onClose, onSaved }: { item: any; products: any[]; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<any>({ ...item, category: "Лекарство" });
  const [tplCode, setTplCode] = useState("");
  const toast = useToast();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const fillPreset = (m: MedicineRef) => {
    setTplCode(m.code);
    setF((x: any) => ({
      ...x,
      code: x.id ? x.code : m.code,
      name: m.name,
      category: "Лекарство",
      form: m.form,
      strength: m.strength,
      atcCode: m.atcCode,
      packSize: m.packSize,
      unit: m.unit,
      price: m.price,
    }));
  };
  const atcOptions = Array.from(new Set([
    ...DRUG_PRESETS.map(d => d.atcCode),
    ...products.map((p: any) => p.atcCode).filter(Boolean),
  ])).sort().map(c => {
    const ref = DRUG_PRESETS.find(d => d.atcCode === c);
    return { value: c, label: ref ? `${c} (${tDrug(ref.name)})` : c };
  });
  const save = async () => {
    const code = (f.code || "").trim() || makeDrugCode(f.name || "", f.strength || "");
    const body = { ...f, code, category: "Лекарство", packSize: +f.packSize || 1, price: +String(f.price).replace(",", ".") };
    try {
      if (item.id) await api(`/products/${item.id}`, { method: "PUT", body }); else await api("/products", { body });
      toast(t("Сохранено")); onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={item.id ? t("Изменение препарата") : t("Добавить препарат")} onClose={onClose}>
    {!item.id && (
      <Field label={t("Шаблон препарата (выбор из справочника)")}>
        <select
          value={tplCode}
          onChange={e => {
            const m = DRUG_PRESETS.find(d => d.code === e.target.value);
            if (m) fillPreset(m);
            else setTplCode("");
          }}
        >
          <option value="">{t("— выберите готовый шаблон или укажите характеристики ниже —")}</option>
          {DRUG_PRESETS.map(d => (
            <option key={d.code} value={d.code}>
              {tDrug(d.name)} · {tDose(d.strength)} ({tDose(d.form)}, {d.packSize} {tDose(d.unit)})
            </option>
          ))}
        </select>
      </Field>
    )}
    <div className="grid2">
      <Field label={t("Наименование")}>
        <MedicineAutocomplete value={f.name || ""} onChange={v => setF({ ...f, name: v })} onSelect={fillPreset} products={products} />
      </Field>
      <Field label={t("Код (A-Z, 0-9, -)")}><input value={f.code || ""} onChange={set("code")} placeholder="BIS-5" /></Field>
    </div>
    <div className="vgrid">
      <Field label={t("Форма")}>
        <SelectOrCustom
          value={f.form || ""}
          options={DRUG_FORMS.map(x => ({ value: x, label: tDose(x) }))}
          onChange={v => setF((x: any) => ({ ...x, form: v }))}
          placeholder={t("таблетки")}
        />
      </Field>
      <Field label={t("Дозировка")}>
        <SelectOrCustom
          value={f.strength || ""}
          options={DRUG_STRENGTHS.map(x => ({ value: x, label: tDose(x) }))}
          onChange={v => setF((x: any) => ({ ...x, strength: v }))}
          placeholder={t("5 мг")}
        />
      </Field>
      <Field label={t("Код АТХ")}>
        <SelectOrCustom
          value={f.atcCode || ""}
          options={atcOptions}
          onChange={v => setF((x: any) => ({ ...x, atcCode: v }))}
          placeholder="C07AB07"
        />
      </Field>
    </div>
    <div className="vgrid">
      <Field label={t("В упаковке")}>
        <SelectOrCustom
          value={f.packSize ? String(f.packSize) : ""}
          options={DRUG_PACK_SIZES.map(n => ({ value: String(n), label: String(n) }))}
          onChange={v => setF((x: any) => ({ ...x, packSize: +v || 1 }))}
          placeholder="30"
          numeric
        />
      </Field>
      <Field label={t("Единица")}>
        <SelectOrCustom
          value={f.unit || ""}
          options={DRUG_UNITS.map(x => ({ value: x, label: tDose(x) }))}
          onChange={v => setF((x: any) => ({ ...x, unit: v }))}
          placeholder="таб."
        />
      </Field>
      <Field label={t("Цена, BYN")}><input value={f.price} onChange={set("price")} /></Field>
    </div>
    <p className="muted small">{t("Выберите готовый шаблон препарата или задайте его характеристики из выпадающих списков")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

// ---------------------------------------------------------------- корзина
const METHODS: Record<string, string> = { CARD: "Банковская карта", CASH: "Наличные", ERIP: "ЕРИП" };
// пересчет суммы из BYN в валюту: rate – BYN за scale единиц валюты
export const convert = (byn: number, c?: any) => c ? Math.round(byn * c.scale / c.rate * 100) / 100 : byn;
export const fmtCur = (v: number, code: string) => `${v.toLocaleString(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${code}`;

const DEFAULT_PHARMACY_RU = "Аптека «Белфармация» №12, ул. Притыцкого, 32";
const DEFAULT_PHARMACY_EN = 'Pharmacy "Belpharmatsiya" #12, st. Pritytskogo, 32';

function CartView({ role, onChange, goOrders, currencies, currency, setCurrency }: {
  role: Role; onChange: () => void; goOrders: () => void; currencies: any[]; currency: string; setCurrency: (c: string) => void;
}) {
  const curLang = useLang();
  const [cart, setCart] = useState<any>(null);
  const [method, setMethod] = useState("CARD");
  const [pharmacy, setPharmacy] = useState(() => curLang === "en" ? DEFAULT_PHARMACY_EN : DEFAULT_PHARMACY_RU);
  useEffect(() => {
    setPharmacy(prev => {
      if (curLang === "en" && prev === DEFAULT_PHARMACY_RU) return DEFAULT_PHARMACY_EN;
      if (curLang === "ru" && prev === DEFAULT_PHARMACY_EN) return DEFAULT_PHARMACY_RU;
      return prev;
    });
  }, [curLang]);
  const toast = useToast();
  const load = () => api("/cart").then(setCart).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const qty = async (i: any, quantity: number) => {
    try { if (quantity <= 0) await api(`/cart/items/${i.productId}`, { method: "DELETE" }); else await api(`/cart/items/${i.productId}`, { method: "PATCH", body: { quantity } }); load(); onChange(); }
    catch (e: any) { toast(e.message, true); }
  };
  const checkout = async () => {
    try {
      const r = await api("/cart/checkout", { body: { pharmacy, currency, paymentMethod: method } });
      toast(t("Заказ оформлен: к оплате {0}. Отметьте «Получен», когда заберете его — аптечка пополнится автоматически", fmtCur(r.toPayCurrency, r.currency)));
      onChange(); goOrders();
    } catch (e: any) { toast(e.message, true); }
  };
  const submitToAdmin = async () => {
    try {
      await api("/cart/submit", { method: "POST" });
      toast(t("Список лекарств отправлен главе семьи на оформление"));
      load(); onChange();
    } catch (e: any) { toast(e.message, true); }
  };
  if (!cart) return <div className="muted pad">{t("Загрузка…")}</div>;
  const cur = currencies.find(c => c.code === currency);
  return <Card title={t("Корзина")}>
    <DataTable<any> rows={cart.items} empty={t("Корзина пуста — добавьте лекарства из остатков или раздела «Купить»")} cols={[
      { key: "n", title: t("Препарат"), render: i => <><b>{tDrug(i.name)}</b><div className="muted small">{i.code}</div></> },
      ...(role === "ADMIN" ? [{ key: "p", title: t("Для кого"), render: (i: any) => i.patientName ? tLabel(i.patientName) : t("вся семья") }] : []),
      { key: "q", title: t("Количество"), render: i => <div className="row gap"><button className="btn small" onClick={() => qty(i, i.quantity - 1)}>−</button><b>{i.quantity}</b><button className="btn small" onClick={() => qty(i, i.quantity + 1)}>+</button></div> },
      { key: "u", title: t("Цена"), render: i => <MoneyCell byn={i.unitPrice} cur={cur} /> },
      { key: "s", title: t("Сумма"), render: i => <MoneyCell byn={i.unitPrice * i.quantity} cur={cur} /> },
      { key: "x", title: "", render: i => <button className="btn small ghost" onClick={() => qty(i, 0)}>{t("Удалить")}</button> }]} />
    {cart.items.length > 0 && (role === "ADMIN" ? <div className="checkout pay">
      <div className="pay-grid">
        <Field label={t("Аптека")}><input value={pharmacy} onChange={e => setPharmacy(e.target.value)} /></Field>
        <Field label={t("Валюта оплаты")}><CurrencyBar currencies={currencies} value={currency} onChange={setCurrency} /></Field>
        <Field label={t("Способ оплаты")}><select value={method} onChange={e => setMethod(e.target.value)}>
          {Object.entries(METHODS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field>
      </div>
      <div className="pay-sum">
        <div className="row between"><span>{t("Сумма заказа")}</span><b>{money(cart.total)}</b></div>
        <div className="row between"><span>{t("Скидка по программе лояльности (")}{cart.discountPct}%)</span><b className="ok">−{money(cart.discountAmount)}</b></div>
        <div className="row between"><span>{t("К оплате")}</span><b>{money(cart.toPay)}</b></div>
        {cur && cur.code !== "BYN" && <div className="row between"><span>{t("В валюте (")}{cur.scale > 1 ? `${cur.scale} ${cur.code}` : `1 ${cur.code}`} = {cur.rate} BYN)</span>
          <b className="total">{fmtCur(convert(cart.toPay, cur), cur.code)}</b></div>}
        <p className="muted small">{t("Скидка: 3 % от 50 BYN, 5 % от 100 BYN, +2 % при трех и более полученных заказах за 90 дней (не более 7 %).")}</p>
      </div>
      <button className="btn primary" onClick={checkout}>{t("Оформить заказ")}</button>
    </div> : <div className="row between" style={{ marginTop: 14, gap: 12 }}>
      <p className="muted small" style={{ margin: 0 }}>
        {t("Сумма: {0}", money(cart.total))}
        {cur && cur.code !== "BYN" && <> · <b>{fmtCur(convert(cart.total, cur), cur.code)}</b></>}
        {". "}
        {t("Заказ в аптеке оформляет и оплачивает глава семьи.")}
      </p>
      <button className="btn primary" onClick={submitToAdmin}>{t("Отправить список главе семьи")}</button>
    </div>)}
  </Card>;
}

// ---------------------------------------------------------------- курсы валют (только сисадмин)
export function Rates({ onUpdated }: { onUpdated?: () => void }) {
  const [list, setList] = useState<any[]>([]);
  const [editItem, setEditItem] = useState<any>(null);
  const [rateVal, setRateVal] = useState("");
  const [calcAmt, setCalcAmt] = useState("100");
  const [calcCode, setCalcCode] = useState("BYN");
  const toast = useToast();
  const load = () => { api("/currencies").then(setList).catch(e => toast(e.message, true)); onUpdated?.(); };
  useEffect(() => { api("/currencies").then(setList).catch(e => toast(e.message, true)); }, []);
  const saveRate = async () => {
    if (!editItem || !rateVal.trim()) return;
    try {
      await api(`/currencies/${editItem.code}`, { method: "PUT", body: { rate: +rateVal.replace(",", "."), scale: editItem.scale } });
      toast(t("Курс сохранен")); setEditItem(null); load();
    } catch (e: any) { toast(e.message, true); }
  };
  const refresh = async () => {
    try { const r = await api("/currencies/refresh", { body: {} }); toast(r.updated.length ? t("Курсы НБРБ загружены: {0}", r.updated.join(", ")) : t("Сайт НБРБ недоступен, курсы не изменились"), !r.updated.length); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const srcCur = list.find(c => c.code === calcCode);
  const numAmt = Math.max(0, +String(calcAmt).replace(",", ".") || 0);
  const inByn = srcCur ? (srcCur.code === "BYN" ? numAmt : numAmt * srcCur.rate / srcCur.scale) : numAmt;
  return <Card title={t("Курсы валют и конвертер")} actions={<button className="btn small" onClick={refresh}>{t("Загрузить курсы НБРБ")}</button>}>
    {list.length > 0 && <div className="row gap" style={{ flexWrap: "wrap", alignItems: "center", marginBottom: 12, padding: "10px 12px", background: "var(--surface-2, #f8fafc)", borderRadius: 10 }}>
      <span className="muted small">{t("Быстрый пересчет:")}</span>
      <input type="number" min="0" step="any" value={calcAmt} onChange={e => setCalcAmt(e.target.value)} style={{ width: 110 }} />
      <select value={calcCode} onChange={e => setCalcCode(e.target.value)} style={{ width: "auto", minWidth: 90 }}>
        {list.map(c => <option key={c.code} value={c.code}>{c.code}</option>)}
      </select>
      <span className="muted">=</span>
      <div className="row gap" style={{ flexWrap: "wrap" }}>
        {list.filter(c => c.code !== calcCode).map(c => <span key={c.code} className="badge b-new" style={{ fontSize: 13 }}>
          {fmtCur(c.code === "BYN" ? Math.round(inByn * 100) / 100 : convert(inByn, c), c.code)}
        </span>)}
      </div>
    </div>}
    <DataTable rows={list} cols={[
      { key: "c", title: t("Валюта"), render: c => <><b>{c.code}</b> {c.symbol} <span className="muted small">{lang === "en" ? c.nameEn : c.name}</span></> },
      { key: "r", title: t("Курс"), render: c => c.code === "BYN" ? t("базовая валюта") : `${c.scale} ${c.code} = ${c.rate} BYN` },
      { key: "u", title: t("Обновлен"), render: c => <span className="small">{fmtDate(c.updatedAt, true)} · {c.source === "nbrb" ? t("НБРБ") : c.source === "base" ? "—" : t("вручную")}</span> },
      { key: "x", title: "", render: c => c.code !== "BYN" && <button className="btn small" onClick={() => { setEditItem(c); setRateVal(String(c.rate)); }}>{t("Изменить")}</button> }]} />
    {editItem && <Modal title={t("Курс валюты {0}", editItem.code)} onClose={() => setEditItem(null)}>
      <Field label={t("Сколько BYN за {0} {1}", editItem.scale, editItem.code)}>
        <input type="number" step="any" min="0.0001" value={rateVal} onChange={e => setRateVal(e.target.value)} autoFocus />
      </Field>
      <div className="row end gap"><button className="btn" onClick={() => setEditItem(null)}>{t("Отмена")}</button><button className="btn primary" onClick={saveRate}>{t("Сохранить")}</button></div>
    </Modal>}
  </Card>;
}

// ---------------------------------------------------------------- история заказов
function Orders({ role }: { role: Role }) {
  const [list, setList] = useState<any[]>([]);
  const toast = useToast();
  const load = () => api("/orders").then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const status = async (o: any, s: string) => {
    try { await api(`/orders/${o.id}/status`, { method: "PATCH", body: { status: s } }); toast(s === "RECEIVED" ? t("Заказ получен, остатки аптечки пополнены") : t("Заказ отменен")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Card title={t("История заказов")} actions={role === "ADMIN" && <ReportBar url="/reports/pharmacy" filePrefix="pharmacy_report" />}>
    <DataTable rows={list} empty={t("Заказов еще не было")} cols={[
      { key: "i", title: "№", render: o => o.id },
      { key: "d", title: t("Дата"), render: o => fmtDate(o.placedAt || o.createdAt, true) },
      { key: "c", title: t("Оформил"), render: o => tName(o.createdBy) },
      { key: "p", title: t("Аптека"), render: o => <span className="small">{o.pharmacy ? tAddr(o.pharmacy) : "—"}</span> },
      { key: "s", title: t("Состав"), render: o => <span className="small">{o.items.map((i: any) => `${tDrug(i.name)} × ${i.quantity}${i.patientName ? ` (${i.patientName === "для семьи" ? t("для всей семьи") : tName(i.patientName.split(" ")[0])})` : ""}`).join("; ")}</span> },
      { key: "t", title: t("Сумма"), render: o => <>{money(o.total)}{o.discountPct > 0 && <div className="ok small">{t("Скидка")} {o.discountPct}%</div>}</> },
      { key: "pay", title: t("К оплате"), render: o => <><b>{money(o.toPay)}</b>{o.currency !== "BYN" && <div className="small">{fmtCur(o.toPayCurrency, o.currency)} <span className="muted">{t("по курсу")} {o.rate}{o.rateScale > 1 ? t(" за {0}", o.rateScale) : ""}</span></div>}
        <div className="muted small">{METHODS[o.paymentMethod] ? t(METHODS[o.paymentMethod]) : o.paymentMethod}</div></> },
      { key: "st", title: t("Статус"), render: o => <><Badge value={o.status} />{o.receivedAt && <div className="muted small">{fmtDate(o.receivedAt, true)}</div>}</> },
      { key: "x", title: "", render: o => role === "ADMIN" && o.status === "PLACED" && <div className="row gap"><button className="btn small primary" onClick={() => status(o, "RECEIVED")}>{t("Получен")}</button>
        <button className="btn small ghost" onClick={() => status(o, "CANCELLED")}>{t("Отменить")}</button></div> }]} />
  </Card>;
}
