import docx

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

print(f"Total tables: {len(doc.tables)}")
for i, t in enumerate(doc.tables):
    print(f"\n--- TABLE {i+1} ({len(t.rows)} rows x {len(t.columns)} cols) ---")
    for r_idx in range(min(15, len(t.rows))):
        cells = [c.text.replace('\n', ' ') for c in t.rows[r_idx].cells]
        # show unique non-empty
        unique = []
        for c in cells:
            if c and c not in unique:
                unique.append(c)
        print(f"  Row {r_idx}: {' | '.join(unique[:5])}")
