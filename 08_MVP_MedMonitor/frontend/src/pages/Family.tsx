// Семья: панель «Семья» (карточки членов семьи по степени внимания),
// карточка члена семьи, управление составом семьи, оповещения с эскалацией.
import React, { useEffect, useState } from "react";
import { api, download, fmtDate, Role } from "../api";
import { Badge, Card, DataTable, Field, Modal, Stat, useToast } from "../ui";
import { LineChart, Sparkline } from "../charts";
import { ago, Medications } from "./Care";
import { VitalsOverview } from "./Vitals";
import { InsightList } from "./Assistant";
import { t, locale, tServer, tLabel } from "../i18n";

const ESC_RU = [t("член семьи"), t("глава семьи"), t("семейный врач")];

// ---------------------------------------------------------------- панель «Семья»
export function FamilyBoard({ role, open, refresh }: { role: Role; open: (id: number) => void; refresh: number }) {
  const [d, setD] = useState<any>(null);
  const toast = useToast();
  const load = () => api("/family").then(setD).catch(e => toast(e.message, true));
  useEffect(() => { load(); const it = setInterval(load, 60000); return () => clearInterval(it); }, [refresh]);
  if (!d) return <div className="muted pad">{t("Загрузка…")}</div>;
  const s = d.summary;
  return (
    <div className="stack">
      <div className="stats">
        <Stat label={t("Нужно внимание")} value={s.RED} tone={s.RED ? "danger" : ""} hint={t("есть критичное или эскалированное событие")} />
        <Stat label={t("Наблюдать")} value={s.YELLOW} tone={s.YELLOW ? "warn" : ""} hint={t("есть отклонения или советы помощника")} />
        <Stat label={t("Открытые оповещения")} value={s.alerts} hint={t("за 7 суток")} />
        <Stat label={t("Советы помощника")} value={s.insights} hint={t("лекарств заканчивается: {0}", s.lowStock)} />
      </div>
      {d.members.length === 0 && <Card><div className="muted">{role === "DOCTOR" ? t("Семья еще не открыла вам доступ к данным.") : t("Добавьте членов семьи в разделе «Члены семьи».")}</div></Card>}
      <div className="family">{d.members.map((m: any) => <FamilyCardView key={m.patientId} m={m} open={open} />)}</div>
      <p className="muted small">{t("Статус рассчитывается в СУБД (функция family_summary и представление v_member_status): критическое оповещение — 40 баллов, высокое — 15, прочие — 4, важный совет помощника — 8, пропуск лекарства — 4, часы молчат более 12 ч — 15, лекарство заканчивается — 3. От 40 баллов — «нужно внимание», от 10 — «наблюдать».")}</p>
    </div>
  );
}

function FamilyCardView({ m, open }: { m: any; open: (id: number) => void }) {
  return <div className={"fcard s-" + m.status.toLowerCase()} onClick={() => open(m.patientId)}>
    <header>
      <div className="favatar">{m.fullName.split(" ")[1]?.[0] || m.fullName[0]}</div>
      <div><b>{m.fullName.split(" ").slice(0, 2).reverse().join(" ")}</b><small>{t(m.relation)}, {m.age} {t("лет")}</small></div>
      <Badge value={m.status} />
    </header>
    {m.reasons.length > 0 ? <div className="chips">{m.reasons.map((x: string) => <span key={x} className="chip">{tServer(x)}</span>)}</div>
      : <div className="muted small">{t("Отклонений нет")}</div>}
    <div className="fvitals">
      <div><span>{t("Давление")}</span><b>{m.bp || "—"}</b>{m.bpAt && <small>{ago(m.bpAt)}</small>}</div>
      <div><span>{t("Пульс")}</span><b>{m.pulse ?? "—"}</b><small>{m.spo2 != null ? `SpO2 ${m.spo2}%` : m.hasDevice ? t("смарт-часы") : t("без часов")}</small></div>
      <div><span>{m.glucose != null ? t("Глюкоза") : t("Шаги")}</span><b>{m.glucose != null ? m.glucose.toFixed(1) : m.steps != null ? m.steps.toLocaleString(locale()) : "—"}</b>
        <small>{m.glucose != null ? t("ммоль/л") : t("за сегодня")}</small></div>
      <div><span>{t("Лекарства")}</span><b>{m.dosesToday ? tServer(m.dosesToday) : "—"}</b><small>{m.adherence != null ? t("приверженность {0}%", m.adherence) : t("не назначены")}</small></div>
    </div>
    <footer>
      {m.hasDevice ? <span className={m.deviceSilent ? "abn small" : "muted small"}>⌚ {ago(m.lastSeen)}</span> : <span className="muted small">{t("часов нет")}</span>}
      {m.pulse24h && <Sparkline values={m.pulse24h} width={110} height={26} />}
      {m.conditions && <span className="muted small" title={t("Хронические заболевания (МКБ-10)")}>{m.conditions}</span>}
    </footer>
  </div>;
}

