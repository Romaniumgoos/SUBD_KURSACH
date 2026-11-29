import docx
import xml.etree.ElementTree as ET

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx')
body = doc._body._element

with open('sdt_inspection.txt', 'w', encoding='utf-8') as out:
    for i, child in enumerate(body):
        tag = child.tag.split('}')[-1]
        if tag == 'sdt':
            out.write(f"=== SDT CHILD {i} ===\n")
            paras = child.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
            for j, p in enumerate(paras):
                out.write(f"--- SDT P{j} ---\n")
                out.write(ET.tostring(p, encoding='unicode') + "\n")
                
    # Also find all bookmarkStart in entire document
    out.write("\n=== ALL BOOKMARKS IN DOC ===\n")
    for bm in body.findall('.//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bookmarkStart'):
        out.write(f"Bookmark: id={bm.attrib.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}id')}, name={bm.attrib.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}name')}\n")

print("Saved to sdt_inspection.txt")
