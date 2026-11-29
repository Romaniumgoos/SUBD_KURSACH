import docx
import lxml.etree

doc = docx.Document('01_Пояснительная_записка/Записка Рогаль СУБД.docx')
sdt = doc._body._body[49]

# Find all paragraphs inside sdt
ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
paras = sdt.xpath('.//w:p', namespaces=ns)

with open('06_Служебные_скрипты_и_дампы/sdt_paragraphs.txt', 'w', encoding='utf-8') as f:
    f.write(f"Total paragraphs in sdt: {len(paras)}\n")
    for i, p_elem in enumerate(paras):
        p = docx.text.paragraph.Paragraph(p_elem, doc)
        f.write(f"TOC P{i:02d}: {p.text}\n")

print("Wrote sdt_paragraphs.txt")
