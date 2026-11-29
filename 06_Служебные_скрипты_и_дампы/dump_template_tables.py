import docx

doc = docx.Document('01_Пояснительная_записка/Записка.docx')
with open('06_Служебные_скрипты_и_дампы/template_tables.txt', 'w', encoding='utf-8') as f:
    f.write(f"Total tables: {len(doc.tables)}\n")
    for t_idx, t in enumerate(doc.tables):
        f.write(f"\n--- TABLE {t_idx+1} ({len(t.rows)} rows x {len(t.columns)} cols) ---\n")
        for r_idx, row in enumerate(t.rows):
            cells_text = [c.text.replace('\n', ' ') for c in row.cells]
            f.write(f"  Row {r_idx}: {' | '.join(cells_text)}\n")

print("Wrote template_tables.txt")
