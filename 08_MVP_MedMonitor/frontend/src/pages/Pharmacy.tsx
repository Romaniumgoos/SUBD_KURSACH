// Аптечка семьи: остатки лекарств с расчетом «на сколько дней хватит»,
// справочник товаров (импорт/экспорт JSON, XML, CSV), корзина и история заказов.
import React, { useEffect, useRef, useState } from "react";
import { api, download, fmtDate, money, Role } from "../api";
import { Badge, Card, DataTable, Field, Modal, Stat, useSort, useToast } from "../ui";
import { t, locale, tLabel, lang } from "../i18n";

type Tab = "stock" | "catalog" | "cart" | "orders";

export function Pharmacy({ role, onCart, cartCount, start = "stock" }: { role: Role; onCart: () => void; cartCount: number; start?: Tab }) {
  const [tab, setTab] = useState<Tab>(start);
  useEffect(() => setTab(start), [start]);
  return <div className="stack">
    <div className="tabs">
      <button className={tab === "stock" ? "active" : ""} onClick={() => setTab("stock")}>{t("Остатки")}</button>
      <button className={tab === "catalog" ? "active" : ""} onClick={() => setTab("catalog")}>{t("Купить")}</button>
      <button className={tab === "cart" ? "active" : ""} onClick={() => setTab("cart")}>{t("Корзина")}{cartCount ? ` (${cartCount})` : ""}</button>
      <button className={tab === "orders" ? "active" : ""} onClick={() => setTab("orders")}>{t("История заказов")}</button>
    </div>
    {tab === "stock" && <Stock role={role} onCart={onCart} />}
    {tab === "catalog" && <Products role={role} onCart={onCart} shop />}
    {tab === "cart" && <CartView role={role} onChange={onCart} goOrders={() => setTab("orders")} />}
    {tab === "orders" && <><Orders role={role} />{role === "ADMIN" && <Rates />}</>}
  </div>;
}

