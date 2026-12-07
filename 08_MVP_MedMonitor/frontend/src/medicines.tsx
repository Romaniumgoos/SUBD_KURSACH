import React, { useMemo, useState } from "react";
import { t, tDose, tDrug } from "./i18n";

export interface MedicineRef {
  id?: number;
  code: string;
  name: string;
  form: string;
  strength: string;
  packSize: number;
  unit: string;
  atcCode: string;
  price: number;
}

export const DRUG_FORMS = [
  "таблетки",
  "таблетки покрытые оболочкой",
  "таблетки кишечнорастворимые",
  "таблетки подъязычные",
  "таблетки ретард",
  "таблетки с модиф. высвоб.",
  "таблетки шипучие",
  "капсулы",
  "капли",
  "раствор",
  "сироп",
  "спрей",
  "мазь",
  "гель",
  "порошок",
  "суппозитории",
];

export const DRUG_STRENGTHS = [
  "0,5 мг", "1 мг", "1,5 мг", "2 мг", "2,5 мг", "4 мг", "5 мг", "10 мг", "15 мг",
  "20 мг", "24 мг", "25 мг", "30 мг", "40 мг", "50 мг", "60 мг", "75 мг", "80 мг",
  "100 мг", "150 мг", "200 мг", "250 мг", "470+5 мг", "500 мг", "600 мг", "800 мг",
  "875+125 мг", "1000 мг", "25 мкг", "50 мкг", "100 мкг", "1000 МЕ", "10000 ЕД",
];

export const DRUG_PACK_SIZES = [1, 3, 6, 10, 14, 16, 20, 24, 28, 30, 40, 50, 60, 90, 100];

export const DRUG_UNITS = ["таб.", "капс.", "амп.", "фл.", "пач.", "саше", "мл", "г", "шт."];

