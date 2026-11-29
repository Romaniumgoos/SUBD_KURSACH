// Интеллектуальный помощник: выводы правил и трендов, рассчитанные в СУБД
// (assistant_tick), рекомендации врача и настройка правил главой семьи.
import React, { useEffect, useState } from "react";
import { api, fmtDate, Role } from "../api";
import { Badge, Card, DataTable, Field, Modal, Stat, useToast } from "../ui";
import { ThresholdModal } from "./Family";
import { t, tLabel } from "../i18n";

const LEVEL_RU: Record<string, string> = { LOW: t("Низкая"), MEDIUM: t("Средняя"), HIGH: t("Высокая"), CRITICAL: t("Критическая") };

/** Лента советов. Для члена семьи — свои, для главы семьи и врача — по выбранному члену семьи или всем. */
export function InsightList({ patientId, role, all = false, refresh = 0, compact = false, onCart }:
  { patientId?: number; role: Role; all?: boolean; refresh?: number; compact?: boolean; onCart?: () => void }) {
  const [list, setList] = useState<any[]>([]);
  const [tick, setTick] = useState(0);
  const toast = useToast();
  useEffect(() => {
    api(`/insights?${patientId ? "patientId=" + patientId + "&" : ""}${all ? "status=all" : ""}`).then(setList).catch(e => toast(e.message, true));
  }, [patientId, all, refresh, tick]);
  const set = async (i: any, status: string) => {
    try { await api(`/insights/${i.id}`, { method: "PATCH", body: { status } }); toast(status === "DONE" ? t("Отмечено как выполненное") : status === "DISMISSED" ? t("Совет отклонен") : t("Отмечено как прочитанное")); setTick(it => it + 1); }
    catch (e: any) { toast(e.message, true); }
  };
  const cart = async (i: any) => {
    try { await api(`/insights/${i.id}/cart`, { method: "POST" }); toast(t("Лекарство добавлено в корзину аптечки")); setTick(it => it + 1); onCart?.(); }
    catch (e: any) { toast(e.message, true); }
  };
  if (!list.length) return <div className="muted">{t("Советов нет — показатели в норме, помощник продолжает наблюдение.")}</div>;
  return <ul className="insights">{list.map(i => {
    const active = i.status === "NEW" || i.status === "SEEN";
    return <li key={i.id} className={"insight l-" + i.level.toLowerCase() + (active ? "" : " closed")}>
      <div className="ins-head">
        <span className={"ins-src " + (i.ruleCode ? "rule" : "doc")}>{i.ruleCode ? t("Помощник") : t("Врач ") + i.author}</span>
        {!patientId && <b className="small">{tLabel(i.patientName)}</b>}
        <span className="muted small">{fmtDate(i.createdAt, true)}{i.ruleCode && <> {t("· правило «")}{t(i.ruleTitle)}»</>}</span>
        <Badge value={i.status} />
      </div>
      <b>{i.title}</b>
      <p>{i.message}{i.forecast != null && i.ruleCode !== "STOCK_LOW" && <span className="forecast"> {t("Прогноз:")} {i.forecast}</span>}</p>
      {i.advice && <p className="advice">{i.advice}</p>}
      {!compact && active && <div className="row gap">
        {i.productId && role !== "DOCTOR" && <button className="btn small primary" onClick={() => cart(i)}>{t("В корзину аптечки")}</button>}
        {i.status === "NEW" && <button className="btn small" onClick={() => set(i, "SEEN")}>{t("Прочитано")}</button>}
        {role !== "DOCTOR" && <button className="btn small" onClick={() => set(i, "DONE")}>{t("Выполнено")}</button>}
        <button className="btn small ghost" onClick={() => set(i, "DISMISSED")}>{t("Отклонить")}</button>
      </div>}
      {!active && i.statusAt && <small className="muted">{i.status === "DONE" ? t("выполнено") : t("закрыто")} {fmtDate(i.statusAt, true)}{i.statusBy && ` (${i.statusBy})`}</small>}
    </li>;
  })}</ul>;
}

