// SVG-диаграммы без сторонних библиотек: графики трендов, столбчатые диаграммы и пульс
import React from "react";
import { t } from "./i18n";

interface Series { name: string; color: string; values: (number | null)[]; band?: [number, number] }

export function LineChart({ labels, series, height = 220, yMin, yMax }:
  { labels: string[]; series: Series[]; height?: number; yMin?: number; yMax?: number }) {
  const W = 720, H = height, pl = 42, pr = 14, pt = 14, pb = 26;
  const all = series.flatMap(s => s.values.filter((v): v is number => v != null));
  if (all.length === 0) return <div className="muted center pad">{t("Нет данных телеметрии")}</div>;
  const lo = yMin ?? Math.floor(Math.min(...all) - 5), hi = yMax ?? Math.ceil(Math.max(...all) + 5);
  const x = (i: number) => pl + (i * (W - pl - pr)) / Math.max(1, labels.length - 1);
  const y = (v: number) => pt + ((hi - v) * (H - pt - pb)) / Math.max(1, hi - lo);
  const ticks = Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) * i) / 4);
  const step = Math.ceil(labels.length / 8);
  const firstPts = series[0]?.values
    .map((v, i) => (v == null ? null : [x(i), y(v)] as [number, number]))
    .filter((p): p is [number, number] => p !== null);
  const areaPath = firstPts && firstPts.length > 1
    ? `M ${firstPts[0][0]},${H - pb} L ${firstPts.map(p => `${p[0]},${p[1]}`).join(" L ")} L ${firstPts[firstPts.length - 1][0]},${H - pb} Z`
    : null;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart">
      {ticks.map(it => <g key={it}><line x1={pl} x2={W - pr} y1={y(it)} y2={y(it)} className="grid" strokeDasharray="3 3" />
        <text x={pl - 6} y={y(it) + 4} textAnchor="end" className="axis">{Math.round(it)}</text></g>)}
      {series.map(s => s.band && <rect key={s.name + "b"} x={pl} width={W - pl - pr}
        y={y(Math.min(s.band[1], hi))} height={Math.max(0, y(Math.max(s.band[0], lo)) - y(Math.min(s.band[1], hi)))} fill={s.color} opacity={0.07} rx={2} />)}
      {areaPath && series[0] && <path d={areaPath} fill={series[0].color} opacity={0.07} />}
      {series.map(s => {
        const pts = s.values.map((v, i) => v == null ? null : `${x(i)},${y(v)}`).filter(Boolean);
        return <g key={s.name}>
          <polyline points={pts.join(" ")} fill="none" stroke={s.color} strokeWidth={2.2} strokeLinejoin="round" strokeLinecap="round" />
          {s.values.length <= 45 && s.values.map((v, i) => v == null ? null :
            <circle key={i} cx={x(i)} cy={y(v)} r={3} fill={s.color}><title>{`${labels[i] || ""} · ${s.name}: ${v}`}</title></circle>)}
        </g>;
      })}
      {labels.map((l, i) => i % step === 0 && <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="axis">{l}</text>)}
    </svg>
  );
}

export function BarChart({ data, color = "#0d7a72", format = (v: number) => String(v), height = 200 }:
  { data: { label: string; value: number }[]; color?: string; format?: (v: number) => string; height?: number }) {
  if (!data.length) return <div className="muted center pad">{t("Нет данных")}</div>;
  const W = 520, H = height, pb = 34, pt = 20;
  const max = Math.max(1, ...data.map(d => d.value));
  const bw = (W - 20) / data.length;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart">
      <line x1={10} x2={W - 10} y1={H - pb} y2={H - pb} className="grid" />
      {data.map((d, i) => {
        const h = Math.max(2, ((H - pb - pt) * d.value) / max);
        return <g key={d.label}>
          <rect x={14 + i * bw} y={H - pb - h} width={Math.max(4, bw - 10)} height={h} rx={5} fill={color} opacity={0.9}>
            <title>{`${d.label}: ${format(d.value)}`}</title>
          </rect>
          <text x={14 + i * bw + Math.max(4, bw - 10) / 2} y={H - pb - h - 5} textAnchor="middle" className="axis strong">{format(d.value)}</text>
          <text x={14 + i * bw + Math.max(4, bw - 10) / 2} y={H - 12} textAnchor="middle" className="axis">{d.label}</text>
        </g>;
      })}
    </svg>
  );
}

export function HBar({ data, color = "#0d7a72", format = (v: number) => String(v) }:
  { data: { label: string; value: number }[]; color?: string; format?: (v: number) => string }) {
  if (!data.length) return <div className="muted center pad">{t("Нет данных")}</div>;
  const max = Math.max(1, ...data.map(d => d.value));
  return <div className="hbars">{data.map(d => (
    <div key={d.label} className="hbar"><span className="hbar-label" title={d.label}>{d.label}</span>
      <span className="hbar-track"><span style={{ width: (100 * d.value) / max + "%", background: color }} /></span>
      <span className="hbar-val">{format(d.value)}</span></div>))}
  </div>;
}

export function Donut({ data }: { data: { label: string; value: number; color: string }[] }) {
  if (!data.length) return <div className="muted center pad">{t("Нет данных")}</div>;
  const total = data.reduce((a, d) => a + d.value, 0) || 1;
  let acc = 0;
  const R = 54, C = 2 * Math.PI * R;
  return (
    <div className="donut">
      <svg viewBox="0 0 140 140" width={150}>
        {data.map(d => {
          const len = (C * d.value) / total;
          const el = <circle key={d.label} r={R} cx={70} cy={70} fill="none" stroke={d.color} strokeWidth={20}
            strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-acc} transform="rotate(-90 70 70)">
            <title>{`${d.label}: ${d.value}`}</title>
          </circle>;
          acc += len;
          return el;
        })}
        <text x={70} y={68} textAnchor="middle" className="donut-total">{total}</text>
        <text x={70} y={86} textAnchor="middle" className="axis">{t("всего")}</text>
      </svg>
      <ul className="legend">{data.map(d => <li key={d.label}><i style={{ background: d.color }} />{d.label}<b>{d.value}</b></li>)}</ul>
    </div>
  );
}

// Мини-график пульса за сутки для пульта наблюдения (зона нормы 50–100)
export function Sparkline({ values, width = 130, height = 34, lo = 40, hi = 140 }:
  { values: (number | null)[] | null; width?: number; height?: number; lo?: number; hi?: number }) {
  if (!values || values.every(v => v == null)) return <span className="muted small">{t("нет данных")}</span>;
  const x = (i: number) => 2 + (i * (width - 4)) / Math.max(1, values.length - 1);
  const y = (v: number) => 2 + ((hi - Math.max(lo, Math.min(hi, v))) * (height - 4)) / (hi - lo);
  const segs: string[][] = [[]];
  values.forEach((v, i) => v == null ? segs.push([]) : segs[segs.length - 1].push(`${x(i)},${y(v)}`));
  const out = values.map((v, i) => v != null && (v > 100 || v < 50) ? <circle key={i} cx={x(i)} cy={y(v)} r={2.4} fill="#dc2626" /> : null);
  return (
    <svg width={width} height={height} className="spark">
      <rect x={0} width={width} y={y(100)} height={y(50) - y(100)} fill="#0d7a72" opacity={0.09} rx={2} />
      {segs.filter(s => s.length).map((s, i) => <polyline key={i} points={s.join(" ")} fill="none" stroke="#0d7a72" strokeWidth={1.8} strokeLinecap="round" />)}
      {out}
    </svg>
  );
}