export const DRUG_PRESETS: MedicineRef[] = [
  { code: "LIS-10", name: "Лизиноприл", form: "таблетки", strength: "10 мг", packSize: 30, unit: "таб.", atcCode: "C09AA03", price: 6.80 },
  { code: "BIS-5", name: "Бисопролол", form: "таблетки", strength: "5 мг", packSize: 30, unit: "таб.", atcCode: "C07AB07", price: 7.45 },
  { code: "ATO-20", name: "Аторвастатин", form: "таблетки", strength: "20 мг", packSize: 30, unit: "таб.", atcCode: "C10AA05", price: 12.90 },
  { code: "ASA-75", name: "Ацетилсалициловая кислота", form: "таблетки кишечнорастворимые", strength: "75 мг", packSize: 30, unit: "таб.", atcCode: "B01AC06", price: 4.20 },
  { code: "MET-1000", name: "Метформин", form: "таблетки", strength: "1000 мг", packSize: 60, unit: "таб.", atcCode: "A10BA02", price: 9.15 },
  { code: "LEV-50", name: "Левотироксин натрия", form: "таблетки", strength: "50 мкг", packSize: 50, unit: "таб.", atcCode: "H03AA01", price: 5.60 },
  { code: "API-5", name: "Апиксабан", form: "таблетки", strength: "5 мг", packSize: 60, unit: "таб.", atcCode: "B01AF02", price: 74.30 },
  { code: "AML-5", name: "Амлодипин", form: "таблетки", strength: "5 мг", packSize: 30, unit: "таб.", atcCode: "C08CA01", price: 5.10 },
  { code: "IND-15", name: "Индапамид", form: "таблетки ретард", strength: "1,5 мг", packSize: 30, unit: "таб.", atcCode: "C03BA11", price: 6.25 },
  { code: "NTG-05", name: "Нитроглицерин", form: "таблетки подъязычные", strength: "0,5 мг", packSize: 40, unit: "таб.", atcCode: "C01DA02", price: 3.40 },
  { code: "PAR-500", name: "Парацетамол", form: "таблетки", strength: "500 мг", packSize: 20, unit: "таб.", atcCode: "N02BE01", price: 1.95 },
  { code: "IBU-200", name: "Ибупрофен", form: "таблетки", strength: "200 мг", packSize: 20, unit: "таб.", atcCode: "M01AE01", price: 3.10 },
  { code: "CET-10", name: "Цетиризин", form: "таблетки", strength: "10 мг", packSize: 10, unit: "таб.", atcCode: "R06AE07", price: 4.75 },
  { code: "OME-20", name: "Омепразол", form: "капсулы", strength: "20 мг", packSize: 30, unit: "капс.", atcCode: "A02BC01", price: 5.30 },
  { code: "VTD-1000", name: "Колекальциферол (витамин D3)", form: "капсулы", strength: "1000 МЕ", packSize: 60, unit: "капс.", atcCode: "A11CC05", price: 14.80 },
  { code: "ENL-10", name: "Эналаприл", form: "таблетки", strength: "10 мг", packSize: 20, unit: "таб.", atcCode: "C09AA02", price: 3.80 },
  { code: "LOS-50", name: "Лозартан", form: "таблетки", strength: "50 мг", packSize: 30, unit: "таб.", atcCode: "C09CA01", price: 8.90 },
  { code: "VAL-80", name: "Валсартан", form: "таблетки", strength: "80 мг", packSize: 28, unit: "таб.", atcCode: "C09CA03", price: 11.40 },
  { code: "MET-50P", name: "Метопролол", form: "таблетки ретард", strength: "50 мг", packSize: 30, unit: "таб.", atcCode: "C07AB02", price: 7.20 },
  { code: "PER-5", name: "Периндоприл", form: "таблетки", strength: "5 мг", packSize: 30, unit: "таб.", atcCode: "C09AA04", price: 10.60 },
  { code: "RAM-5", name: "Рамиприл", form: "таблетки", strength: "5 мг", packSize: 28, unit: "таб.", atcCode: "C09AA05", price: 8.40 },
  { code: "FUR-40", name: "Фуросемид", form: "таблетки", strength: "40 мг", packSize: 50, unit: "таб.", atcCode: "C03CA01", price: 2.40 },
  { code: "SPI-25", name: "Спиронолактон", form: "таблетки", strength: "25 мг", packSize: 20, unit: "таб.", atcCode: "C03DA01", price: 5.80 },
  { code: "TOR-10", name: "Торасемид", form: "таблетки", strength: "10 мг", packSize: 30, unit: "таб.", atcCode: "C03CA04", price: 9.50 },
  { code: "CLO-75", name: "Клопидогрел", form: "таблетки", strength: "75 мг", packSize: 28, unit: "таб.", atcCode: "B01AC04", price: 14.20 },
  { code: "RIV-20", name: "Ривароксабан", form: "таблетки", strength: "20 мг", packSize: 28, unit: "таб.", atcCode: "B01AF01", price: 82.00 },
  { code: "ROS-10", name: "Розувастатин", form: "таблетки", strength: "10 мг", packSize: 30, unit: "таб.", atcCode: "C10AA07", price: 15.60 },
  { code: "COR-150", name: "Кордарон (амиодарон)", form: "таблетки", strength: "200 мг", packSize: 30, unit: "таб.", atcCode: "C01BD01", price: 11.90 },
  { code: "GLC-60", name: "Гликлазид", form: "таблетки с модиф. высвоб.", strength: "60 мг", packSize: 30, unit: "таб.", atcCode: "A10BB09", price: 12.10 },
  { code: "DAP-10", name: "Дапаглифлозин", form: "таблетки", strength: "10 мг", packSize: 30, unit: "таб.", atcCode: "A10BK01", price: 49.50 },
  { code: "EMP-25", name: "Эмпаглифлозин", form: "таблетки", strength: "25 мг", packSize: 30, unit: "таб.", atcCode: "A10BK03", price: 56.40 },
  { code: "SIT-100", name: "Ситаглиптин", form: "таблетки", strength: "100 мг", packSize: 28, unit: "таб.", atcCode: "A10BH01", price: 44.00 },
  { code: "PAN-40", name: "Пантопразол", form: "таблетки кишечнорастворимые", strength: "40 мг", packSize: 28, unit: "таб.", atcCode: "A02BC02", price: 8.70 },
  { code: "ESO-20", name: "Эзомепразол", form: "капсулы", strength: "20 мг", packSize: 28, unit: "капс.", atcCode: "A02BC05", price: 11.30 },
  { code: "DRO-40", name: "Дротаверин", form: "таблетки", strength: "40 мг", packSize: 24, unit: "таб.", atcCode: "A03AD02", price: 3.60 },
  { code: "LOP-2", name: "Лоперамид", form: "капсулы", strength: "2 мг", packSize: 20, unit: "капс.", atcCode: "A07DA03", price: 2.90 },
  { code: "URS-250", name: "Урсодезоксихолевая кислота", form: "капсулы", strength: "250 мг", packSize: 50, unit: "капс.", atcCode: "A05AA02", price: 34.80 },
  { code: "AMX-500", name: "Амоксициллин", form: "капсулы", strength: "500 мг", packSize: 16, unit: "капс.", atcCode: "J01CA04", price: 7.90 },
  { code: "AMC-875", name: "Амоксициллин + клавулановая кислота", form: "таблетки", strength: "875+125 мг", packSize: 14, unit: "таб.", atcCode: "J01CR02", price: 16.40 },
  { code: "AZI-500", name: "Азитромицин", form: "таблетки", strength: "500 мг", packSize: 3, unit: "таб.", atcCode: "J01FA10", price: 8.60 },
  { code: "CEF-500", name: "Цефуроксим", form: "таблетки", strength: "500 мг", packSize: 10, unit: "таб.", atcCode: "J01DC02", price: 19.20 },
  { code: "AMB-30", name: "Амброксол", form: "таблетки", strength: "30 мг", packSize: 20, unit: "таб.", atcCode: "R05CB06", price: 4.10 },
  { code: "ACC-600", name: "Ацетилцистеин", form: "таблетки шипучие", strength: "600 мг", packSize: 10, unit: "таб.", atcCode: "R05CB01", price: 9.40 },
  { code: "LOR-10", name: "Лоратадин", form: "таблетки", strength: "10 мг", packSize: 10, unit: "таб.", atcCode: "R06AX13", price: 3.50 },
  { code: "DES-5", name: "Дезлоратадин", form: "таблетки", strength: "5 мг", packSize: 10, unit: "таб.", atcCode: "R06AX27", price: 7.80 },
  { code: "NIM-100", name: "Нимесулид", form: "таблетки", strength: "100 мг", packSize: 20, unit: "таб.", atcCode: "M01AX17", price: 6.40 },
  { code: "DIC-50", name: "Диклофенак", form: "таблетки", strength: "50 мг", packSize: 20, unit: "таб.", atcCode: "M01AB05", price: 3.90 },
  { code: "MAG-B6", name: "Магний + пиридоксин (Магне B6)", form: "таблетки", strength: "470+5 мг", packSize: 50, unit: "таб.", atcCode: "A11EC01", price: 18.70 },
  // Дополнительный справочник лекарств для автоподбора при добавлении
  { code: "NEB-5", name: "Небиволол", form: "таблетки", strength: "5 мг", packSize: 28, unit: "таб.", atcCode: "C07AB12", price: 11.20 },
  { code: "VER-40", name: "Верапамил", form: "таблетки", strength: "40 мг", packSize: 50, unit: "таб.", atcCode: "C08DA01", price: 4.50 },
  { code: "SIM-20", name: "Симвастатин", form: "таблетки", strength: "20 мг", packSize: 30, unit: "таб.", atcCode: "C10AA01", price: 7.60 },
  { code: "WAR-25", name: "Варфарин", form: "таблетки", strength: "2,5 мг", packSize: 50, unit: "таб.", atcCode: "B01AA03", price: 6.10 },
  { code: "GLI-4", name: "Глимепирид", form: "таблетки", strength: "4 мг", packSize: 30, unit: "таб.", atcCode: "A10BB12", price: 10.80 },
  { code: "MEL-15", name: "Мелоксикам", form: "таблетки", strength: "15 мг", packSize: 20, unit: "таб.", atcCode: "M01AC06", price: 6.90 },
  { code: "KET-100", name: "Кетопрофен", form: "таблетки", strength: "100 мг", packSize: 20, unit: "таб.", atcCode: "M01AE03", price: 5.40 },
  { code: "CIP-500", name: "Ципрофлоксацин", form: "таблетки", strength: "500 мг", packSize: 10, unit: "таб.", atcCode: "J01MA02", price: 5.90 },
  { code: "FLU-150", name: "Флуконазол", form: "капсулы", strength: "150 мг", packSize: 1, unit: "капс.", atcCode: "J02AC01", price: 4.20 },
  { code: "PNK-10", name: "Панкреатин", form: "таблетки кишечнорастворимые", strength: "10000 ЕД", packSize: 20, unit: "таб.", atcCode: "A09AA02", price: 8.50 },
  { code: "BET-24", name: "Бетагистин", form: "таблетки", strength: "24 мг", packSize: 30, unit: "таб.", atcCode: "N07CA01", price: 13.40 },
  { code: "PIR-800", name: "Пирацетам", form: "таблетки", strength: "800 мг", packSize: 30, unit: "таб.", atcCode: "N06BX03", price: 5.20 },
];

