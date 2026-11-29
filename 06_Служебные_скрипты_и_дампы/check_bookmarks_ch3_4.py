import docx

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_backup.docx')
with open('bookmarks_ch3_4.txt', 'w', encoding='utf-8') as out:
    for i, p in enumerate(doc.paragraphs):
        t = p.text.strip()
        bms = p._element.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bookmarkStart')
        if bms or any(kw in t for kw in ['3 РАЗРАБОТКА', '3.1', '3.2', '3.3', '3.4', '4 РУКОВОДСТВО', 'ЗАКЛЮЧЕНИЕ', 'СПИСОК', 'ПРИЛОЖЕНИЕ']):
            bm_names = [b.attrib.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}name') for b in bms]
            out.write(f"P{i}: text='{t[:60]}', bookmarks={bm_names}\n")
print("Saved to bookmarks_ch3_4.txt")
