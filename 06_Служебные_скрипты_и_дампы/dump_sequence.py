import docx

doc = docx.Document('01_Пояснительная_записка/Записка.docx')

with open('06_Служебные_скрипты_и_дампы/template_sequence.txt', 'w', encoding='utf-8') as f:
    for i, child in enumerate(doc._body._body):
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            p = docx.text.paragraph.Paragraph(child, doc)
            txt = p.text.strip()
            if txt:
                f.write(f"Elem {i:03d} [P]: {txt[:70]}\n")
            else:
                f.write(f"Elem {i:03d} [P empty]\n")
        elif tag == 'tbl':
            tbl = docx.table.Table(child, doc)
            f.write(f"Elem {i:03d} [TBL {len(tbl.rows)}x{len(tbl.columns)}]: first cell='{tbl.rows[0].cells[0].text.strip()[:50]}'\n")
        elif tag == 'sectPr':
            f.write(f"Elem {i:03d} [sectPr]\n")
        else:
            f.write(f"Elem {i:03d} [{tag}]\n")

print("Wrote template_sequence.txt")