// ---------------------------------------------------------------- остатки
function Stock({ role, onCart }: { role: Role; onCart: () => void }) {
  const [list, setList] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const toast = useToast();
  const load = () => api("/stock").then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
  const low = list.filter(s => s.daysLeft != null && s.daysLeft <= s.minDays);
  const add = async (s: any) => {
    try { await api("/cart/items", { body: { productId: s.productId, patientId: s.patientId, quantity: 1 } }); toast(t("«{0}» добавлено в корзину", s.name)); onCart(); }
    catch (e: any) { toast(e.message, true); }
  };
  const admin = role === "ADMIN";
  return <>
    <div className="stats">
      <Stat label={t("Позиций в аптечке")} value={list.length} />
      <Stat label={t("Заканчиваются")} value={low.length} tone={low.length ? "warn" : ""} hint={t("запаса меньше минимального")} />
      <Stat label={t("Стоимость запаса")} value={money(list.reduce((a, s) => a + s.price * s.quantity / Math.max(1, s.packSize), 0))} hint={t("по текущим ценам")} />
    </div>
    <Card title={t("Остатки лекарств")} actions={admin && <button className="btn small primary" onClick={() => setEdit({ quantity: 0, minDays: 5 })}>{t("+ Позиция")}</button>}>
      <DataTable rows={list} empty={t("Аптечка пуста")} cols={[
        ...(role !== "PATIENT" ? [{ key: "p", title: t("Для кого"), render: (s: any) => tLabel(s.patientName) }] : []),
        { key: "n", title: t("Препарат"), render: s => <><b>{s.name}</b> {s.strength}<div className="muted small">{s.form}</div></> },
        { key: "q", title: t("Остаток"), render: s => `${s.quantity} ${s.unit}` },
        { key: "u", title: t("Расход в сутки"), render: s => s.dailyUse ? `${s.dailyUse} ${s.unit}` : <span className="muted small">{t("не назначено")}</span> },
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
  const toast = useToast();
  useEffect(() => { api("/members").then(setMembers).catch(() => {}); api("/products").then(setProducts).catch(() => {}); }, []);
  const save = async () => {
    try { await api("/stock", { method: "PUT", body: { patientId: +f.patientId, productId: +f.productId, quantity: +f.quantity, minDays: +f.minDays } }); toast(t("Остаток сохранен")); onSaved(); onClose(); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={item.id ? t("Остаток: {0}", item.name) : t("Новая позиция аптечки")} onClose={onClose}>
    {!item.id && <div className="grid2">
      <Field label={t("Для кого")}><select value={f.patientId || ""} onChange={e => setF({ ...f, patientId: e.target.value })}><option value="">—</option>
        {members.map(m => <option key={m.id} value={m.id}>{m.firstName} ({t(m.relation)})</option>)}</select></Field>
      <Field label={t("Препарат")}><select value={f.productId || ""} onChange={e => setF({ ...f, productId: e.target.value })}><option value="">—</option>
        {products.map(p => <option key={p.id} value={p.id}>{p.name} {p.strength}</option>)}</select></Field></div>}
    <div className="grid2">
      <Field label={t("Остаток (единиц)")}><input type="number" min={0} step="any" value={f.quantity} onChange={e => setF({ ...f, quantity: e.target.value })} /></Field>
      <Field label={t("Предупреждать, если хватит меньше чем на (дней)")}><input type="number" min={1} value={f.minDays} onChange={e => setF({ ...f, minDays: e.target.value })} /></Field></div>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

// ---------------------------------------------------------------- справочник товаров
export function Products({ role, onCart, shop = false }: { role: Role; onCart?: () => void; shop?: boolean }) {
  const [list, setList] = useState<any[]>([]);
  const [members, setMembers] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [edit, setEdit] = useState<any>(null);
  const [buy, setBuy] = useState<any>(null);
  const { sort, toggle, qs } = useSort("name");
  const file = useRef<HTMLInputElement>(null);
  const toast = useToast();
  const admin = role === "ADMIN" && !shop;
  const load = () => api(`/products?q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}&${qs}`).then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, [q, cat, qs]);
  useEffect(() => { if (role === "ADMIN") api("/members").then(setMembers).catch(() => {}); }, [role]);
  const add = async (p: any, patientId?: number) => {
    try { await api("/cart/items", { body: { productId: p.id, patientId, quantity: 1 } }); toast(t("«{0}» добавлено в корзину", p.name)); onCart?.(); setBuy(null); }
    catch (e: any) { toast(e.message, true); }
  };
  const remove = async (p: any) => {
    if (!window.confirm(t("Удалить «{0}»?", p.name))) return;
    try { const r = await api(`/products/${p.id}`, { method: "DELETE" }); toast(r?.result === "archived" ? t("Товар используется — перенесен в архив") : t("Товар удален")); load(); } catch (e: any) { toast(e.message, true); }
  };
  const imp = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return;
    const form = new FormData(); form.append("file", f);
    try { const r = await api("/products/import", { form }); toast(t("Импортировано записей: {0}", r.imported)); load(); } catch (err: any) { toast(err.message, true); }
    e.target.value = "";
  };
  return (
    <Card title={admin ? t("Справочник лекарств и товаров") : t("Лекарства и товары")} actions={<>
      <input className="search" placeholder={t("Название, код или АТХ")} value={q} onChange={e => setQ(e.target.value)} />
      <select value={cat} onChange={e => setCat(e.target.value)}><option value="">{t("Все категории")}</option>{["Лекарство", "Расходник", "Прибор"].map(c => <option key={c} value={c}>{t(c)}</option>)}</select>
      {admin && <>
        <button className="btn small" onClick={() => download("/products/export?format=json", "products.json")}>JSON</button>
        <button className="btn small" onClick={() => download("/products/export?format=xml", "products.xml")}>XML</button>
        <button className="btn small" onClick={() => download("/products/export?format=csv", "products.csv")}>CSV</button>
        <button className="btn small" onClick={() => file.current?.click()}>{t("Импорт…")}</button>
        <input ref={file} type="file" accept=".json,.xml,.csv" hidden onChange={imp} />
        <button className="btn small primary" onClick={() => setEdit({ category: "Лекарство", packSize: 1, unit: "шт", price: 0 })}>{t("+ Добавить")}</button></>}</>}>
      <DataTable sort={sort} onSort={toggle} rows={list} cols={[
        { key: "c", title: t("Код"), sort: "code", render: p => <span className="muted small">{p.code}</span> },
        { key: "n", title: t("Наименование"), sort: "name", render: p => <><b>{p.name}</b> {p.strength}{!p.isActive && <span className="muted small"> {t("(архив)")}</span>}<div className="muted small">{p.form}{p.atcCode && t(" · АТХ {0}", p.atcCode)}</div></> },
        { key: "k", title: t("Категория"), sort: "category", render: p => t(p.category) },
        { key: "s", title: t("Упаковка"), render: p => `${p.packSize} ${p.unit}` },
        { key: "p", title: t("Цена"), sort: "price", render: p => money(p.price) },
        { key: "a", title: "", render: p => admin
          ? <div className="row gap"><button className="btn small" onClick={() => setEdit(p)}>{t("Изменить")}</button><button className="btn small danger" onClick={() => remove(p)}>{t("Удалить")}</button></div>
          : role !== "DOCTOR" && <button className="btn small primary" onClick={() => role === "ADMIN" ? setBuy(p) : add(p)}>{t("В корзину")}</button> }]} />
      {edit && <ProductModal item={edit} onClose={() => setEdit(null)} onSaved={load} />}
      {buy && <Modal title={t("Для кого «{0}»?", buy.name)} onClose={() => setBuy(null)}>
        <div className="row gap" style={{ flexWrap: "wrap" }}>{members.map(m => <button key={m.id} className="btn" onClick={() => add(buy, m.id)}>{m.firstName} ({t(m.relation)})</button>)}
          <button className="btn ghost" onClick={() => add(buy)}>{t("Для всей семьи")}</button></div>
      </Modal>}
    </Card>
  );
}

function ProductModal({ item, onClose, onSaved }: { item: any; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<any>(item);
  const toast = useToast();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const save = async () => {
    const body = { ...f, packSize: +f.packSize, price: +String(f.price).replace(",", ".") };
    try {
      if (item.id) await api(`/products/${item.id}`, { method: "PUT", body }); else await api("/products", { body });
      toast(t("Сохранено")); onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={item.id ? t("Изменение товара") : t("Новый товар")} onClose={onClose}>
    <div className="vgrid"><Field label={t("Код (A-Z, 0-9, -)")}><input value={f.code || ""} onChange={set("code")} placeholder="BIS-5" /></Field>
      <Field label={t("Наименование")}><input value={f.name || ""} onChange={set("name")} /></Field>
      <Field label={t("Категория")}><select value={f.category} onChange={set("category")}>{["Лекарство", "Расходник", "Прибор"].map(c => <option key={c} value={c}>{t(c)}</option>)}</select></Field></div>
    <div className="vgrid"><Field label={t("Форма")}><input value={f.form || ""} onChange={set("form")} placeholder={t("таблетки")} /></Field>
      <Field label={t("Дозировка")}><input value={f.strength || ""} onChange={set("strength")} placeholder={t("5 мг")} /></Field>
      <Field label={t("Код АТХ")}><input value={f.atcCode || ""} onChange={set("atcCode")} /></Field></div>
    <div className="vgrid"><Field label={t("В упаковке")}><input type="number" min={1} value={f.packSize} onChange={set("packSize")} /></Field>
      <Field label={t("Единица")}><input value={f.unit || ""} onChange={set("unit")} /></Field>
      <Field label={t("Цена, BYN")}><input value={f.price} onChange={set("price")} /></Field></div>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

// ---------------------------------------------------------------- корзина
const METHODS: Record<string, string> = { CARD: t("Банковская карта"), CASH: t("Наличные"), ERIP: t("ЕРИП") };
// пересчет суммы из BYN в валюту: rate – BYN за scale единиц валюты
export const convert = (byn: number, c?: any) => c ? Math.round(byn * c.scale / c.rate * 100) / 100 : byn;
export const fmtCur = (v: number, code: string) => `${v.toLocaleString(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${code}`;

function CartView({ role, onChange, goOrders }: { role: Role; onChange: () => void; goOrders: () => void }) {
  const [cart, setCart] = useState<any>(null);
  const [currencies, setCurrencies] = useState<any[]>([]);
  const [currency, setCurrency] = useState("BYN");
  const [method, setMethod] = useState("CARD");
  const [pharmacy, setPharmacy] = useState("Аптека «Белфармация» №12, ул. Притыцкого, 32");
  const toast = useToast();
  const load = () => api("/cart").then(setCart).catch(e => toast(e.message, true));
  useEffect(() => { load(); api("/currencies").then(setCurrencies).catch(() => {}); }, []);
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
    <DataTable<any> rows={cart.items} empty={t("Корзина пуста — добавьте лекарства из остатков, советов помощника или раздела «Купить»")} cols={[
      { key: "n", title: t("Товар"), render: i => <><b>{i.name}</b><div className="muted small">{i.code}</div></> },
      ...(role === "ADMIN" ? [{ key: "p", title: t("Для кого"), render: (i: any) => i.patientName ? tLabel(i.patientName) : t("вся семья") }] : []),
      { key: "q", title: t("Количество"), render: i => <div className="row gap"><button className="btn small" onClick={() => qty(i, i.quantity - 1)}>−</button><b>{i.quantity}</b><button className="btn small" onClick={() => qty(i, i.quantity + 1)}>+</button></div> },
      { key: "u", title: t("Цена"), render: i => money(i.unitPrice) },
      { key: "s", title: t("Сумма"), render: i => money(i.unitPrice * i.quantity) },
      { key: "x", title: "", render: i => <button className="btn small ghost" onClick={() => qty(i, 0)}>{t("Удалить")}</button> }]} />
    {cart.items.length > 0 && (role === "ADMIN" ? <div className="checkout pay">
      <div className="pay-grid">
        <Field label={t("Аптека")}><input value={pharmacy} onChange={e => setPharmacy(e.target.value)} /></Field>
        <Field label={t("Валюта оплаты")}><select value={currency} onChange={e => setCurrency(e.target.value)}>
          {currencies.map(c => <option key={c.code} value={c.code}>{c.code} — {lang === "en" ? c.nameEn : c.name}</option>)}</select></Field>
        <Field label={t("Способ оплаты")}><select value={method} onChange={e => setMethod(e.target.value)}>
          {Object.entries(METHODS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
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
      <p className="muted small" style={{ margin: 0 }}>{t("Сумма: {0}. Заказ в аптеке оформляет и оплачивает глава семьи.", money(cart.total))}</p>
      <button className="btn primary" onClick={submitToAdmin}>{t("Отправить список главе семьи")}</button>
    </div>)}
  </Card>;
}

// ---------------------------------------------------------------- курсы валют (глава семьи)
function Rates() {
  const [list, setList] = useState<any[]>([]);
  const [editItem, setEditItem] = useState<any>(null);
  const [rateVal, setRateVal] = useState("");
  const toast = useToast();
  const load = () => api("/currencies").then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, []);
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
  return <Card title={t("Курсы валют для оплаты")} actions={<button className="btn small" onClick={refresh}>{t("Загрузить курсы НБРБ")}</button>}>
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
  return <Card title={t("История заказов")} actions={role === "ADMIN" && <>
    <button className="btn small" onClick={() => download("/reports/pharmacy?format=pdf", "pharmacy.pdf")}>{t("Отчет PDF")}</button>
    <button className="btn small" onClick={() => download("/reports/pharmacy?format=xlsx", "pharmacy.xlsx")}>Excel</button>
    <button className="btn small" onClick={() => download("/reports/pharmacy?format=docx", "pharmacy.docx")}>Word</button></>}>
    <DataTable rows={list} empty={t("Заказов еще не было")} cols={[
      { key: "i", title: "№", render: o => o.id },
      { key: "d", title: t("Дата"), render: o => fmtDate(o.placedAt || o.createdAt, true) },
      { key: "c", title: t("Оформил"), render: o => o.createdBy },
      { key: "p", title: t("Аптека"), render: o => <span className="small">{o.pharmacy || "—"}</span> },
      { key: "s", title: t("Состав"), render: o => <span className="small">{o.items.map((i: any) => `${i.name} × ${i.quantity}${i.patientName ? ` (${i.patientName.split(" ")[0]})` : ""}`).join("; ")}</span> },
      { key: "t", title: t("Сумма"), render: o => <>{money(o.total)}{o.discountPct > 0 && <div className="ok small">{t("Скидка")} {o.discountPct}%</div>}</> },
      { key: "pay", title: t("К оплате"), render: o => <><b>{money(o.toPay)}</b>{o.currency !== "BYN" && <div className="small">{fmtCur(o.toPayCurrency, o.currency)} <span className="muted">{t("по курсу")} {o.rate}{o.rateScale > 1 ? t(" за {0}", o.rateScale) : ""}</span></div>}
        <div className="muted small">{METHODS[o.paymentMethod] || o.paymentMethod}</div></> },
      { key: "st", title: t("Статус"), render: o => <><Badge value={o.status} />{o.receivedAt && <div className="muted small">{fmtDate(o.receivedAt, true)}</div>}</> },
      { key: "x", title: "", render: o => role === "ADMIN" && o.status === "PLACED" && <div className="row gap"><button className="btn small primary" onClick={() => status(o, "RECEIVED")}>{t("Получен")}</button>
        <button className="btn small ghost" onClick={() => status(o, "CANCELLED")}>{t("Отменить")}</button></div> }]} />
  </Card>;
}
