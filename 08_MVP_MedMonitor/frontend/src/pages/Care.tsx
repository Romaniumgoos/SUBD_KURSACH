// Сопровождение члена семьи: главная «Сегодня» с кнопкой «Мне плохо»,
// лекарства и план приема, назначения (врач или глава семьи).
import React, { useEffect, useState } from "react";
import { api, clinicNow, clinicToday, fmtDate, money, Role } from "../api";
import { Badge, Card, DataTable, Field, Modal, Stat, useToast } from "../ui";
import { LineChart } from "../charts";
import { VitalsMini } from "./Vitals";
import { t, locale, tDrug, tDose, tInstr, tName, tServer } from "../i18n";
import { MedicineAutocomplete, MedicineRef } from "../medicines";

const p2 = (n: number) => String(n).padStart(2, "0");
export const hm = (s: string) => { const d = new Date(s); return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`; };
const nowUtc = clinicNow; // текущее время семьи (Минск)
export function ago(s?: string | null) {
  if (!s) return t("нет данных");
  const min = Math.round((nowUtc() - new Date(s).getTime()) / 60000);
  if (min < 1) return t("только что");
  if (min < 60) return t("{0} мин назад", min);
  const h = Math.round(min / 60);
  if (h < 48) return t("{0} ч назад", h);
  return t("{0} сут назад", Math.round(h / 24));
}

export const INTAKE_RU: Record<string, string> = { PLANNED: "Запланирован", TAKEN: "Принят", SKIPPED: "Пропущен (отказ)", MISSED: "Не отмечен" };

// ---------------------------------------------------------------- кнопка «Мне плохо»
export function SosButton({ onDone }: { onDone?: () => void }) {
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const toast = useToast();
  const send = async () => {
    try {
      await api("/sos", { body: { comment } });
      toast(t("Сигнал отправлен главе семьи и семейному врачу. При угрозе жизни звоните 103"), true);
      setOpen(false); setComment(""); onDone?.();
    } catch (e: any) { toast(e.message, true); }
  };
  const quick = ["Болит в груди", "Кружится голова", "Трудно дышать", "Упал(а)", "Высокое давление"];
  return <>
    <button className="sos" onClick={() => setOpen(true)}><b>{t("Мне плохо")}</b><small>{t("сообщить родным и врачу")}</small></button>
    {open && <Modal title={t("Сообщить, что вам плохо")} onClose={() => setOpen(false)}>
      <p>{t("Сигнал сразу получат глава семьи и семейный врач (критический уровень, без ожидания). Если состояние угрожает жизни — звоните")} <b>103</b>.</p>
      <div className="chips" style={{ marginBottom: 8 }}>{quick.map(q => <button key={q} className="btn small" onClick={() => setComment(t(q))}>{t(q)}</button>)}</div>
      <Field label={t("Что случилось (необязательно)")}><input value={comment} maxLength={200} onChange={e => setComment(e.target.value)} placeholder={t("Например, болит голова, давление 180")} /></Field>
      <div className="row end gap"><button className="btn" onClick={() => setOpen(false)}>{t("Отмена")}</button><button className="btn danger" onClick={send}>{t("Отправить сигнал")}</button></div>
    </Modal>}
  </>;
}

// ---------------------------------------------------------------- «Сегодня»
export function PatientToday({ patientId, go, refresh, onCart }: { patientId: number; go: (page: string) => void; refresh: number; onCart?: () => void }) {
  const [d, setD] = useState<any>(null);
  const [tele, setTele] = useState<any[]>([]);
  const [latest, setLatest] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [tick, setTick] = useState(0);
  const toast = useToast();
  const load = () => {
    api(`/me/today`).then(setD).catch(e => toast(e.message, true));
    api(`/patients/${patientId}/telemetry?hours=24`).then(setTele).catch(() => {});
    api(`/patients/${patientId}/vitals/latest`).then(setLatest).catch(() => {});
  };
  useEffect(() => { api("/auth/me").then(m => setName(tName((m.fullName || "").split(" ")[1] || ""))).catch(() => {}); }, []);
  useEffect(load, [patientId, refresh, tick]);
  if (!d) return <div className="muted pad">{t("Загрузка…")}</div>;
  const v = d.vitals;
  const mark = async (i: any, status: string) => {
    try { await api(`/intakes/${i.id}`, { body: { status } }); toast(status === "TAKEN" ? t("Прием «{0}» отмечен", tDrug(i.drugName)) : t("Пропуск отмечен")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const seen = async (a: any) => { await api(`/alerts/${a.id}/confirm`, { method: "POST" }); toast(t("Отмечено: вы ознакомились с уведомлением")); load(); };
  const toCart = async (s: any) => {
    try { await api("/cart/items", { body: { productId: s.id, patientId, quantity: 1 } }); toast(t("«{0}» добавлено в корзину аптечки", tDrug(s.title))); onCart?.(); }
    catch (e: any) { toast(e.message, true); }
  };

  const pulseBad = v.Pulse != null && (v.Pulse < v.PulseMin || v.Pulse > v.PulseMax);
  const spo2Bad = v.SpO2 != null && v.SpO2 < v.SpO2Min;
  const sys = latest.find(x => x.Code === "BP_SYS"), dia = latest.find(x => x.Code === "BP_DIA");
  const bpBad = sys?.InNorm === false || dia?.InNorm === false;
  const silentH = v.LastSeen ? (nowUtc() - new Date(v.LastSeen).getTime()) / 3600000 : null;
  const deviceSilent = v.HasDevice && (silentH == null || silentH > 12);
  const critical = d.alerts.some((a: any) => a.level === "CRITICAL");
  const status = critical ? { tone: "danger", text: t("Есть критическое уведомление — родные и врач уже оповещены. При ухудшении звоните 103") }
    : pulseBad || spo2Bad || bpBad ? { tone: "warn", text: t("Последнее измерение вне вашей нормы — обратите внимание") }
    : deviceSilent ? { tone: "warn", text: t("Часы давно не передавали данные — наденьте их и проверьте подключение") }
    : { tone: "ok", text: t("Показатели в пределах нормы, система продолжает наблюдение") };

  const due = d.intakes.filter((i: any) => i.status === "PLANNED" && new Date(i.scheduledAt).getTime() <= nowUtc() + 3600000);
  const tasks: { tone: string; title: React.ReactNode; detail?: React.ReactNode; action?: React.ReactNode }[] = [];
  d.alerts.forEach((a: any) => tasks.push({ tone: a.level === "CRITICAL" ? "danger" : a.level === "HIGH" ? "warn" : "info",
    title: tServer(a.title), detail: <>{t("Уведомление от")} {fmtDate(a.at, true)} · <Badge value={a.level} /></>,
    action: <button className="btn small primary" onClick={() => seen(a)}>{a.level === "CRITICAL" ? t("Подтвердить") : t("Ознакомлен")}</button> }));
  due.forEach((i: any) => tasks.push({ tone: "info", title: t("Примите {0}, {1}", tDrug(i.drugName), tDose(i.dosage)), detail: t("в {0} · {1}", hm(i.scheduledAt), tInstr(i.instructions)),
    action: <><button className="btn small primary" onClick={() => mark(i, "TAKEN")}>{t("Принял")}</button><button className="btn small" onClick={() => mark(i, "SKIPPED")}>{t("Пропустить")}</button></> }));
  d.stock.forEach((s: any) => tasks.push({ tone: "warn", title: t("Заканчивается «{0}»", tDrug(s.title)), detail: t("{0} — пополните аптечку", tDose(s.detail)),
    action: <button className="btn small" onClick={() => toCart(s)}>{t("В корзину")}</button> }));
  if (deviceSilent) tasks.push({ tone: "warn", title: t("Смарт-часы не передают данные"), detail: t("последняя связь: {0}. Наденьте часы и проверьте, что включен «Мониторинг»", ago(v.LastSeen)) });

  const steps = v.Steps ?? 0, goal = 6000;
  const labels = tele.map(it => hm(it.t));
  return (
    <div className="stack">
      <div className="today-top">
        <div className={"hero " + status.tone}>
          <div><h3>{name ? t("Здравствуйте, {0}!", name) : t("Здравствуйте!")}</h3><p>{status.text}</p></div>
          <div className="hero-meta">{v.HasDevice ? <>⌚ {deviceSilent ? t("часы не на связи") : t("часы на связи")} · {ago(v.LastSeen)}</> : t("Смарт-часы не подключены")}</div>
        </div>
        <SosButton onDone={() => setTick(it => it + 1)} />
      </div>
      <div className="stats">
        <Stat label={t("Пульс")} value={v.Pulse ? v.Pulse + t(" уд/мин") : "—"} tone={pulseBad ? "warn" : ""} hint={v.SpO2 != null ? `SpO2 ${v.SpO2}% · ${t("ваша норма {0}–{1}", v.PulseMin, v.PulseMax)}` : t("ваша норма {0}–{1}", v.PulseMin, v.PulseMax)} />
        {sys && dia
          ? <Stat label={t("Давление")} value={`${sys.Value}/${dia.Value}`} tone={bpBad ? "warn" : ""} hint={ago(sys.At)} />
          : <Stat label={t("Сатурация SpO2")} value={v.SpO2 ? v.SpO2 + " %" : "—"} tone={spo2Bad ? "warn" : ""} hint={t("не ниже {0} %", v.SpO2Min)} />}
        <Stat label={t("Шаги сегодня")} value={steps.toLocaleString(locale())} hint={<span className="progress"><i style={{ width: Math.min(100, 100 * steps / goal) + "%" }} /></span> as any} />
        <Stat label={t("Лекарства сегодня")} value={t("{0} из {1}", d.intakes.filter((i: any) => i.status === "TAKEN").length, d.intakes.length)} hint={t("принято по плану")} />
      </div>
      <div className="grid2 wide-left">
        <Card title={t("Что нужно сделать{0}", tasks.length ? ` (${tasks.length})` : "")}>
          {tasks.length === 0 ? <div className="ok-box">{t("Все дела выполнены. Продолжайте следить за показателями и режимом приема.")}</div> :
            <ul className="tasks">{tasks.map((it, i) => <li key={i} className={"task " + it.tone}>
              <div><b>{it.title}</b>{it.detail && <small>{it.detail}</small>}</div>{it.action && <div className="row gap">{it.action}</div>}</li>)}</ul>}
        </Card>
        <div className="stack">
          <VitalsMini patientId={patientId} go={go} refresh={refresh} />
          <Card title={t("Семейный врач")}>
            {d.doctors.length ? d.doctors.map((x: any) => <div key={x.id} className="small"><b>{tName(x.title)}</b> — {tInstr(x.detail)}{x.level && <>, {x.level}</>}</div>)
              : <div className="muted small">{t("Врач не подключен — глава семьи может открыть ему доступ")}</div>}
          </Card>
        </div>
      </div>
      <div className="grid2">
        <Card title={t("Лекарства на сегодня")} actions={<button className="btn small" onClick={() => go("meds")}>{t("Весь план")}</button>}>
          <IntakeList list={d.intakes} onMark={mark} />
        </Card>
        <Card title={t("Пульс за сутки")}>
          <LineChart labels={labels} height={180} series={[{ name: t("Пульс"), color: "#dc2626", values: tele.map(it => it.Pulse), band: [v.PulseMin, v.PulseMax] }]} yMin={40} yMax={140} />
        </Card>
      </div>
    </div>
  );
}

export function IntakeList({ list, onMark }: { list: any[]; onMark?: (i: any, s: string) => void }) {
  if (!list.length) return <div className="muted">{t("На сегодня препараты не назначены")}</div>;
  return <ul className="intakes">{list.map(i => {
    const sched = new Date(i.scheduledAt).getTime();
    const now = nowUtc();
    const late = i.status === "PLANNED" && sched < now;
    const canMark = !!onMark && (i.status === "PLANNED" || i.status === "MISSED") && sched <= now + 3600000 && sched >= now - 24 * 3600000;
    const soon = !!onMark && i.status === "PLANNED" && sched > now + 3600000;
    return <li key={i.id} className={"intake " + i.status.toLowerCase() + (late ? " late" : "")}>
      <span className="intake-time">{hm(i.scheduledAt)}</span>
      <div><b>{tDrug(i.drugName)}</b>, {tDose(i.dosage)}<small>{tInstr(i.instructions)}</small></div>
      <span className="intake-status">{i.status === "TAKEN" && i.markedAt ? t("принят в {0}", hm(i.markedAt)) : late ? t("пора принять") : t(INTAKE_RU[i.status] || i.status)}</span>
      {canMark ? <div className="row gap"><button className="btn small primary" onClick={() => onMark(i, "TAKEN")}>{t("Принял")}</button>
        <button className="btn small" onClick={() => onMark(i, "SKIPPED")}>{t("Пропустить")}</button></div>
        : soon ? <span className="muted small">{t("откроется за 1 ч")}</span> : null}
    </li>;
  })}</ul>;
}

// ---------------------------------------------------------------- лекарства члена семьи
export function Medications({ patientId, role, refresh }: { patientId: number; role: Role; refresh: number }) {
  const [today, setToday] = useState<any[]>([]);
  const [hist, setHist] = useState<any[]>([]);
  const [list, setList] = useState<any[]>([]);
  const [tick, setTick] = useState(0);
  const toast = useToast();
  const q = role === "PATIENT" ? "" : `&patientId=${patientId}`;
  const load = () => {
    api(`/intakes?days=1${q}`).then(setToday).catch(e => toast(e.message, true));
    api(`/intakes?days=14${q}`).then(setHist).catch(() => {});
    api(`/patients/${patientId}/prescriptions`).then(setList).catch(() => {});
  };
  useEffect(load, [patientId, refresh, tick]);
  const mark = async (i: any, status: string) => {
    try { await api(`/intakes/${i.id}`, { body: { status } }); toast(t("Отметка сохранена")); load(); } catch (e: any) { toast(e.message, true); }
  };
  const active = list.filter(p => p.status === "ACTIVE");
  const taken = hist.filter(i => i.status === "TAKEN").length, done = hist.filter(i => i.status !== "PLANNED").length;
  const short = active.filter(p => p.daysLeft != null && p.daysLeft <= 5);
  return (
    <div className="stack">
      <div className="stats">
        <Stat label={t("Активных назначений")} value={active.length} />
        <Stat label={t("Приверженность за 14 дней")} value={done ? Math.round(100 * taken / done) + " %" : "—"} tone={done && taken / done < 0.8 ? "warn" : ""} hint={t("доля принятых вовремя доз")} />
        <Stat label={t("Сегодня принято")} value={t("{0} из {1}", today.filter(i => i.status === "TAKEN").length, today.length)} />
        <Stat label={t("Скоро закончатся")} value={short.length} tone={short.length ? "warn" : ""} hint={t("запас в аптечке до 5 дней")} />
      </div>
      <div className="grid2">
        <Card title={t("План приема на сегодня")}><IntakeList list={today} onMark={role !== "DOCTOR" ? mark : undefined} />
          <p className="muted small">{t("Напоминание приходит в момент приема. Если прием не отмечен в течение 2 часов, он считается пропущенным, а при повторных пропусках система уведомит главу семьи.")}</p></Card>
        <Card title={t("Календарь приема за 14 дней")}><AdherenceGrid list={hist} /></Card>
      </div>
      <PrescriptionsCard patientId={patientId} role={role} onChange={() => setTick(it => it + 1)} />
    </div>
  );
}

export function AdherenceGrid({ list }: { list: any[] }) {
  const dm = (s: string) => { const d = new Date(s); return `${p2(d.getUTCDate())}.${p2(d.getUTCMonth() + 1)}`; };
  const days: string[] = [];
  for (let k = 13; k >= 0; k--) { const d = new Date(nowUtc() - k * 86400000); days.push(`${p2(d.getUTCDate())}.${p2(d.getUTCMonth() + 1)}`); }
  const drugs = Array.from(new Set(list.map(i => `${i.drugName}||${i.dosage}`)));
  if (!drugs.length) return <div className="muted">{t("Нет данных о приеме")}</div>;
  const cell = (drugKey: string, day: string) => list.filter(i => `${i.drugName}||${i.dosage}` === drugKey && dm(i.scheduledAt) === day);
  return <div className="table-wrap"><table className="adh">
    <thead><tr><th>{t("Препарат")}</th>{days.map(d => <th key={d}>{d.slice(0, 2)}</th>)}</tr></thead>
    <tbody>{drugs.map(dr => {
      const [name, dose] = dr.split("||");
      return <tr key={dr}><td>{tDrug(name)}, {tDose(dose)}</td>{days.map(d => <td key={d}>{cell(dr, d).map(i =>
        <i key={i.id} title={`${fmtDate(i.scheduledAt, true)} — ${t(INTAKE_RU[i.status] || i.status)}`} className={"dot " + i.status.toLowerCase()} />)}</td>)}</tr>;
    })}</tbody>
  </table>
    <div className="legend-inline"><span><i className="dot taken" />{t("принят")}</span><span><i className="dot missed" />{t("не отмечен")}</span><span><i className="dot skipped" />{t("отказ")}</span><span><i className="dot planned" />{t("запланирован")}</span></div>
  </div>;
}

// ---------------------------------------------------------------- назначения
export function PrescriptionsCard({ patientId, role, onChange }: { patientId: number; role: Role; onChange?: () => void }) {
  const [list, setList] = useState<any[]>([]);
  const [create, setCreate] = useState(false);
  const toast = useToast();
  const load = () => api(`/patients/${patientId}/prescriptions`).then(setList).catch(() => {});
  useEffect(() => { load(); }, [patientId]);
  const canEdit = role === "DOCTOR";
  const cancel = async (p: any) => {
    if (!window.confirm(t("Отменить назначение «{0}»? Будущие приемы будут удалены из плана.", tDrug(p.drugName)))) return;
    try { await api(`/prescriptions/${p.id}/cancel`, { method: "POST" }); toast(t("Назначение отменено")); load(); onChange?.(); } catch (e: any) { toast(e.message, true); }
  };
  return <Card title={t("Назначения и приверженность лечению")} actions={canEdit && <button className="btn small primary" onClick={() => setCreate(true)}>{role === "DOCTOR" ? t("Назначить препарат") : t("Добавить препарат")}</button>}>
    <DataTable rows={list} empty={t("Назначений нет")} cols={[
      { key: "d", title: t("Препарат"), render: p => <><b>{tDrug(p.drugName)}</b>, {tDose(p.dosage)}<div className="muted small">{p.atcCode && <>{t("АТХ")} {p.atcCode} · </>}{tInstr(p.instructions)}</div></> },
      { key: "t", title: t("Время приема"), render: p => p.times.join(", ") },
      { key: "p", title: t("Период"), render: p => t("{0} — {1}", fmtDate(p.startDate), p.endDate ? fmtDate(p.endDate) : t("постоянно")) },
      { key: "a", title: t("Приверженность (30 сут)"), render: p => p.adherence == null ? "—" :
        <span className={p.adherence < 80 ? "abn" : ""}>{p.adherence} % <span className="muted small">({p.taken} {t("из")} {p.taken + p.missed})</span></span> },
      { key: "k", title: t("В аптечке"), render: p => p.stockLeft == null ? <span className="muted small">{t("не учитывается")}</span> :
        <span className={p.daysLeft != null && p.daysLeft <= 5 ? "abn" : ""}>{p.stockLeft} {t("шт.")}{p.daysLeft != null && <span className="muted small"> {t("· на")} {p.daysLeft} {t("дн.")}</span>}</span> },
      { key: "w", title: t("Назначил"), render: p => tName(p.prescribedBy) },
      { key: "s", title: t("Статус"), render: p => <Badge value={"RX_" + p.status} /> },
      { key: "x", title: "", render: p => canEdit && p.status === "ACTIVE" && <button className="btn small danger" onClick={() => cancel(p)}>{t("Отменить")}</button> }]} />
    {create && <PrescribeModal patientId={patientId} role={role} onClose={() => setCreate(false)} onSaved={() => { load(); onChange?.(); }} />}
  </Card>;
}

function PrescribeModal({ patientId, role, onClose, onSaved }: { patientId: number; role: Role; onClose: () => void; onSaved: () => void }) {
  const [products, setProducts] = useState<any[]>([]);
  const [f, setF] = useState({ productId: "", drugName: "", dosage: "", instructions: "", times: "08:00", days: "", atcCode: "", units: "1" });
  const toast = useToast();
  useEffect(() => { api("/products?category=" + encodeURIComponent("Лекарство")).then(setProducts).catch(() => {}); }, []);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const pick = (id: string) => {
    const p = products.find(x => String(x.id) === id);
    setF({ ...f, productId: id, drugName: p?.name || f.drugName, dosage: p?.strength || f.dosage, atcCode: p?.atcCode || f.atcCode });
  };
  const pickPreset = (m: MedicineRef) => {
    const matched = products.find(x => x.code === m.code || x.id === m.id);
    setF(x => ({
      ...x,
      productId: matched ? String(matched.id) : "",
      drugName: m.name,
      dosage: m.strength,
      atcCode: m.atcCode,
    }));
  };
  const save = async () => {
    const times = f.times.split(/[ ,;]+/).filter(Boolean);
    const end = f.days ? clinicToday(+f.days - 1) : "";
    try {
      await api("/prescriptions", { body: { patientId, productId: f.productId ? +f.productId : null, drugName: f.drugName, dosage: f.dosage,
        instructions: f.instructions, atcCode: f.atcCode, unitsPerDose: +f.units.replace(",", ".") || 1, times, startDate: clinicToday(), endDate: end } });
      toast(t("Препарат добавлен: план приема и напоминания сформированы")); onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={role === "DOCTOR" ? t("Назначение препарата") : t("Препарат в план приема")} onClose={onClose}>
    <Field label={t("Препарат из справочника аптечки")}><select value={f.productId} onChange={e => pick(e.target.value)}>
      <option value="">{t("— ввести вручную —")}</option>
      {products.map(p => <option key={p.id} value={p.id}>{tDrug(p.name)} {tDose(p.strength)} ({tDose(p.form)}, {money(p.price)})</option>)}</select></Field>
    <div className="grid2"><Field label={t("Препарат")}>
        <MedicineAutocomplete value={f.drugName} onChange={v => setF({ ...f, drugName: v })} onSelect={pickPreset} products={products} placeholder={t("Например, Бисопролол")} />
      </Field>
      <Field label={t("Дозировка")}><input value={f.dosage} onChange={set("dosage")} placeholder={t("5 мг")} /></Field></div>
    <div className="grid2"><Field label={t("Время приема (через запятую)")}><input value={f.times} onChange={set("times")} placeholder="08:00, 20:00" /></Field>
      <Field label={t("Длительность, дней (пусто — постоянно)")}><input type="number" min={1} value={f.days} onChange={set("days")} /></Field></div>
    <div className="grid2"><Field label={t("Указания")}><input value={f.instructions} onChange={set("instructions")} placeholder={t("До еды, запивая водой")} /></Field>
      <Field label={t("Единиц за прием (списывается из аптечки)")}><input value={f.units} onChange={set("units")} /></Field></div>
    <p className="muted small">{t("Член семьи увидит препарат в плане на сегодня и будет получать напоминания. Каждый отмеченный прием уменьшает остаток в аптечке; при снижении запаса он будет отмечен в остатках.")}
      {role === "ADMIN" && t(" Добавляйте препараты по назначению врача.")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}
