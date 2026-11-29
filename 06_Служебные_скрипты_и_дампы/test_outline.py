import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

d = docx.Document()
p = d.add_paragraph('2 ПРОЕКТИРОВАНИЕ СТРУКТУРЫ')
pPr = p._p.get_or_add_pPr()
pPr.append(parse_xml(f'<w:outlineLvl {nsdecls("w")} w:val="0"/>'))
p2 = d.add_paragraph('Текст раздела 2...')
p_sub = d.add_paragraph('2.1 Проектирование базы данных')
pPr_sub = p_sub._p.get_or_add_pPr()
pPr_sub.append(parse_xml(f'<w:outlineLvl {nsdecls("w")} w:val="1"/>'))
d.save('test_outline.docx')
print('Saved test_outline.docx!')
