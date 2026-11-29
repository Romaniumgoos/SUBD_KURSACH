import docx
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

def add_bookmark(p, b_id, name):
    start = parse_xml(f'<w:bookmarkStart {nsdecls("w")} w:id="{b_id}" w:name="{name}"/>')
    end = parse_xml(f'<w:bookmarkEnd {nsdecls("w")} w:id="{b_id}"/>')
    p._p.insert(0, start)
    p._p.append(end)

doc = docx.Document()
p = doc.add_paragraph("Тестовый заголовок")
add_bookmark(p, 10, "_Toc240312058")
print("Paragraph XML with bookmark:")
print(p._p.xml)