// ---------------------------------------------------------------- карточка члена семьи
export function MemberCard({ id, role, refresh, onCart }: { id: number; role: Role; refresh: number; onCart?: () => void }) {
  const [p, setP] = useState<any>(null);
  const [hours, setHours] = useState(24);
  const [tele, setTele] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [tab, setTab] = useState<"health" | "meds" | "tips">("health");
  const [norm, setNorm] = useState(false);
  const [rec, setRec] = useState(false);
  const [tick, setTick] = useState(0);
  const toast = useToast();
  const load = () => {
    api(`/members/${id}`).then(setP).catch(e => toast(e.message, true));
    api(`/alerts?patientId=${id}`).then(setAlerts).catch(() => {});
  };
  useEffect(load, [id, refresh, tick]);
  useEffect(() => { api(`/patients/${id}/telemetry?hours=${hours}`).then(setTele).catch(() => {}); }, [id, hours, refresh]);
  if (!p) return <div className="muted pad">{t("Загрузка…")}</div>;
  const labels = tele.map(it => { const d = new Date(it.t); return hours > 24 ? `${d.getUTCDate()}.${d.getUTCMonth() + 1}` : `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}`; });
  const report = (f: string) => download(`/reports/member/${id}?format=${f}`, `member_${id}.${f}`).catch(e => toast(e.message, true));
  const ack = async (a: any) => { try { await api(`/alerts/${a.id}/ack`, { method: "POST" }); toast(t("Оповещение обработано")); load(); } catch (e: any) { toast(e.message, true); } };
  const open = alerts.filter(a => !a.acknowledgedAt);
  return (
    <div className="stack">
      <Card title={p.fullName} actions={<>
        <button className="btn small" onClick={() => report("pdf")}>{t("Сводка PDF")}</button>
        <button className="btn small" onClick={() => report("docx")}>Word</button>
        <button className="btn small" onClick={() => report("xlsx")}>Excel</button>
        {role === "DOCTOR" && <button className="btn small" onClick={() => setNorm(true)}>{t("Индивидуальная норма")}</button>}
        {role === "DOCTOR" && <button className="btn small primary" onClick={() => setRec(true)}>{t("Рекомендация")}</button>}</>}>
        <div className="info-grid">
          <div><span>{t("Кем приходится")}</span>{t(p.relation)}</div>
          <div><span>{t("Дата рождения")}</span>{fmtDate(p.birthDate)} ({p.age} {t("лет)")}</div>
          <div><span>{t("Пол")}</span>{p.gender === "M" ? t("Мужской") : t("Женский")}</div>
          <div><span>{t("Телефон")}</span>{p.phone || "—"}</div>
          <div><span>{t("Семейный врач")}</span>{p.doctors || t("доступ не открыт")}</div>
          <div><span>{t("Заболевания")}</span>{p.conditions || "—"}</div>
          {p.notes && <div><span>{t("Заметки")}</span>{p.notes}</div>}
        </div>
      </Card>
      <div className="tabs">
        <button className={tab === "health" ? "active" : ""} onClick={() => setTab("health")}>{t("Здоровье")}</button>
        <button className={tab === "meds" ? "active" : ""} onClick={() => setTab("meds")}>{t("Лекарства")}</button>
        <button className={tab === "tips" ? "active" : ""} onClick={() => setTab("tips")}>{t("Советы помощника")}</button>
      </div>
      {tab === "health" && <>
        {open.length > 0 && <Card title={t("Открытые оповещения ({0})", open.length)}>
          <AlertTable rows={open} role={role} onAck={ack} />
        </Card>}
        {(() => {
          const hasSpo2 = tele.some(it => it.SpO2 != null);
          return <Card title={hasSpo2 ? t("Пульс и сатурация со смарт-часов") : t("Пульс со смарт-часов")} actions={[6, 24, 72, 168].map(h =>
            <button key={h} className={"btn small " + (hours === h ? "primary" : "")} onClick={() => setHours(h)}>{h < 48 ? h + t(" ч") : h / 24 + t(" сут")}</button>)}>
            {tele.length === 0 ? <div className="muted">{t("Данных с часов за период нет")}</div> : <>
              <LineChart labels={labels} series={[
                { name: t("Пульс"), color: "#dc2626", values: tele.map(it => it.Pulse), band: [50, 100] },
                ...(hasSpo2 ? [{ name: "SpO2", color: "#2563eb", values: tele.map(it => it.SpO2) }] : [])]} yMin={30} yMax={150} />
              <div className="legend-inline"><span><i style={{ background: "#dc2626" }} />{t("Пульс, уд/мин")}</span>{hasSpo2 && <span><i style={{ background: "#2563eb" }} />SpO2, %</span>}</div></>}
          </Card>;
        })()}
        <VitalsOverview patientId={id} role={role} refresh={refresh + tick} />
        <ConditionsCard patientId={id} role={role} onChange={() => setTick(it => it + 1)} />
      </>}
      {tab === "meds" && <Medications patientId={id} role={role} refresh={refresh} />}
      {tab === "tips" && <Card title={t("Советы помощника и рекомендации врача")}><InsightList patientId={id} role={role} all refresh={refresh + tick} onCart={onCart} /></Card>}
      {norm && <ThresholdModal patientId={id} onClose={() => { setNorm(false); setTick(it => it + 1); }} />}
      {rec && <RecommendationModal patientId={id} onClose={() => setRec(false)} onSaved={() => { setTick(it => it + 1); setTab("tips"); }} />}
    </div>
  );
}

function AlertTable({ rows, role, onAck, open }: { rows: any[]; role: Role; onAck: (a: any) => void; open?: (id: number) => void }) {
  return <DataTable rows={rows} empty={t("Оповещений нет")} cols={[
    { key: "t", title: t("Время"), render: a => fmtDate(a.createdAt, true) },
    ...(open ? [{ key: "p", title: t("Кто"), render: (a: any) => <a onClick={() => open(a.patientId)}>{tLabel(a.patientName)}</a> }] : []),
    { key: "l", title: t("Уровень"), render: a => <Badge value={a.level} /> },
    { key: "m", title: t("Описание"), render: a => a.message },
    { key: "e", title: t("Кому передано"), render: a => <span className={"esc e" + a.escalation}>{ESC_RU[a.escalation]}</span> },
    { key: "s", title: t("Статус"), render: a => a.acknowledgedAt ? <span className="muted small">{t("обработано")} {fmtDate(a.acknowledgedAt, true)} ({a.acknowledgedBy})</span>
      : a.patientSeenAt ? <span className="small">{t("прочитано членом семьи")}</span> : <span className="abn small">{t("ожидает реакции")}</span> },
    { key: "a", title: "", render: a => !a.acknowledgedAt && role !== "PATIENT" && <button className="btn small primary" onClick={() => onAck(a)}>{t("Обработано")}</button> }]} />;
}

export function ThresholdModal({ patientId, onClose }: { patientId: number; onClose: () => void }) {
  const [f, setF] = useState({ metric: "BP_SYS", min: 100, max: 140 });
  const [types, setTypes] = useState<any[]>([]);
  const [activeNorms, setActiveNorms] = useState<any[]>([]);
  const toast = useToast();
  const load = () => {
    api(`/vital-types?patientId=${patientId}`).then((it: any[]) => {
      setTypes(it);
      const x = it.find(v => v.Code === f.metric) || it.find(v => v.Code === "BP_SYS");
      if (x) setF(prev => ({ ...prev, metric: x.Code, min: x.NormMin ?? x.ValidMin ?? 0, max: x.NormMax ?? x.ValidMax ?? 100 }));
    }).catch(() => {});
    api(`/thresholds?patientId=${patientId}`).then(setActiveNorms).catch(() => {});
  };
  useEffect(load, [patientId]);
  const pick = (code: string) => {
    const it = types.find(x => x.Code === code);
    setF({ metric: code, min: it?.NormMin ?? it?.ValidMin ?? 0, max: it?.NormMax ?? it?.ValidMax ?? 0 });
  };
  const cur = types.find(x => x.Code === f.metric);
  const custom = activeNorms.filter(n => patientId > 0 ? n.PatientID === patientId : n.PatientID === 0);
  const save = async () => {
    if (cur && (+f.min < cur.ValidMin || +f.max > cur.ValidMax)) {
      toast(t("Допустимый диапазон показателя: {0}–{1}", cur.ValidMin, cur.ValidMax), true); return;
    }
    try { await api("/thresholds", { body: { patientId, metric: f.metric, min: +f.min, max: +f.max } }); toast(t("Норма сохранена")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  const reset = async (metric: string) => {
    try { await api(`/thresholds?patientId=${patientId}&metric=${metric}`, { method: "DELETE" }); toast(t("Возвращена общая норма")); load(); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={patientId > 0 ? t("Индивидуальная норма показателя") : t("Общие базовые нормы семьи")} onClose={onClose}>
    <div className="vgrid">
      <Field label={t("Показатель")}><select value={f.metric} onChange={e => pick(e.target.value)}>
        {types.filter(it => it.Category !== "ACTIVITY").map((it: any) => <option key={it.Code} value={it.Code}>{t(it.Name)}</option>)}</select></Field>
      <Field label={t("Минимум")}><input type="number" step="any" value={f.min} onChange={e => setF({ ...f, min: +e.target.value })} /></Field>
      <Field label={t("Максимум")}><input type="number" step="any" value={f.max} onChange={e => setF({ ...f, max: +e.target.value })} /></Field>
    </div>
    {cur && <p className="muted small">{t("Единица:")} {t(cur.Unit)}{t("; код LOINC")} {cur.Loinc}. {t("Допустимые пределы:")} {cur.ValidMin}–{cur.ValidMax}. {t("Действующая норма:")} {cur.NormMin != null ? `${cur.NormMin}–${cur.NormMax}` : t("не задана")}.</p>}
    {custom.length > 0 && <div style={{ margin: "10px 0" }}>
      <h4 className="sub" style={{ marginTop: 4 }}>{patientId > 0 ? t("Назначенные индивидуальные нормы") : t("Действующие общие нормы")}</h4>
      <DataTable rows={custom} cols={[
        { key: "m", title: t("Показатель"), render: n => t(n.MetricName || n.Metric) },
        { key: "r", title: t("Норма"), render: n => `${n.Min}–${n.Max} ${t(n.Unit || "")}` },
        { key: "d", title: t("Задал"), render: n => n.Doctor },
        ...(patientId > 0 ? [{ key: "x", title: "", render: (n: any) => <button className="btn small ghost" onClick={() => reset(n.Metric)}>{t("Сбросить к общей")}</button> }] : [])]} />
    </div>}
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Закрыть")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

function RecommendationModal({ patientId, onClose, onSaved }: { patientId: number; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ title: "", message: "", advice: "" });
  const toast = useToast();
  const save = async () => {
    try { await api("/recommendations", { body: { patientId, ...f } }); toast(t("Рекомендация отправлена семье")); onSaved(); onClose(); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={t("Рекомендация семейного врача")} onClose={onClose}>
    <Field label={t("Заголовок")}><input value={f.title} onChange={e => setF({ ...f, title: e.target.value })} placeholder={t("Контроль давления")} /></Field>
    <Field label={t("Текст")}><textarea rows={3} value={f.message} onChange={e => setF({ ...f, message: e.target.value })} placeholder={t("Измеряйте давление утром и вечером в течение недели")} /></Field>
    <Field label={t("Что сделать")}><input value={f.advice} onChange={e => setF({ ...f, advice: e.target.value })} placeholder={t("Записывать в дневник")} /></Field>
    <p className="muted small">{t("Рекомендация появится у члена семьи в разделе «Советы» и в карточке у главы семьи.")}</p>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Отправить")}</button></div>
  </Modal>;
}

// ---------------------------------------------------------------- заболевания (МКБ-10)
export function ConditionsCard({ patientId, role, onChange }: { patientId: number; role: Role; onChange?: () => void }) {
  const [list, setList] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [found, setFound] = useState<any[]>([]);
  const [note, setNote] = useState("");
  const toast = useToast();
  const load = () => api(`/members/${patientId}/conditions`).then(setList).catch(() => {});
  useEffect(() => { load(); }, [patientId]);
  useEffect(() => { if (q.length < 2) { setFound([]); return; } api(`/icd10?q=${encodeURIComponent(q)}`).then(setFound).catch(() => {}); }, [q]);
  const canEdit = role === "DOCTOR";
  const add = async (code: string) => {
    try { await api(`/members/${patientId}/conditions`, { body: { code, note } }); toast(t("Заболевание добавлено")); setQ(""); setNote(""); load(); onChange?.(); }
    catch (e: any) { toast(e.message, true); }
  };
  const del = async (c: any) => {
    if (!window.confirm(t("Удалить «{0} {1}»?", c.code, c.title))) return;
    try { await api(`/members/${patientId}/conditions/${c.id}`, { method: "DELETE" }); load(); onChange?.(); } catch (e: any) { toast(e.message, true); }
  };
  return <Card title={t("Хронические заболевания (МКБ-10)")}>
    <DataTable rows={list} empty={t("Заболевания не указаны")} cols={[
      { key: "c", title: t("Код"), render: c => <b>{c.code}</b> },
      { key: "t", title: t("Заболевание"), render: c => c.title },
      { key: "n", title: t("Примечание"), render: c => c.note || <span className="muted">—</span> },
      { key: "x", title: "", render: c => canEdit && <button className="btn small ghost" onClick={() => del(c)}>{t("Удалить")}</button> }]} />
    {canEdit && <div className="row gap" style={{ marginTop: 10, flexWrap: "wrap" }}>
      <input className="search" placeholder={t("Код или название по МКБ-10")} value={q} onChange={e => setQ(e.target.value)} />
      <input className="search" placeholder={t("Примечание")} value={note} onChange={e => setNote(e.target.value)} />
    </div>}
    {found.length > 0 && <ul className="pick">{found.slice(0, 8).map(f => <li key={f.Code}><b>{f.Code}</b> {f.Title}<button className="btn small" onClick={() => add(f.Code)}>{t("Добавить")}</button></li>)}</ul>}
  </Card>;
}

// ---------------------------------------------------------------- оповещения
export function Alerts({ role, open, refresh }: { role: Role; open: (id: number) => void; refresh: number }) {
  const [list, setList] = useState<any[]>([]);
  const [onlyOpen, setOnlyOpen] = useState(true);
  const [all, setAll] = useState(false);
  const toast = useToast();
  const load = () => api(`/alerts?${onlyOpen ? "open=1&" : ""}${all ? "all=1" : ""}`).then(setList).catch(e => toast(e.message, true));
  useEffect(() => { load(); }, [onlyOpen, all, refresh]);
  const ack = async (a: any) => { try { await api(`/alerts/${a.id}/ack`, { method: "POST" }); toast(t("Оповещение отмечено как обработанное")); load(); } catch (e: any) { toast(e.message, true); } };
  return (
    <div className="stack">
      <Card title={t("Оповещения о показателях и сигналы «Мне плохо»")} actions={<>
        <label className="check"><input type="checkbox" checked={onlyOpen} onChange={e => setOnlyOpen(e.target.checked)} /> {t("Только необработанные")}</label>
        {role === "DOCTOR" && <label className="check"><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} /> {t("Все, не только переданные врачу")}</label>}</>}>
        <AlertTable rows={list} role={role} onAck={ack} open={open} />
      </Card>
      <Card title={t("Как работает эскалация")}>
        <ol className="small esc-steps">
          <li><b>{t("Член семьи")}</b> {t("получает уведомление на часы и в приложение. Критическое событие и сигнал «Мне плохо» сразу передаются дальше.")}</li>
          <li><b>{t("Глава семьи")}</b> {t("получает оповещение, если член семьи не ознакомился с ним за 15 минут.")}</li>
          <li><b>{t("Семейный врач")}</b> {t("получает оповещение высокого уровня, если его не обработали за 60 минут, и критическое — сразу.")}</li>
        </ol>
        <p className="muted small">{t("Эскалацию выполняет функция СУБД escalate_alerts(), уведомления доставляются через LISTEN/NOTIFY и Server-Sent Events.")}</p>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- состав семьи
const RELATIONS = ["глава семьи", "супруг(а)", "отец", "мать", "сын", "дочь", "бабушка", "дедушка", "другое"];
export function Members({ open }: { open: (id: number) => void }) {
  const [list, setList] = useState<any[]>([]);
  const [doctors, setDoctors] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const [access, setAccess] = useState<any>(null);
  const toast = useToast();
  const load = () => { api("/members").then(setList).catch(e => toast(e.message, true)); api("/doctors").then(setDoctors).catch(() => {}); };
  useEffect(load, []);
  return <Card title={t("Члены семьи")} actions={<button className="btn small primary" onClick={() => setEdit({ gender: "F", relation: "мать" })}>{t("+ Добавить")}</button>}>
    <DataTable rows={list} cols={[
      { key: "n", title: t("ФИО"), render: m => <a onClick={() => open(m.id)}><b>{m.fullName}</b></a> },
      { key: "r", title: t("Кем приходится"), render: m => t(m.relation) },
      { key: "a", title: t("Возраст"), render: m => t("{0} лет", m.age) },
      { key: "u", title: t("Логин"), render: m => <>{m.username}{!m.isActive && <span className="muted small"> {t("(заблокирован)")}</span>}</> },
      { key: "c", title: t("Заболевания"), render: m => <span className="small">{m.conditions || "—"}</span> },
      { key: "d", title: t("Врач"), render: m => <span className="small">{m.doctors || t("нет доступа")}</span> },
      { key: "w", title: t("Устройства"), render: m => m.devices || "—" },
      { key: "x", title: "", render: m => <div className="row gap"><button className="btn small" onClick={() => setEdit(m)}>{t("Изменить")}</button>
        <button className="btn small" onClick={() => setAccess(m)}>{t("Доступ врача")}</button></div> }]} />
    <p className="muted small">{t("Каждый член семьи входит под своим логином и видит только свои данные. Глава семьи видит всех; врач — только тех, кому открыт доступ.")}</p>
    {edit && <MemberModal m={edit} onClose={() => setEdit(null)} onSaved={load} />}
    {access && <Modal title={t("Доступ врача: {0}", access.fullName)} onClose={() => setAccess(null)}>
      {doctors.map(d => { const on = (access.doctors || "").includes(d.Name); return <div key={d.ID} className="row between" style={{ padding: "6px 0" }}>
        <div><b>{d.Name}</b><div className="muted small">{d.Specialization}, {d.Workplace}</div></div>
        <button className={"btn small " + (on ? "danger" : "primary")} onClick={async () => {
          try { await api(`/members/${access.id}/doctor`, { body: { doctorId: d.ID, access: !on } }); toast(on ? t("Доступ закрыт") : t("Доступ открыт")); setAccess(null); load(); }
          catch (e: any) { toast(e.message, true); } }}>{on ? t("Закрыть доступ") : t("Открыть доступ")}</button></div>; })}
      {doctors.length === 0 && <div className="muted">{t("Врачи не зарегистрированы — добавьте врача в разделе «Пользователи».")}</div>}
    </Modal>}
  </Card>;
}

function MemberModal({ m, onClose, onSaved }: { m: any; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<any>({ ...m, birthDate: m.birthDate ? m.birthDate.slice(0, 10) : "" });
  const toast = useToast();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const save = async () => {
    if (!f.lastName?.trim() || !f.firstName?.trim() || !f.birthDate || !f.email?.trim() || (!m.id && !f.username?.trim())) {
      toast(t("Заполните фамилию, имя, дату рождения, e-mail и логин"), true); return;
    }
    try {
      if (m.id) await api(`/members/${m.id}`, { method: "PUT", body: f });
      else await api("/members", { body: f });
      toast(m.id ? t("Данные сохранены") : f.password ? t("Член семьи добавлен, учетная запись создана") : t("Член семьи добавлен, приглашение отправлено на {0}", f.email)); onSaved(); onClose();
    } catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={m.id ? t("Изменение данных") : t("Новый член семьи")} onClose={onClose}>
    <div className="vgrid"><Field label={t("Фамилия")}><input value={f.lastName || ""} onChange={set("lastName")} /></Field>
      <Field label={t("Имя")}><input value={f.firstName || ""} onChange={set("firstName")} /></Field>
      <Field label={t("Отчество")}><input value={f.middleName || ""} onChange={set("middleName")} /></Field></div>
    <div className="vgrid"><Field label={t("Кем приходится")}><select value={f.relation} onChange={set("relation")}>{RELATIONS.map(r => <option key={r} value={r}>{t(r)}</option>)}</select></Field>
      <Field label={t("Дата рождения")}><input type="date" value={f.birthDate} onChange={set("birthDate")} /></Field>
      <Field label={t("Пол")}><select value={f.gender} onChange={set("gender")}><option value="F">{t("Женский")}</option><option value="M">{t("Мужской")}</option></select></Field></div>
    <div className="vgrid"><Field label="Email"><input value={f.email || ""} onChange={set("email")} /></Field>
      <Field label={t("Телефон")}><input value={f.phone || ""} onChange={set("phone")} placeholder="+375291234567" /></Field>
      <Field label={t("Адрес")}><input value={f.address || ""} onChange={set("address")} /></Field></div>
    {!m.id && <div className="grid2"><Field label={t("Логин")}><input value={f.username || ""} onChange={set("username")} /></Field>
      <Field label={t("Пароль (пусто — приглашение на e-mail)")}><input type="password" value={f.password || ""} onChange={set("password")} placeholder={t("от 8 символов, буквы и цифры")} /></Field></div>}
    {!m.id && <p className="muted small">{t("Если оставить пароль пустым, на указанный e-mail придет письмо со ссылкой: человек сам задаст пароль (ссылка действует 72 часа).")}</p>}
    {!m.id && <label className="check" style={{ marginBottom: 8 }}><input type="checkbox" checked={!!f.grantDoctors} onChange={e => setF({ ...f, grantDoctors: e.target.checked })} /> {t("Сразу открыть доступ семейным врачам")}</label>}
    <Field label={t("Заметки (аллергии, особенности)")}><input value={f.notes || ""} onChange={set("notes")} /></Field>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}
