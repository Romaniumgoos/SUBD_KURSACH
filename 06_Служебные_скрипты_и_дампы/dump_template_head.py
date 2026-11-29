import docx

doc = docx.Document('01_Пояснительная_записка/Записка.docx')

with open('06_Служебные_скрипты_и_дампы/template_head.txt', 'w', encoding='utf-8') as f:
    f.write(f"Sections count: {len(doc.sections)}\n")
    for s_idx, s in enumerate(doc.sections):
        f.write(f"Section {s_idx+1}: start_type={s.start_type}, diff_first={s.different_first_page_header_footer}\n")
    
    f.write("\nParagraphs 0 to 55:\n")
    for i in range(min(55, len(doc.paragraphs))):
        p = doc.paragraphs[i]
        f.write(f"P{i:02d} [{p.style.name}]: {p.text}\n")

print("Wrote template_head.txt")
