// Аналитика семьи: показатели реакции на оповещения, приверженность лечению,
// работа помощника, активность и расходы на аптечку.
import React, { useEffect, useState } from "react";
import { api, download, money, Role } from "../api";
import { Card, Stat, useToast } from "../ui";
import { BarChart, Donut, HBar, LineChart } from "../charts";
import { t, locale, tLabel } from "../i18n";

export function Analytics({ role }: { role: Role }) {
  const [d, setD] = useState<any>(null);
  const toast = useToast();
  useEffect(() => { api("/analytics").then(setD).catch(e => toast(e.message, true)); }, []);
  if (!d) return <div className="muted pad">{t("Загрузка…")}</div>;
  const k = d.kpi;
  const kv = (a: any[]) => a.map(x => ({ label: tLabel(x.label), value: x.value }));
  const done = k.InsightsTotal ? Math.round(100 * k.InsightsDone / k.InsightsTotal) : 0;
  return <div className="stack">
    <div className="stats">
      <Stat label={t("Членов семьи")} value={k.Members} hint={t("с устройствами: {0}", k.WithDevice)} />
      <Stat label={t("Открытые оповещения")} value={k.OpenAlerts} tone={k.OpenAlerts ? "warn" : ""} hint={t("эскалировано за 30 сут: {0}", k.Escalated)} />
      <Stat label={t("Время реакции (медиана)")} value={k.ReactionMinutes != null ? t("{0} мин", k.ReactionMinutes) : "—"} hint={t("член семьи читает за {0} мин", k.SeenMinutes ?? "—")} />
      <Stat label={t("Приверженность за 7 сут")} value={k.Adherence != null ? `${k.Adherence} %` : "—"} tone={k.Adherence != null && k.Adherence < 80 ? "warn" : ""} hint={t("активных назначений: {0}", k.ActivePrescriptions)} />
      <Stat label={t("Советы помощника")} value={k.InsightsNew} hint={t("выполнено {0}% из {1}", done, k.InsightsTotal)} />
      <Stat label={t("Расходы на аптечку")} value={money(k.Spent30)} hint={t("за 30 сут; заканчивается: {0}", k.LowStock)} />
    </div>
    <div className="grid2">
      <Card title={t("Оповещения по дням (14 сут)")}>
        <LineChart labels={d.alertsByDay.map((x: any) => x.label)} height={200} series={[
          { name: t("Всего"), color: "#2563eb", values: d.alertsByDay.map((x: any) => x.value) },
          { name: t("Высокие и критические"), color: "#dc2626", values: d.alertsByDay.map((x: any) => x.extra) }]} yMin={0} />
        <div className="legend-inline"><span><i style={{ background: "#2563eb" }} />{t("всего")}</span><span><i style={{ background: "#dc2626" }} />{t("высокого и критического уровня")}</span></div>
      </Card>
      <Card title={t("Оповещения по членам семьи (30 сут)")}><HBar data={kv(d.alertsByMember)} color="#dc2626" /></Card>
    </div>
    <div className="grid2">
      <Card title={t("Давление по дням (14 сут)")}>
        <LineChart labels={d.bpByDay.map((x: any) => x.label)} height={200} series={[
          { name: t("Систолическое"), color: "#dc2626", values: d.bpByDay.map((x: any) => x.value || null), band: [100, 140] },
          { name: t("Диастолическое"), color: "#f97316", values: d.bpByDay.map((x: any) => x.extra || null) }]} yMin={60} yMax={180} />
        <p className="muted small">{t("Среднее за сутки у члена семьи с наибольшим числом измерений; зона 100–140 — целевое верхнее давление.")}</p>
      </Card>
      <Card title={t("Приверженность лечению, % (14 сут)")}><HBar data={kv(d.adherenceByMember)} color="#16a34a" format={v => v + " %"} /></Card>
    </div>
    <div className="grid2">
      <Card title={t("Выводы помощника по правилам (30 сут)")}>
        {d.insightsByRule.length ? <Donut data={d.insightsByRule.map((x: any, i: number) => ({ label: t(x.label), value: x.value,
          color: ["#0d9488", "#2563eb", "#7c3aed", "#ea580c", "#dc2626", "#0891b2", "#65a30d", "#db2777", "#64748b", "#ca8a04"][i % 10] }))} /> : <div className="muted">{t("Нет данных")}</div>}
      </Card>
      <Card title={t("Шаги в среднем по семье (14 сут)")}><BarChart data={kv(d.stepsByDay)} color="#0d9488" format={v => Math.round(v).toLocaleString(locale())} /></Card>
    </div>
    <Card title={t("Расходы на лекарства по месяцам, BYN")} actions={role === "ADMIN" && <>
      <button className="btn small" onClick={() => download("/reports/pharmacy?format=pdf", "pharmacy.pdf")}>{t("Отчет PDF")}</button>
      <button className="btn small" onClick={() => download("/reports/pharmacy?format=xlsx", "pharmacy.xlsx")}>Excel</button>
      <button className="btn small" onClick={() => download("/reports/pharmacy?format=docx", "pharmacy.docx")}>Word</button></>}>
      <HBar data={kv(d.spendByMonth)} color="#7c3aed" format={v => money(v)} />
    </Card>
  </div>;
}
