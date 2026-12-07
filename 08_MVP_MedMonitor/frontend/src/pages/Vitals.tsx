// Расширенные показатели здоровья: давление, глюкоза, температура, вес,
// показатели часов (вариабельность пульса, температура кожи, активность).
// Источники: смарт-часы, медицинские приборы через Health Connect, дневник пациента.
import React, { useEffect, useState } from "react";
import { api, clinicNow, clinicToday, fmtDate, Role } from "../api";
import { Card, DataTable, Field, Modal, useToast } from "../ui";
import { LineChart } from "../charts";
import { ago } from "./Care";
import { t, locale, tInstr, tName, tServer } from "../i18n";

export const SOURCE_RU: Record<string, string> = { WATCH: "часы", DEVICE: "прибор", MANUAL: "дневник" };
export const SrcTag = ({ s }: { s: string }) => <span className={"src v-" + s.toLowerCase()} title={
  s === "DEVICE" ? t("Медицинский прибор (тонометр, глюкометр), данные через Health Connect") :
  s === "MANUAL" ? t("Внесено вручную в дневник") : t("Датчики смарт-часов")}>{t(SOURCE_RU[s] || s)}</span>;

const fmtV = (v: number, dec: number) => v.toLocaleString(locale(), { minimumFractionDigits: dec, maximumFractionDigits: dec });
const norm = (x: any, dec: number) => x.NormMin == null ? t("общая норма не задана") : t("норма {0}–{1}", fmtV(x.NormMin, dec), fmtV(x.NormMax, dec));
// пары показателей, которые удобнее смотреть на одном графике
const PAIR: Record<string, string> = { BP_SYS: "BP_DIA", BP_DIA: "BP_SYS" };
const COLOR: Record<string, string> = { BP_SYS: "#dc2626", BP_DIA: "#f97316", GLUCOSE: "#7c3aed", TEMP: "#ea580c", WEIGHT: "#0f766e",
  PULSE: "#dc2626", SPO2: "#2563eb", HRV: "#0891b2", SKIN_TEMP: "#d97706", RESP_RATE: "#4f46e5", CALORIES: "#16a34a", DISTANCE: "#0d9488", FLOORS: "#64748b" };

/** Плитки последних значений и график выбранного показателя. */
export function VitalsOverview({ patientId, role, refresh = 0, onAdded }: { patientId: number; role: Role; refresh?: number; onAdded?: () => void }) {
  const [latest, setLatest] = useState<any[]>([]);
  const [sel, setSel] = useState("");
  const [days, setDays] = useState(14);
  const [series, setSeries] = useState<any[][]>([]);
  const [add, setAdd] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    api(`/patients/${patientId}/vitals/latest`).then((l: any[]) => {
      setLatest(l);
      if (!sel || !l.some(x => x.Code === sel)) setSel((l.find(x => x.Code === "BP_SYS") || l.find(x => !["PULSE", "SPO2"].includes(x.Code)) || l[0])?.Code || "");
    }).catch(() => {});
  }, [patientId, refresh, tick]);
  const codes = sel ? (PAIR[sel] ? ["BP_SYS", "BP_DIA"] : [sel]) : [];
  useEffect(() => {
    if (!sel) return;
    Promise.all(codes.map(c => api(`/patients/${patientId}/vitals/series?type=${c}&days=${days}`))).then(setSeries).catch(() => {});
  }, [sel, days, patientId, refresh, tick]);
  const meta = (c: string) => latest.find(x => x.Code === c);
  // общая шкала времени для пары показателей
  const times = Array.from(new Set(series.flat().map((p: any) => p.t))).sort();
  const labels = times.map(it => { const d = new Date(it); return `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}`; });
  const lines = codes.map((c, i) => {
    const m = meta(c); const map = new Map((series[i] || []).map((p: any) => [p.t, p.V]));
    return { name: t(m?.Name || c), color: COLOR[c] || "#334155", values: times.map(it => (map.get(it) as number) ?? null),
      band: m?.NormMin != null ? [m.NormMin, m.NormMax] as [number, number] : undefined };
  });
  const canAdd = true;
  return (
    <Card title={t("Показатели здоровья")} actions={<>
      {[7, 14, 30].map(d => <button key={d} className={"btn small " + (days === d ? "primary" : "")} onClick={() => setDays(d)}>{d} {t("сут")}</button>)}
      {canAdd && <button className="btn small primary" onClick={() => setAdd(true)}>{t("+ Измерение")}</button>}</>}>
      {latest.length === 0 ? <div className="muted">{t("Измерений пока нет.")} {canAdd && t("Внесите давление, сахар, температуру или вес кнопкой «+ Измерение».")}</div> : <>
        <div className="vtiles">{latest.map(x => (
          <button key={x.Code} className={"vtile" + (x.InNorm === false ? " bad" : "") + (codes.includes(x.Code) ? " on" : "")} onClick={() => setSel(x.Code)}>
            <span className="vname">{t(x.Name)}</span>
            <b>{fmtV(x.Value, x.Decimals)} <small>{t(x.Unit)}</small></b>
            <span className="vmeta">{x.InNorm === false ? t("вне нормы · ") : ""}{ago(x.At)} <SrcTag s={x.Source} /></span>
          </button>))}</div>
        {sel && <>
          <LineChart labels={labels} height={200} series={lines} />
          <div className="legend-inline">{codes.map(c => { const m = meta(c); return m && <span key={c}><i style={{ background: COLOR[c] }} />{t(m.Name)}, {t(m.Unit)} ({norm(m, m.Decimals)})</span>; })}</div>
        </>}
      </>}
      {add && <AddVitalsModal patientId={patientId} onClose={() => setAdd(false)} onSaved={() => { setTick(it => it + 1); onAdded?.(); }} />}
    </Card>
  );
}

