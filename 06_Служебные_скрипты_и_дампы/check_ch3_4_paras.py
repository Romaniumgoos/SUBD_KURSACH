import docx

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная.docx')
with open('ch3_4_paras.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        if any(h in t for h in ['3 РАЗРАБОТКА', '3.1', '3.2', '3.3', '3.4', '4 РУКОВОДСТВО', 'ЗАКЛЮЧЕНИЕ', 'СПИСОК', 'ПРИЛОЖЕНИЕ']):
            out.write(f"P{i} [style={p.style.name}]: '{t}'\n")
print("Saved to ch3_4_paras.txt")
