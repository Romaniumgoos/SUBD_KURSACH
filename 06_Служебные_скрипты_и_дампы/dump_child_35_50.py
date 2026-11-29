import docx
import xml.etree.ElementTree as ET

doc = docx.Document('01_Пояснительная_записка/Записка_Рогаль_СУБД_актуальная_готовая.docx')
body = doc._body._element

with open('child_35_49_dump.txt', 'w', encoding='utf-8') as out:
    for i in range(30, 51):
        if i >= len(body): break
        child = body[i]
        tag = child.tag.split('}')[-1]
        text = ''.join(child.itertext()).strip()
        out.write(f"=== CHILD {i} [{tag}] ===\n")
        out.write(f"Text ({len(text)} chars):\n{text}\n")
        # Check sectPr or page breaks
        xml_str = ET.tostring(child, encoding='unicode')
        if 'sectPr' in xml_str:
            out.write("  -> HAS sectPr\n")
        if 'br' in xml_str:
            out.write("  -> HAS br\n")
print("Saved to child_35_49_dump.txt")