// Наборы полей формы: что измеряется вместе
const PRESETS: { id: string; title: string; fields: { code: string; label: string; step: number; ph: string }[]; notes?: string[] }[] = [
  { id: "bp", title: "Давление", fields: [{ code: "BP_SYS", label: "Верхнее (систолическое)", step: 1, ph: "120" },
    { code: "BP_DIA", label: "Нижнее (диастолическое)", step: 1, ph: "80" }, { code: "PULSE", label: "Пульс (необязательно)", step: 1, ph: "70" }] },
  { id: "gl", title: "Сахар крови", fields: [{ code: "GLUCOSE", label: "Глюкоза, ммоль/л", step: 0.1, ph: "5.6" }], notes: ["натощак", "после еды", "перед сном"] },
  { id: "t", title: "Температура", fields: [{ code: "TEMP", label: "Температура тела, °C", step: 0.1, ph: "36.6" }] },
  { id: "w", title: "Вес", fields: [{ code: "WEIGHT", label: "Масса тела, кг", step: 0.1, ph: "75.0" }] },
  { id: "o", title: "Пульсоксиметр", fields: [{ code: "SPO2", label: "SpO2, %", step: 1, ph: "97" }, { code: "PULSE", label: "Пульс", step: 1, ph: "70" },
    { code: "RESP_RATE", label: "Частота дыхания (необязательно)", step: 1, ph: "16" }] },
];

