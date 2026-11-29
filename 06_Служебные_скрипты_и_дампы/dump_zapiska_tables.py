import docx

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

with open('06_Служебные_скрипты_и_дампы/zapiska_tables_utf8.txt', 'w', encoding='utf-8') as f:
    for t_idx in [0, 1]:
        t = doc.tables[t_idx]
        f.write(f"\n==================== TABLE {t_idx+1} ({len(t.rows)}x{len(t.columns)}) ====================\n")
        for r_idx, r in enumerate(t.rows):
            unique_cells = []
            for c in r.cells:
                txt = c.text.strip().replace('\n', ' ')
                if txt and txt not in unique_cells:
                    unique_cells.append(txt)
            f.write(f"R{r_idx:02d}: {' | '.join(unique_cells)}\n")

print("Wrote zapiska_tables_utf8.txt")