/** Раздел «Помощник» главы семьи и врача. */
export function Assistant({ role, refresh, onCart }: { role: Role; refresh: number; onCart?: () => void }) {
  const [members, setMembers] = useState<any[]>([]);
  const [pid, setPid] = useState(0);
  const [all, setAll] = useState(false);
  const [rules, setRules] = useState<any[]>([]);
  const [tick, setTick] = useState(0);
  const [edit, setEdit] = useState<any>(null);
  const [norms, setNorms] = useState(false);
  const toast = useToast();
  useEffect(() => { api("/members").then(setMembers).catch(() => {}); }, []);
  useEffect(() => { api("/assistant/rules").then(setRules).catch(() => {}); }, [tick]);
  const run = async () => {
    try { const r = await api("/assistant/run", { method: "POST" }); toast(t("Анализ выполнен: новых выводов — {0}", r.created ?? r.new ?? 0)); setTick(it => it + 1); }
    catch (e: any) { toast(e.message, true); }
  };
  const enabled = rules.filter(r => r.isEnabled).length, fired = rules.reduce((a, r) => a + r.fired30, 0);
  return <div className="stack">
    <div className="hero assistant">
      <div><h3>{t("Интеллектуальный помощник семьи")}</h3>
        <p>{t("Каждые 10 минут СУБД анализирует давление, сахар, пульс, активность, вес, прием лекарств и запасы аптечки: ищет тренды (линейная регрессия regr_slope), утренние подъемы давления, пропуски приема и превышения порогов, а затем формулирует совет.")}</p></div>
      <button className="btn" onClick={run}>{t("Проверить сейчас")}</button>
    </div>
    <div className="stats">
      <Stat label={t("Правил включено")} value={t("{0} из {1}", enabled, rules.length)} />
      <Stat label={t("Выводов за 30 суток")} value={fired} />
      <Stat label={t("Членов семьи")} value={members.length} />
    </div>
    <Card title={t("Советы и выводы")} actions={<>
      <select value={pid} onChange={e => setPid(+e.target.value)}><option value={0}>{t("Вся семья")}</option>
        {members.map(m => <option key={m.id} value={m.id}>{m.firstName} ({t(m.relation)})</option>)}</select>
      <label className="check"><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} /> {t("С историей")}</label></>}>
      <InsightList patientId={pid || undefined} role={role} all={all} refresh={refresh + tick} onCart={onCart} />
    </Card>
    <Card title={t("Правила помощника")} actions={role === "ADMIN" && <button className="btn small" onClick={() => setNorms(true)}>{t("Общие базовые нормы")}</button>}>
      <DataTable rows={rules} cols={[
        { key: "t", title: t("Правило"), render: r => <><b>{t(r.title)}</b><div className="muted small">{r.description}</div></> },
        { key: "p", title: t("Порог"), render: r => r.threshold },
        { key: "w", title: t("Окно, сут"), render: r => r.windowDays },
        { key: "l", title: t("Важность"), render: r => <Badge value={r.level} /> },
        { key: "f", title: t("Срабатываний (30 сут)"), render: r => r.fired30 },
        { key: "e", title: t("Состояние"), render: r => r.isEnabled ? t("включено") : <span className="muted">{t("выключено")}</span> },
        { key: "x", title: "", render: r => role === "ADMIN" && <button className="btn small" onClick={() => setEdit(r)}>{t("Настроить")}</button> }]} />
      <p className="muted small">{t("Пороги хранятся в таблице assistant_rules и меняются без изменения программы.")}</p>
    </Card>
    {edit && <RuleModal rule={edit} onClose={() => setEdit(null)} onSaved={() => setTick(it => it + 1)} />}
    {norms && <ThresholdModal patientId={0} onClose={() => setNorms(false)} />}
  </div>;
}

function RuleModal({ rule, onClose, onSaved }: { rule: any; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState(rule);
  const toast = useToast();
  const save = async () => {
    try { await api(`/assistant/rules/${rule.code}`, { method: "PUT", body: { ...f, threshold: +f.threshold, windowDays: +f.windowDays } }); toast(t("Правило сохранено")); onSaved(); onClose(); }
    catch (e: any) { toast(e.message, true); }
  };
  return <Modal title={t("Правило «{0}»", rule.title)} onClose={onClose}>
    <p className="muted small">{rule.description}</p>
    <div className="vgrid">
      <Field label={t("Порог")}><input type="number" step="any" value={f.threshold} onChange={e => setF({ ...f, threshold: e.target.value })} /></Field>
      <Field label={t("Окно анализа, суток")}><input type="number" min={1} value={f.windowDays} onChange={e => setF({ ...f, windowDays: e.target.value })} /></Field>
      <Field label={t("Важность")}><select value={f.level} onChange={e => setF({ ...f, level: e.target.value })}>
        {["LOW", "MEDIUM", "HIGH"].map(l => <option key={l} value={l}>{LEVEL_RU[l]}</option>)}</select></Field>
    </div>
    <label className="check"><input type="checkbox" checked={f.isEnabled} onChange={e => setF({ ...f, isEnabled: e.target.checked })} /> {t("Правило включено")}</label>
    <div className="row end gap"><button className="btn" onClick={onClose}>{t("Отмена")}</button><button className="btn primary" onClick={save}>{t("Сохранить")}</button></div>
  </Modal>;
}

/** Раздел члена семьи «Советы». */
export function Tips({ role, refresh, onCart }: { role: Role; refresh: number; onCart?: () => void }) {
  const [all, setAll] = useState(false);
  return <Card title={t("Советы помощника и рекомендации врача")} actions={
    <label className="check"><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} /> {t("Показать выполненные")}</label>}>
    <InsightList role={role} all={all} refresh={refresh} onCart={onCart} />
    <p className="muted small">{t("Советы формирует помощник по вашим измерениям. Это не диагноз: при плохом самочувствии нажмите «Мне плохо» на главной странице или позвоните врачу.")}</p>
  </Card>;
}