export function AddVitalsModal({ patientId, onClose, onSaved }: { patientId: number; onClose: () => void; onSaved: () => void }) {
  const [pId, setPId] = useState(PRESETS[0].id);
  const p = PRESETS.find(x => x.id === pId) || PRESETS[0];
  const [vals, setVals] = useState<Record<string, string>>({});
  const [at, setAt] = useState(new Date(clinicNow()).toISOString().slice(0, 16));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const save = async () => {
    const values: Record<string, number> = {};
    for (const f of p.fields) { const v = (vals[f.code] || "").replace(",", "."); if (v.trim()) values[f.code] = +v; }
    if (!Object.keys(values).length) { toast(t("Введите значение"), true); return; }
    setBusy(true);
    try {
      const r = await api(`/patients/${patientId}/vitals`, { body: { recordedAt: at, note, values } });
      if (r.alerts.length) toast(t("Сохранено. Значение вне нормы — создано оповещение: ") + tServer(r.alerts[0]), true);
      else toast(t("Измерение сохранено"));
      onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); } finally { setBusy(false); }
  };
  return <Modal title={t("Новое измерение")} onClose={onClose}>
    <div className="tabs">{PRESETS.map(x => <button key={x.id} type="button" className={x.id === p.id ? "active" : ""} onClick={() => { setPId(x.id); setVals({}); setNote(""); }}>{t(x.title)}</button>)}</div>
    <div className="vgrid">{p.fields.map(f => <Field key={f.code} label={t(f.label)}>
      <input type="number" step={f.step} placeholder={f.ph} value={vals[f.code] || ""} onChange={e => setVals({ ...vals, [f.code]: e.target.value })} /></Field>)}</div>
    <div className="grid2">
      <Field label={t("Время измерения")}><input type="datetime-local" value={at} onChange={e => setAt(e.target.value)} /></Field>
      <Field label={t("Комментарий")}>{p.notes
        ? <select value={note} onChange={e => setNote(e.target.value)}><option value="">—</option>{p.notes.map(n => <option key={n} value={n}>{t(n)}</option>)}</select>
        : <input value={note} maxLength={255} onChange={e => setNote(e.target.value)} placeholder={t("самочувствие, обстоятельства")} />}</Field>
    </div>
    <p className="muted small">{t("Значение проверяется по индивидуальной норме; при выходе за нее сразу создается оповещение. Тонометр или глюкометр с Bluetooth можно подключить через Health Connect — тогда измерения поступают автоматически.")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" disabled={busy} onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

/** Раздел пациента «Дневник здоровья»: показатели и журнал измерений. */
export function VitalsDiary({ patientId, role, refresh }: { patientId: number; role: Role; refresh: number }) {
  const [rows, setRows] = useState<any[]>([]);
  const [norms, setNorms] = useState<any[]>([]);
  const [tick, setTick] = useState(0);
  const toast = useToast();
  useEffect(() => {
    api(`/patients/${patientId}/vitals?limit=80`).then(setRows).catch(() => {});
    api(`/thresholds?patientId=${patientId}`).then(setNorms).catch(() => {});
  }, [patientId, refresh, tick]);
  const del = async (r: any) => {
    if (!window.confirm(t("Удалить запись «{0}»?", t(r.Name)))) return;
    try { await api(`/vitals/${r.ID}`, { method: "DELETE" }); toast(t("Запись удалена")); setTick(it => it + 1); }
    catch (e: any) { toast(e.message, true); }
  };
  const custom = norms.filter(n => n.PatientID === patientId);
  return <div className="stack">
    <VitalsOverview patientId={patientId} role={role} refresh={refresh + tick} onAdded={() => setTick(it => it + 1)} />
    {custom.length > 0 && <Card title={t("Ваши индивидуальные нормы (назначены врачом)")}>
      <DataTable rows={custom} cols={[
        { key: "m", title: t("Показатель"), render: n => t(n.MetricName || n.Metric) },
        { key: "r", title: t("Границы"), render: n => <b>{n.Min}–{n.Max} {t(n.Unit || "")}</b> },
        { key: "d", title: t("Врач"), render: n => tName(n.Doctor) },
        { key: "f", title: t("Действует с"), render: n => fmtDate(n.From) }]} />
    </Card>}
    <Card title={t("Журнал измерений (дневник и медицинские приборы)")}>
      <DataTable rows={rows} empty={t("Записей пока нет")} cols={[
        { key: "d", title: t("Время"), render: r => fmtDate(r.At, true) },
        { key: "n", title: t("Показатель"), render: r => t(r.Name) },
        { key: "v", title: t("Значение"), render: r => <span className={r.InNorm === false ? "abn" : ""}>{fmtV(r.Value, r.Decimals)} {t(r.Unit)}</span> },
        { key: "s", title: t("Источник"), render: r => <><SrcTag s={r.Source} />{r.Device && <span className="muted small"> {tInstr(r.Device)}</span>}</> },
        { key: "c", title: t("Комментарий"), render: r => r.Note ? tInstr(r.Note) : <span className="muted">—</span> },
        { key: "a", title: "", render: r => r.Mine && r.Source === "MANUAL" ? <button className="btn small" onClick={() => del(r)}>{t("Удалить")}</button> : null }]} />
    </Card>
  </div>;
}

/** Компактная сводка для главной страницы пациента. */
export function VitalsMini({ patientId, go, refresh }: { patientId: number; go: (p: string) => void; refresh: number }) {
  const [l, setL] = useState<any[]>([]);
  useEffect(() => { api(`/patients/${patientId}/vitals/latest`).then(setL).catch(() => {}); }, [patientId, refresh]);
  const show = l.filter(x => ["BP_SYS", "BP_DIA", "GLUCOSE", "TEMP", "WEIGHT", "HRV"].includes(x.Code));
  const bp = (c: string) => l.find(x => x.Code === c);
  const items: { name: string; value: string; bad: boolean; at: string }[] = [];
  if (bp("BP_SYS") && bp("BP_DIA")) items.push({ name: t("Давление"), value: t("{0}/{1} мм рт. ст.", bp("BP_SYS").Value, bp("BP_DIA").Value), bad: bp("BP_SYS").InNorm === false || bp("BP_DIA").InNorm === false, at: bp("BP_SYS").At });
  show.filter(x => !x.Code.startsWith("BP_")).forEach(x => items.push({ name: t(x.Name), value: `${fmtV(x.Value, x.Decimals)} ${t(x.Unit)}`, bad: x.InNorm === false, at: x.At }));
  return <Card title={t("Мои показатели")} actions={<button className="btn small" onClick={() => go("diary")}>{t("Дневник здоровья")}</button>}>
    {items.length === 0 ? <div className="muted">{t("Внесите давление, сахар или вес в «Дневник здоровья» для совместного контроля с данными часов.")}</div> :
      <ul className="vmini">{items.map(i => <li key={i.name} className={i.bad ? "bad" : ""}><span>{i.name}</span><b>{i.value}</b><small>{ago(i.at)}</small></li>)}</ul>}
  </Card>;
}

/** Раздел «Анализы»: лабораторные показатели (HbA1c, холестерин, МНО и др.), вносятся по бланку лаборатории. */
export function Labs({ patientId, role, refresh }: { patientId: number; role: Role; refresh: number }) {
  const [rows, setRows] = useState<any[]>([]);
  const [types, setTypes] = useState<any[]>([]);
  const [add, setAdd] = useState(false);
  const [sel, setSel] = useState("");
  const [series, setSeries] = useState<any[]>([]);
  const [tick, setTick] = useState(0);
  const toast = useToast();
  useEffect(() => { api(`/patients/${patientId}/vitals?category=LAB&limit=200`).then(setRows).catch(() => {}); }, [patientId, refresh, tick]);
  useEffect(() => { api(`/vital-types?patientId=${patientId}`).then((it: any[]) => setTypes(it.filter(x => x.Category === "LAB"))).catch(() => {}); }, [patientId]);
  const codes = Array.from(new Set(rows.map(r => r.Code)));
  useEffect(() => { if (!sel && codes.length) setSel(codes[0]); }, [rows]);
  useEffect(() => { if (sel) api(`/patients/${patientId}/vitals/series?type=${sel}&days=365`).then(setSeries).catch(() => {}); }, [sel, patientId, tick]);
  const it = types.find(x => x.Code === sel);
  const del = async (r: any) => {
    if (!window.confirm(t("Удалить запись «{0}»?", t(r.Name)))) return;
    try { await api(`/vitals/${r.ID}`, { method: "DELETE" }); toast(t("Запись удалена")); setTick(x => x + 1); } catch (e: any) { toast(e.message, true); }
  };
  return <div className="stack">
    <Card title={t("Динамика анализа")} actions={<>
      <select value={sel} onChange={e => setSel(e.target.value)}>{codes.map(c => <option key={c} value={c}>{rows.find(r => r.Code === c)?.Name ? t(rows.find(r => r.Code === c)?.Name) : c}</option>)}</select>
      <button className="btn small primary" onClick={() => setAdd(true)}>{t("+ Результат анализа")}</button></>}>
      {series.length ? <><LineChart labels={series.map((p: any) => fmtDate(p.t))} height={200}
        series={[{ name: t(it?.Name || sel), color: "#7c3aed", values: series.map((p: any) => p.V), band: it?.NormMin != null ? [it.NormMin, it.NormMax] : undefined }]} />
        {it && <p className="muted small">{t(it.Name)}, {t(it.Unit)}; {it.NormMin != null ? t("норма {0}–{1}", it.NormMin, it.NormMax) : t("норма не задана")}. LOINC {it.Loinc}.</p>}</>
        : <div className="muted">{t("Результатов пока нет. Внесите значения из бланка лаборатории для сравнения с нормой.")}</div>}
    </Card>
    <Card title={t("Результаты анализов")}>
      <DataTable rows={rows} empty={t("Записей нет")} cols={[
        { key: "d", title: t("Дата"), render: r => fmtDate(r.At) },
        { key: "n", title: t("Анализ"), render: r => t(r.Name) },
        { key: "v", title: t("Результат"), render: r => <span className={r.InNorm === false ? "abn" : ""}>{fmtV(r.Value, r.Decimals)} {t(r.Unit)}</span> },
        { key: "s", title: t("Оценка"), render: r => r.InNorm === false ? <span className="abn">{t("вне нормы")}</span> : <span className="muted small">{t("в норме")}</span> },
        { key: "c", title: t("Лаборатория / комментарий"), render: r => r.Note ? tInstr(r.Note) : <span className="muted">—</span> },
        { key: "a", title: "", render: r => (r.Mine || role === "ADMIN") ? <button className="btn small ghost" onClick={() => del(r)}>{t("Удалить")}</button> : null }]} />
    </Card>
    {add && <LabModal patientId={patientId} types={types} onClose={() => setAdd(false)} onSaved={() => setTick(x => x + 1)} />}
  </div>;
}

function LabModal({ patientId, types, onClose, onSaved }: { patientId: number; types: any[]; onClose: () => void; onSaved: () => void }) {
  const [vals, setVals] = useState<Record<string, string>>({});
  const [date, setDate] = useState(new Date(clinicNow()).toISOString().slice(0, 10));
  const [note, setNote] = useState("");
  const toast = useToast();
  const save = async () => {
    const values: Record<string, number> = {};
    Object.entries(vals).forEach(([k, v]) => { if (v.trim()) values[k] = +v.replace(",", "."); });
    if (!Object.keys(values).length) { toast(t("Введите хотя бы один результат"), true); return; }
    try {
      const r = await api(`/patients/${patientId}/vitals`, { body: { recordedAt: date + "T09:00", note, values } });
      toast(r.alerts.length ? t("Сохранено. Есть отклонение от нормы: ") + tServer(r.alerts[0]) : t("Результаты сохранены"), r.alerts.length > 0); onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={t("Результаты анализов")} onClose={onClose}>
    <div className="grid2"><Field label={t("Дата сдачи")}><input type="date" min={clinicToday(-30)} max={clinicToday()} value={date} onChange={e => setDate(e.target.value)} /></Field>
      <Field label={t("Лаборатория")}><input value={note} onChange={e => setNote(e.target.value)} placeholder={t("Например, «Синэво»")} /></Field></div>
    <div className="vgrid">{types.map(it => <Field key={it.Code} label={`${t(it.Name)}, ${t(it.Unit)}`}>
      <input type="number" step="any" value={vals[it.Code] || ""} placeholder={it.NormMin != null ? `${it.NormMin}–${it.NormMax}` : ""} onChange={e => setVals({ ...vals, [it.Code]: e.target.value })} /></Field>)}</div>
    <p className="muted small">{t("Заполните только сданные анализы. Значение вне нормы создает оповещение низкого уровня.")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}
