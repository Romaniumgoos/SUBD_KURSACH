import docx

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_backup.docx')
with open('backup_figs.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if 'Рисунок 2.' in t:
            out.write(f"P{i}: {t}\n")
print("Saved to backup_figs.txt")