export function MedicineAutocomplete({
  value,
  onChange,
  onSelect,
  products = [],
  placeholder = t("Введите название, например: Бисопролол, Лизиноприл..."),
}: {
  value: string;
  onChange: (v: string) => void;
  onSelect: (m: MedicineRef) => void;
  products?: any[];
  placeholder?: string;
}) {
  const [open, setOpen] = useState(false);

  const pool = useMemo(() => {
    const byCode = new Map<string, MedicineRef>();
    for (const p of products) {
      if (!p?.code) continue;
      byCode.set(p.code, {
        id: p.id,
        code: p.code,
        name: p.name,
        form: p.form || "таблетки",
        strength: p.strength || "",
        packSize: p.packSize || 30,
        unit: p.unit || "таб.",
        atcCode: p.atcCode || "",
        price: Number(p.price || 0),
      });
    }
    for (const d of DRUG_PRESETS) {
      if (!byCode.has(d.code)) byCode.set(d.code, d);
    }
    return Array.from(byCode.values());
  }, [products]);

  const matches = useMemo(() => {
    const q = value.trim().toLowerCase();
    const list = !q
      ? pool.slice(0, 8)
      : pool.filter(m =>
          m.name.toLowerCase().includes(q) ||
          tDrug(m.name).toLowerCase().includes(q) ||
          m.strength.toLowerCase().includes(q) ||
          m.code.toLowerCase().includes(q) ||
          m.atcCode.toLowerCase().includes(q)
        ).slice(0, 10);
    return list;
  }, [pool, value]);

  return (
    <div className="suggest-wrap">
      <input
        value={value}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={e => { onChange(e.target.value); setOpen(true); }}
      />
      {open && matches.length > 0 && (
        <ul className="suggest-list">
          {matches.map(m => (
            <li key={m.code}>
              <button
                type="button"
                onMouseDown={e => {
                  e.preventDefault();
                  onSelect(m);
                  setOpen(false);
                }}
              >
                <span><b>{tDrug(m.name)}</b> {tDose(m.strength)}</span>
                <small>{tDose(m.form)} · {m.code}{m.atcCode ? ` · ${m.atcCode}` : ""}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
