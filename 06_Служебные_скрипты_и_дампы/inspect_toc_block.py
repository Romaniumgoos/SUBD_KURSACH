import docx

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')

with open('06_Служебные_скрипты_и_дампы/inspect_p35_55.txt', 'w', encoding='utf-8') as f:
    for i in range(30, min(55, len(doc.paragraphs))):
        p = doc.paragraphs[i]
        f.write(f"--- Paragraph {i} (style={p.style.name}) ---\n")
        f.write(f"Text: '{p.text}'\n")
        f.write(f"XML snippet: {p._p.xml[:300]}\n\n")

print("Wrote inspect_p35_55.txt")
